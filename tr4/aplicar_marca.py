"""Aplica la marca TR4 y el servidor propio al código de RustDesk.

Se ejecuta en GitHub Actions justo después del checkout (ver tr4-windows.yml),
así el fork queda igual que el original y se puede sincronizar sin conflictos.

Uso:  python tr4/aplicar_marca.py [soporte|cliente|android]
  soporte  cliente completo (controlar y ser controlado) - por defecto
  cliente  ventana compacta "solo recibir conexiones" para equipos de clientes
  android  APK de Android, cliente completo (como "soporte") con nombre, identificador e iconos propios
"""
import base64
import datetime
import os
import pathlib
import re
import shutil
import subprocess
import sys

# Dominio (registro A en Cloudflare, "Solo DNS") -> 167.114.118.180.
# Si el servidor cambia de IP, basta con actualizar el DNS; no hay que recompilar.
SERVIDOR = "soporte.tr4srl.com"
CLAVE = "M5nC7Y3zGrqcZvkzfqtLaFZcvCgMDXTo81aRext9mB0="
ACCESO_DIRECTO = "TR4-Asistencia remota"  # nombre del icono del escritorio (variante cliente)
EMPRESA = "TR4"

# Nombre interno de la app (carpeta de instalación, servicio de Windows, .exe instalado, título
# de ventana y textos de la interfaz). Solo letras, números y guion: los comandos del servicio
# de Windows no lo ponen entre comillas.
NOMBRES = {"soporte": "TR4-Soporte", "cliente": "TR4-Asistencia", "android": "TR4-Soporte"}
# Descripción en las propiedades del .exe y en el Administrador de tareas (admite espacios)
DESCRIPCIONES = {"soporte": "TR4 Soporte remoto", "cliente": "TR4 Asistencia remota", "android": "TR4 Soporte remoto"}

# Android: nombre bajo el icono y identificador del paquete. El identificador distingue la app de
# RustDesk oficial (pueden convivir en el mismo teléfono) y no debe cambiar nunca: con otro, Android
# la trata como una app distinta y no se puede actualizar encima.
ANDROID_ETIQUETA = "TR4 Soporte"
ANDROID_ID = "com.tr4srl.soporte"

variante = sys.argv[1] if len(sys.argv) > 1 else "soporte"
if variante not in NOMBRES:
    raise SystemExit(f"Variante desconocida: {variante}")
TEXTOS_ANDROID = {
    "es": {
        "scam_title": "Solo para soporte de TR4",
        "scam_text1": "Inicie el servicio solo si usted pidió ayuda a TR4 y está hablando con alguien de TR4 que conoce. Mientras esté activo, el técnico puede ver y controlar este teléfono.",
        "scam_text2": "Si alguien le llama sin que usted lo haya pedido, no continúe: cuelgue y verifique en soporte.tr4srl.com. TR4 nunca le pedirá contraseñas ni datos bancarios.",
        "Show RustDesk": "Mostrar TR4 Soporte",
        "android_input_permission_tip2": "En la página de ajustes que se abrirá, entre en [Apps instaladas] o [Servicios instalados] y active [TR4 Soporte]. Si Android dice Configuración restringida, vaya antes a Ajustes > Aplicaciones > TR4 Soporte > menú ⋮ > Permitir ajustes restringidos.",
    },
    "en": {
        "scam_title": "For TR4 support only",
        "scam_text1": "Start the service only if you asked TR4 for help and you are talking to someone from TR4 you know. While it is on, the technician can see and control this phone.",
        "scam_text2": "If someone calls you without you asking, do not continue: hang up and check at soporte.tr4srl.com. TR4 will never ask for passwords or bank details.",
        "android_input_permission_tip2": "On the settings page that opens, go to [Installed apps] or [Installed services] and turn on [TR4 Soporte]. If Android says Restricted setting, first go to Settings > Apps > TR4 Soporte > menu ⋮ > Allow restricted settings.",
    },
}

NOMBRE, DESCRIPCION = NOMBRES[variante], DESCRIPCIONES[variante]
if not re.fullmatch(r"[A-Za-z0-9-]+", NOMBRE):
    raise SystemExit(f"Nombre de app no válido: {NOMBRE}")

raiz = pathlib.Path(__file__).resolve().parent.parent
res = pathlib.Path(__file__).resolve().parent / "res"


def parchear(ruta, patron, reemplazo, descripcion, flags=0):
    """Reemplaza exactamente una coincidencia o falla (para notar si RustDesk cambia el código)."""
    archivo = raiz / ruta
    txt = archivo.read_text(encoding="utf-8")
    txt, n = re.subn(patron, lambda _: reemplazo, txt, flags=flags)
    if n != 1:
        raise SystemExit(f"No se pudo aplicar '{descripcion}' en {ruta} (coincidencias: {n})")
    archivo.write_text(txt, encoding="utf-8")
    print(f"{ruta} -> {descripcion}")


copias = {
    "icon.ico": ["res/icon.ico"],
    "tray-icon.ico": ["res/tray-icon.ico"],
    "app_icon.ico": ["flutter/windows/runner/resources/app_icon.ico"],
    "icon.png": ["res/icon.png", "flutter/assets/icon.png"],
    "mac-icon.png": ["res/mac-icon.png"],
    "32x32.png": ["res/32x32.png"],
    "64x64.png": ["res/64x64.png"],
    "128x128.png": ["res/128x128.png"],
    "128x128@2x.png": ["res/128x128@2x.png"],
    "logo.png": ["flutter/assets/logo.png"],
    "icon.svg": ["flutter/assets/icon.svg"],
}
# Ambas variantes usan el mismo icono (hexágono azul + auriculares)
for origen, destinos in copias.items():
    for d in destinos:
        shutil.copyfile(res / origen, raiz / d)
        print(f"copiado {origen} -> {d}")

# Servidor y clave integrados
parchear("libs/hbb_common/src/config.rs",
         r'pub const RENDEZVOUS_SERVERS: &\[&str\] = &\[[^\]]*\];',
         f'pub const RENDEZVOUS_SERVERS: &[&str] = &["{SERVIDOR}"];',
         f"servidor {SERVIDOR}")
parchear("libs/hbb_common/src/config.rs",
         r'pub const RS_PUB_KEY: &str = "[^"]*";',
         f'pub const RS_PUB_KEY: &str = "{CLAVE}";',
         f"clave {CLAVE}")

# RustDesk cree que usa el servidor público si nadie escribió uno en Ajustes,
# aunque esté integrado en el código. Se considera público solo si el integrado es de rustdesk.com.
parchear("src/common.rs",
         r'pub fn using_public_server\(\) -> bool \{\n\s*crate::get_custom_rendezvous_server\(get_option\("custom-rendezvous-server"\)\)\.is_empty\(\)\n\}',
         'pub fn using_public_server() -> bool {\n'
         '    crate::get_custom_rendezvous_server(get_option("custom-rendezvous-server")).is_empty()\n'
         '        && hbb_common::config::RENDEZVOUS_SERVERS.iter().any(|s| is_public(s))\n'
         '}',
         "aviso de servidor publico corregido")

# Nombre propio en vez de "RustDesk" (mismo mecanismo que usan los clientes personalizados
# oficiales: los textos de la interfaz cambian "RustDesk" por este nombre y se muestra
# "Con tecnología de RustDesk"). El copyright original (LegalCopyright) no se toca.
parchear("libs/hbb_common/src/config.rs",
         r'pub static ref APP_NAME: RwLock<String> = RwLock::new\("RustDesk"\.to_owned\(\)\);',
         f'pub static ref APP_NAME: RwLock<String> = RwLock::new("{NOMBRE}".to_owned());',
         f"nombre de la app {NOMBRE}")
for campo, valor in (("CompanyName", EMPRESA), ("FileDescription", DESCRIPCION), ("ProductName", DESCRIPCION)):
    parchear("flutter/windows/runner/Runner.rc",
             rf'VALUE "{campo}", "[^"]*" "\\0"',
             f'VALUE "{campo}", "{valor}" "\\0"',
             f"{campo} del .exe")
for cargo in ("Cargo.toml", "libs/portable/Cargo.toml"):
    for campo in ("ProductName", "FileDescription"):
        parchear(cargo, rf'(?m)^{campo} = "[^"]*"$', f'{campo} = "{DESCRIPCION}"', f"{campo} ({cargo})")

# Transferir archivo, Ver cámara y Terminal desde el menú de una sesión abierta sin volver a pedir
# contraseña, también cuando el cliente entró tocando "Aceptar" (RustDesk solo lo hace si el técnico
# escribió la contraseña). El equipo que recibe recuerda la sesión aceptada y deja entrar las
# conexiones nuevas con el mismo número de sesión mientras la principal siga abierta. Ese número es
# aleatorio, viaja cifrado y solo lo conoce el técnico de esa sesión. Contra un equipo sin este
# cambio todo sigue como en RustDesk: pide contraseña o que acepten de nuevo.
conexion = "src/server/connection.rs"
parchear(conexion,
         re.escape("const SESSION_TIMEOUT: Duration = Duration::from_secs(30);\n"),
         "const SESSION_TIMEOUT: Duration = Duration::from_secs(30);\n"
         'const TR4_SESION_ACEPTADA: &str = "tr4:aceptada-con-clic";\n',
         "marca de sesión aceptada con clic")
parchear(conexion,
         re.escape("                        ipc::Data::Authorize => {\n"
                   "                            conn.set_conn_audit_primary_auth(ConnAuditPrimaryAuth::Click);\n"),
         "                        ipc::Data::Authorize => {\n"
         "                            conn.set_conn_audit_primary_auth(ConnAuditPrimaryAuth::Click);\n"
         "                            if !conn.authorized {\n"
         "                                raii::AuthedConnID::update_or_insert_session(\n"
         "                                    conn.session_key(),\n"
         "                                    Some(TR4_SESION_ACEPTADA.to_owned()),\n"
         "                                    None,\n"
         "                                );\n"
         "                            }\n",
         "recordar la sesión al aceptar")
parchear(conexion,
         re.escape("        if let Some(session) = session {\n"
                   "            if !self.lr.password.is_empty()\n"),
         "        if let Some(session) = session {\n"
         "            if !tfa && session.random_password == TR4_SESION_ACEPTADA {\n"
         "                self.set_conn_audit_primary_auth(ConnAuditPrimaryAuth::Click);\n"
         '                log::info!("is recent session (accepted by click)");\n'
         "                return true;\n"
         "            }\n"
         "            if !self.lr.password.is_empty()\n",
         "entrar sin contraseña a una sesión aceptada")
parchear("src/client.rs",
         re.escape("    pub fn get_conn_token(&self) -> Option<String> {\n"
                   "        if self.password.is_empty() {\n"
                   "            return None;\n"
                   "        }\n"),
         "    pub fn get_conn_token(&self) -> Option<String> {\n",
         "el menú de la sesión pasa su número aunque no haya contraseña")

# Al conectarse a un equipo, la pantalla remota se ajusta a la ventana ("Escala adaptativa") en vez
# de mostrarse a tamaño real con barras de desplazamiento. Es el valor de fábrica de "Estilo de vista
# predeterminado" (Ajustes > Pantalla); vale para equipos nuevos en la lista, los ya usados recuerdan
# su propia escala. En Android RustDesk ya lo trae así.
parchear("libs/hbb_common/src/config.rs",
         re.escape('keys::OPTION_VIEW_STYLE => self.get_string(key, "original", vec!["adaptive"]),'),
         'keys::OPTION_VIEW_STYLE => self.get_string(key, "adaptive", vec!["original"]),',
         "escala adaptativa por defecto")

# El paso del MSI en el workflow lee estos valores (renombra rustdesk.exe y usa --app-name)
if os.environ.get("GITHUB_ENV"):
    with open(os.environ["GITHUB_ENV"], "a", encoding="utf-8") as env:
        env.write(f"TR4_APP_NAME={NOMBRE}\nTR4_EMPRESA={EMPRESA}\n")

if variante == "cliente":
    parchear("libs/hbb_common/src/config.rs",
             r'pub fn is_incoming_only\(\) -> bool \{.*?\n\}',
             'pub fn is_incoming_only() -> bool {\n    true\n}',
             "modo solo recibir conexiones", flags=re.S)

    # Acceso directo del escritorio con nombre propio.
    # 1) Instalador .exe (código Rust): copia RustDesk.lnk al escritorio público con otro nombre...
    parchear("src/platform/windows.rs",
             re.escape(r'"copy /Y \"{}\\{}.lnk\" \"%PUBLIC%\\Desktop\\\"",'),
             r'"copy /Y \"{}\\{}.lnk\" \"%PUBLIC%\\Desktop\\' + ACCESO_DIRECTO + r'.lnk\"",',
             "acceso directo del escritorio (exe)")
    # ...y lo borra al desinstalar (además del nombre original).
    borrar_original = r'if exist \"%PUBLIC%\\Desktop\\{app_name}.lnk\" del /f /q \"%PUBLIC%\\Desktop\\{app_name}.lnk\"'
    borrar_nuevo = (r'if exist \"%PUBLIC%\\Desktop\\' + ACCESO_DIRECTO + r'.lnk\" del /f /q \"%PUBLIC%\\Desktop\\'
                    + ACCESO_DIRECTO + r'.lnk\"')
    parchear("src/platform/windows.rs", re.escape(borrar_original),
             borrar_original + "\n    " + borrar_nuevo,
             "desinstalar borra el acceso directo (exe)")
    # 2) Instalador .msi (WiX)
    parchear("res/msi/Package/Components/RustDesk.wxs",
             re.escape('<Shortcut Id="App.Desktop.Shortcut" Name="!(loc.SC_Client)"'),
             f'<Shortcut Id="App.Desktop.Shortcut" Name="{ACCESO_DIRECTO}"',
             "acceso directo del escritorio (msi)")

# Actualización automática de los equipos con TR4 instalado en Windows (ver LEEME.md). El servicio
# revisa una vez al día el Release "tr4" del fork y, si hay una compilación más nueva firmada con
# la clave de TR4 y nadie está conectado, la descarga, comprueba su sha256 y la instala. Las
# versiones oficiales de RustDesk ya no se aceptan (su clave se reemplaza por la de TR4).
# Mientras no exista la clave pública, se compila como antes, sin actualización automática.
clave_actualizacion = raiz / "tr4/actualizacion/clave-publica.txt"
if variante in ("soporte", "cliente") and not clave_actualizacion.exists():
    print("AVISO: falta tr4/actualizacion/clave-publica.txt; se compila sin actualización automática")
elif variante in ("soporte", "cliente"):
    publica = base64.b64decode(clave_actualizacion.read_text(encoding="ascii").strip(), validate=True)
    if len(publica) != 32:
        raise SystemExit("clave-publica.txt debe ser una clave ed25519 de 32 bytes en base64")
    # Número de compilación: fecha UTC del commit compilado (siempre crece con cada commit nuevo)
    momento = subprocess.run(["git", "log", "-1", "--format=%ct"], cwd=raiz, check=True,
                             capture_output=True, text=True).stdout.strip()
    compilacion = datetime.datetime.fromtimestamp(int(momento), datetime.timezone.utc).strftime("%Y%m%d%H%M%S")
    modulo = (raiz / "tr4/actualizacion/tr4_actualizacion.rs").read_text(encoding="utf-8")
    modulo = modulo.replace("__TR4_COMPILACION__", compilacion).replace("__TR4_METADATOS__", f"tr4-{variante}-update.json")
    (raiz / "src/tr4_actualizacion.rs").write_text(modulo, encoding="utf-8")
    print(f"src/tr4_actualizacion.rs -> compilación {compilacion}")
    actualizador = '#[cfg(not(any(target_os = "android", target_os = "ios")))]\nmod updater;\n'
    parchear("src/lib.rs", re.escape(actualizador),
             actualizador + actualizador.replace("mod updater;", "mod tr4_actualizacion;"),
             "módulo de actualización TR4")
    parchear("src/updater.rs",
             re.escape("    if !(manually || config::Config::get_bool_option(keys::OPTION_ALLOW_AUTO_UPDATE)) {\n"
                       "        return Ok(());\n"
                       "    }\n"
                       "    do_check_software_update()?;\n"),
             "    let _ = manually;\n"
             "    crate::tr4_actualizacion::buscar_version_nueva()?;\n",
             "buscar versiones en el Release tr4 (siempre activo)")
    firma_fn = ("pub(super) fn verified_update_artifact_from_release_page_url(\n"
                "    update_url: &str,\n"
                "    query: &UpdateArtifactQuery<'_>,\n"
                ") -> ResultType<VerifiedUpdateArtifact> {\n")
    parchear("src/updater/artifact.rs", re.escape(firma_fn),
             "#[allow(unreachable_code)]\n" + firma_fn
             + "    return crate::tr4_actualizacion::artefacto_verificado(query);\n",
             "datos de actualización firmados por TR4")
    parchear("src/updater/artifact.rs", re.escape('    if owner != "rustdesk"\n'),
             '    if owner != "tr4-repo"\n', "descargar solo del fork tr4-repo")
    bytes_clave = ", ".join(str(b) for b in publica)
    parchear("src/update_metadata.rs",
             r'const TRUSTED_UPDATE_KEYS: &\[TrustedUpdateKey\] = &\[TrustedUpdateKey \{.*?\n\}\];',
             "const TRUSTED_UPDATE_KEYS: &[TrustedUpdateKey] = &[TrustedUpdateKey {\n"
             '    key_id: "tr4-ed25519-1",\n'
             "    algorithm: SIGNATURE_ALGORITHM,\n"
             f"    public_key: [{bytes_clave}],\n"
             "}];",
             "solo se acepta la clave de TR4", flags=re.S)
    # La casilla "Actualización automática" no podría apagarse (guarda "" al desmarcar) y aquí
    # siempre está activa: se oculta. Para frenar una versión basta con no publicarla.
    parchear("flutter/lib/desktop/pages/desktop_setting_page.dart",
             re.escape("      if (showAutoUpdate)\n"),
             "      if (false && showAutoUpdate)\n",
             "ocultar la casilla de actualización automática")
    if os.environ.get("GITHUB_ENV"):
        with open(os.environ["GITHUB_ENV"], "a", encoding="utf-8") as env:
            env.write(f"TR4_COMPILACION={compilacion}\n")

if variante == "android":
    app = "flutter/android/app"
    # Solo cambia applicationId (el identificador instalado). El paquete de las clases Kotlin
    # (namespace com.carriez.flutter_hbb) se queda igual: el código usa context.packageName y
    # el puente con Rust va por ffi.FFI, así que no depende de ese nombre.
    parchear(f"{app}/build.gradle",
             re.escape('applicationId "com.carriez.flutter_hbb"'),
             f'applicationId "{ANDROID_ID}"',
             f"identificador {ANDROID_ID}")
    parchear(f"{app}/src/main/AndroidManifest.xml",
             re.escape('android:label="RustDesk"'),
             f'android:label="{ANDROID_ETIQUETA}"',
             "nombre bajo el icono")
    parchear(f"{app}/src/main/AndroidManifest.xml",
             re.escape('android:label="RustDesk Input"'),
             f'android:label="{ANDROID_ETIQUETA}"',
             "nombre en Ajustes > Accesibilidad")
    strings = raiz / f"{app}/src/main/res/values/strings.xml"
    txt = strings.read_text(encoding="utf-8")
    if txt.count("RustDesk") != 3:
        raise SystemExit(f"strings.xml cambió: {txt.count('RustDesk')} apariciones de RustDesk (se esperaban 3)")
    strings.write_text(txt.replace("RustDesk", ANDROID_ETIQUETA), encoding="utf-8")
    print(f"{app}/src/main/res/values/strings.xml -> textos con {ANDROID_ETIQUETA}")
    # Notificación fija mientras el servicio está activo, su categoría en Ajustes > Notificaciones
    # y el aviso al arrancar el teléfono (están escritos en el código Kotlin, no en strings.xml)
    kotlin = f"{app}/src/main/kotlin/com/carriez/flutter_hbb"
    parchear(f"{kotlin}/MainService.kt",
             re.escape('const val DEFAULT_NOTIFY_TITLE = "RustDesk"'),
             f'const val DEFAULT_NOTIFY_TITLE = "{ANDROID_ETIQUETA}"',
             "título de la notificación")
    parchear(f"{kotlin}/MainService.kt",
             re.escape('val channelName = "RustDesk Service"'),
             f'val channelName = "{ANDROID_ETIQUETA}"',
             "nombre del canal de notificaciones")
    parchear(f"{kotlin}/MainService.kt",
             re.escape('description = "RustDesk Service Channel"'),
             f'description = "{ANDROID_ETIQUETA}"',
             "descripción del canal de notificaciones")
    parchear(f"{kotlin}/BootReceiver.kt",
             re.escape('"RustDesk is Open"'),
             f'"{ANDROID_ETIQUETA} está abierto"',
             "aviso al arrancar el teléfono")
    # Iconos (generados por herramientas/generar_iconos.py con los mismos nombres y tamaños)
    for origen in sorted((res / "android").rglob("*.png")):
        destino = raiz / app / "src/main/res" / origen.relative_to(res / "android")
        if not destino.exists():
            raise SystemExit(f"No existe {destino} en el código de RustDesk")
        shutil.copyfile(origen, destino)
        print(f"copiado android/{origen.relative_to(res / 'android').as_posix()}")
    # Aviso que aparece al iniciar el servicio (el de RustDesk habla de estafas en general; este
    # explica cuándo es seguro aceptar soporte de TR4) y ayuda de Accesibilidad con el nombre real
    # del servicio. En español e inglés, según el idioma del teléfono.
    for idioma, textos in TEXTOS_ANDROID.items():
        for clave, valor in textos.items():
            parchear(f"src/lang/{idioma}.rs",
                     rf'\("{clave}", "[^"]*"\)',
                     f'("{clave}", "{valor}")',
                     f"texto TR4 ({clave})")
    if os.environ.get("GITHUB_ENV"):
        with open(os.environ["GITHUB_ENV"], "a", encoding="utf-8") as env:
            env.write(f"TR4_ANDROID_ID={ANDROID_ID}\n")

print(f"Variante: {variante} ({NOMBRE})")
