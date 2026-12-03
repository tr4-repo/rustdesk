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

for marca in ("target: aarch64-pc-windows-msvc", "windows-11-arm,", "Build pre-built MSI template"):
    assert marca not in win + topmost, f"Quedó sin quitar: {marca}"

salida = f"""# Generado por generar_workflow.py a partir de flutter-build.yml (RustDesk oficial)
name: TR4 - Cliente Windows

on:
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
{env}
jobs:
  generate-bridge:
    uses: ./.github/workflows/bridge.yml

{topmost}{win}
"""
dest = repo / ".github/workflows/tr4-windows.yml"
dest.write_text(salida, encoding="utf-8", newline="\n")
print("Escrito", dest)
