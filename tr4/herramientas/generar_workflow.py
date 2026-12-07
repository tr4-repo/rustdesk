"""Genera .github/workflows/tr4-windows.yml a partir del flutter-build.yml oficial.

Deja solo lo necesario para el cliente Windows x64 (bridge, TopMostWindow y
build-for-windows-flutter), añade el paso que aplica la marca TR4 y publica el
resultado como Release "tr4" del fork.

Uso:  python tr4/herramientas/generar_workflow.py [carpeta-del-fork]   (por defecto, este fork)
"""
import pathlib
import re
import sys

repo = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path(__file__).resolve().parents[2]
src = (repo / ".github/workflows/flutter-build.yml").read_text(encoding="utf-8")


def cortar(texto, inicio, fin):
    i = texto.index(inicio)
    j = texto.index(fin, i + len(inicio))
    return texto[i:j]


# Cabecera env (sin el bloque "on:")
env = cortar(src, "\nenv:\n", "\njobs:\n")

topmost = cortar(src, "  build-RustDeskTempTopMostWindow:\n", "  build-for-windows-flutter:\n")
topmost = topmost.replace("    needs: [validate-update-metadata-keys]\n", "")
topmost = re.sub(r"\n          - \{\n              target: windows-11-arm,.*?\n            \}", "", topmost, flags=re.S)

win = cortar(src, "  build-for-windows-flutter:\n", "\n  # The fallback for the flutter version")
win = re.sub(r"\n          - \{\n              target: aarch64-pc-windows-msvc,.*?\n            \}", "", win, flags=re.S)
# Dos variantes en paralelo: soporte (completo) y cliente (solo recibir conexiones)
entrada = re.search(r"\n          - \{\n              target: x86_64-pc-windows-msvc,.*?\n            \}", win, flags=re.S).group(0)
win = win.replace(entrada, "".join(
    entrada.replace("target: x86_64-pc-windows-msvc,",
                    f"target: x86_64-pc-windows-msvc,\n              variant: {v},")
    for v in ("soporte", "cliente")), 1)
nombre_job = "\n    name: ${{ matrix.job.target }}\n"
assert win.count(nombre_job) == 1, "No se encontró el nombre del job"
win = win.replace(nombre_job, "\n    name: ${{ matrix.job.target }} (${{ matrix.job.variant }})\n")

checkout = "        with:\n          submodules: recursive\n"
assert win.count(checkout) == 1, "No se encontró el checkout"
win = win.replace(checkout, checkout + """
      - name: Aplicar marca TR4
        shell: bash
        run: python3 tr4/aplicar_marca.py ${{ matrix.job.variant }}
""", 1)

# Nombres de artefactos y archivos distintos por variante (si no, chocan entre sí)
for viejo, nuevo in [
    ("rustdesk-${{ env.VERSION }}-${{ matrix.job.arch }}",
     "tr4-${{ matrix.job.variant }}-${{ env.VERSION }}-${{ matrix.job.arch }}"),
    ("SignOutput/rustdesk-*", "SignOutput/tr4-*"),
    ("rustdesk-unsigned-windows-${{ matrix.job.arch }}",
     "rustdesk-unsigned-windows-${{ matrix.job.arch }}-${{ matrix.job.variant }}"),
    ("rustdesk-unsigned-packer-template-${{ matrix.job.arch }}",
     "rustdesk-unsigned-packer-template-${{ matrix.job.arch }}-${{ matrix.job.variant }}"),
    ("windows-flutter-${{ matrix.job.arch }}-", "windows-flutter-${{ matrix.job.arch }}-${{ matrix.job.variant }}-"),
]:
    assert viejo in win, f"No se encontró: {viejo}"
    win = win.replace(viejo, nuevo)
assert "SignOutput/rustdesk-" not in win, "Quedó una salida sin renombrar"
# Plantillas MSI/packer solo sirven para el generador de pago de RustDesk
win = re.sub(r"\n      - name: Build pre-built MSI template\n.*?(?=\n      - name: Sign rustdesk self-extracted file)",
             "", win, flags=re.S)

# Nombre propio: el .exe debe llamarse <nombre>.exe ANTES de empaquetar. Al instalar desde el
# .exe, RustDesk copia los archivos tal cual y lanza <nombre>.exe (solo renombra al actualizar).
# El MSI también espera <nombre>.exe y --app-name.
# (aplicar_marca.py deja TR4_APP_NAME y TR4_EMPRESA en el entorno del job)
empaquetar = "          python3 ./generate.py -f ../../rustdesk/ -o . -e ../../rustdesk/rustdesk.exe\n"
assert win.count(empaquetar) == 1, "No se encontró el paso del ejecutable autoextraíble"
win = win.replace(empaquetar,
    '          mv ../../rustdesk/rustdesk.exe "../../rustdesk/${TR4_APP_NAME}.exe"\n'
    '          python3 ./generate.py -f ../../rustdesk/ -o . -e "../../rustdesk/${TR4_APP_NAME}.exe"\n')
msi = "          python preprocess.py --arp -d ../../rustdesk\n"
assert win.count(msi) == 1, "No se encontró el paso del MSI"
win = win.replace(msi,
    '          if (Test-Path ../../rustdesk/rustdesk.exe) { Rename-Item ../../rustdesk/rustdesk.exe "$env:TR4_APP_NAME.exe" }\n'
    '          python preprocess.py --arp -d ../../rustdesk --app-name "$env:TR4_APP_NAME" -m "$env:TR4_EMPRESA"\n')

# Número de compilación junto al .exe en el Release: tr4-actualizacion.yml lo usa al firmar los datos
# de actualización automática (aplicar_marca.py deja TR4_COMPILACION en el entorno del job).
publicar = "      - name: Publish Release\n"
archivos = "            ./SignOutput/tr4-*.msi\n            ./SignOutput/tr4-*.exe\n"
assert win.count(publicar) == 1 and win.count(archivos) == 1, "Cambió el paso Publish Release"
win = win.replace(publicar, """      - name: Número de compilación TR4
        if: env.UPLOAD_ARTIFACT == 'true' && env.TR4_COMPILACION != ''
        shell: bash
        run: echo "$TR4_COMPILACION" > "./SignOutput/tr4-${{ matrix.job.variant }}-compilacion.txt"

""" + publicar).replace(archivos, archivos + "            ./SignOutput/tr4-*-compilacion.txt\n")

for marca in ("target: aarch64-pc-windows-msvc", "windows-11-arm,", "Build pre-built MSI template"):
    assert marca not in win + topmost, f"Quedó sin quitar: {marca}"

ENTRADAS = """on:
  workflow_dispatch:
    inputs:
      upload-artifact:
        type: boolean
        default: true
      upload-tag:
        type: string
        default: "tr4"
      publish-update-metadata:
        type: boolean
        default: false

permissions:
  contents: write
"""


def con_cache(job, clave_rust):
    """Activa las cachés que el oficial apaga en las compilaciones que publican.

    RustDesk las apaga porque en su repositorio otras ejecuciones (PR, CI) pueden escribirlas. En
    este fork solo se compila a mano desde master y solo master guarda la caché, así que se usan:
      - vcpkg (ffmpeg, libvpx, opus...): 6-16 min que solo se recompilan si cambia su versión
      - Rust (dependencias ya compiladas): Swatinem/rust-cache, la misma versión fijada de bridge.yml
    Límite de GitHub: 10 GB de caché por repositorio; se borra lo más antiguo si se pasa.
    """
    for viejo, nuevo in [
        ("          doNotCache: ${{ inputs.upload-artifact }}\n", "          doNotCache: false\n"),
        ("        if: ${{ !inputs.upload-artifact }}\n        uses: ./.github/actions/vcpkg-cache-restore\n",
         "        uses: ./.github/actions/vcpkg-cache-restore\n"),
        ("        if: ${{ !inputs.upload-artifact && github.ref == 'refs/heads/master' }}\n"
         "        uses: ./.github/actions/vcpkg-cache-save\n",
         "        if: ${{ github.ref == 'refs/heads/master' }}\n        uses: ./.github/actions/vcpkg-cache-save\n"),
    ]:
        assert job.count(viejo) == 1, f"Caché: no se encontró {viejo.strip()}"
        job = job.replace(viejo, nuevo)
    m = re.search(r"        uses: dtolnay/rust-toolchain@.*?\n\n", job, flags=re.S)
    assert m, "Caché: no se encontró la instalación de Rust"
    return job[:m.end()] + f"""      - name: Caché de Rust (dependencias compiladas)
        uses: Swatinem/rust-cache@e18b497796c12c097a38f9edb9d0641fb99eee32 # v2
        with:
          prefix-key: {clave_rust}
          save-if: ${{{{ github.ref == 'refs/heads/master' }}}}

""" + job[m.end():]


win = con_cache(win, "tr4-windows")


def escribir(nombre_archivo, titulo, trabajos):
    salida = (f"# Generado por generar_workflow.py a partir de flutter-build.yml (RustDesk oficial)\n"
              f"name: {titulo}\n\n{ENTRADAS}{env}\njobs:\n"
              f"  generate-bridge:\n    uses: ./.github/workflows/bridge.yml\n\n{trabajos}\n")
    dest = repo / ".github/workflows" / nombre_archivo
    dest.write_text(salida, encoding="utf-8", newline="\n")
    print("Escrito", dest)


escribir("tr4-windows.yml", "TR4 - Cliente Windows", topmost + win)

# ---------------------------------------------------------------------------------------------
# Android: APK arm64 (casi todos los teléfonos actuales), cliente completo, variante "android"
# de aplicar_marca.py. Firma con la clave de los secretos ANDROID_* del repositorio; sin ellos,
# el APK sale con una clave de depuración distinta en cada compilación (no sirve para actualizar).
apk = cortar(src, "  build-rustdesk-android:\n", "  build-rustdesk-android-universal:\n")
for arch in ("armv7-linux-androideabi", "x86_64-linux-android"):
    apk, n = re.subn(rf"\n          - \{{\n              arch: [a-z0-9_]+,\n              target: {arch},.*?\n            \}}",
                     "", apk, flags=re.S)
    assert n == 1, f"No se encontró la entrada {arch} en la matriz de Android"
assert apk.count(checkout) == 1, "No se encontró el checkout (Android)"
apk = apk.replace(checkout, checkout + """
      - name: Aplicar marca TR4
        shell: bash
        run: python3 tr4/aplicar_marca.py android
""", 1)
assert apk.count("rustdesk-${{ env.VERSION }}-${{ matrix.job.arch }}") >= 6
apk = apk.replace("rustdesk-${{ env.VERSION }}-${{ matrix.job.arch }}",
                  "tr4-soporte-${{ env.VERSION }}-${{ matrix.job.arch }}")
# La acción de firma deja "<nombre>-signed.apk"; se renombra para publicar tr4-soporte-<versión>-aarch64.apk
firmado = "${{steps.sign-rustdesk.outputs.signedReleaseFile}}"
final = "signed-apk/tr4-soporte-${{ env.VERSION }}-${{ matrix.job.arch }}.apk"
assert apk.count(firmado) == 2, "Cambió la salida de la firma del APK"
apk = apk.replace(firmado, final)
subir = "      - name: Upload Artifacts\n        if: env.ANDROID_SIGNING_KEY != null"
assert apk.count(subir) == 1
apk = apk.replace(subir, f"""      - name: Nombre final del APK firmado
        if: env.ANDROID_SIGNING_KEY != null
        shell: bash
        run: mv "{firmado}" "{final}"

{subir}""")
# Maven Central (repo.maven.apache.org) a veces responde "429 Too Many Requests" a las máquinas de
# GitHub y Gradle no puede bajar sus componentes. Un init script de Gradle cambia esa dirección por
# el espejo oficial de Google para todos los proyectos (también el plugin de Flutter).
paso_apk = "      - name: Build rustdesk\n        shell: bash\n"
assert apk.count(paso_apk) == 1, "No se encontró el paso Build rustdesk (Android)"
apk = apk.replace(paso_apk, """      - name: Gradle usa el espejo de Google para Maven Central
        shell: bash
        run: |
          mkdir -p ~/.gradle/init.d
          cat > ~/.gradle/init.d/tr4-espejo-maven.gradle <<'EOF'
          def espejo = 'https://maven-central.storage-download.googleapis.com/maven2/'
          def cambiar = { repos ->
              repos.configureEach { r ->
                  if (r instanceof MavenArtifactRepository && r.url.toString().startsWith('https://repo.maven.apache.org/maven2')) {
                      r.url = espejo
                  }
              }
          }
          beforeSettings { s ->
              cambiar(s.pluginManagement.repositories)
              cambiar(s.buildscript.repositories)
              cambiar(s.dependencyResolutionManagement.repositories)
          }
          allprojects { p ->
              cambiar(p.buildscript.repositories)
              cambiar(p.repositories)
          }
          EOF
          cat ~/.gradle/init.d/tr4-espejo-maven.gradle

""" + paso_apk, 1)

for marca in ("armv7-linux-androideabi,", "x86_64-linux-android,", "../rustdesk-"):
    assert marca not in apk, f"Quedó sin quitar (Android): {marca}"
apk = con_cache(apk, "tr4-android")

escribir("tr4-android.yml", "TR4 - Android", apk.rstrip("\n") + "\n")
