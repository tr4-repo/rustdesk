"""Aplica la marca TR4 y el servidor propio al código de RustDesk.

Se ejecuta en GitHub Actions justo después del checkout (ver tr4-windows.yml),
así el fork queda igual que el original y se puede sincronizar sin conflictos.

Uso:  python tr4/aplicar_marca.py [soporte|cliente]
  soporte  cliente completo (controlar y ser controlado) - por defecto
  cliente  ventana compacta "solo recibir conexiones" para equipos de clientes
"""
import os
import pathlib
import re
import shutil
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
NOMBRES = {"soporte": "TR4-Soporte", "cliente": "TR4-Asistencia"}
# Descripción en las propiedades del .exe y en el Administrador de tareas (admite espacios)
DESCRIPCIONES = {"soporte": "TR4 Soporte remoto", "cliente": "TR4 Asistencia remota"}

variante = sys.argv[1] if len(sys.argv) > 1 else "soporte"
if variante not in ("soporte", "cliente"):
    raise SystemExit(f"Variante desconocida: {variante}")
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

print(f"Variante: {variante} ({NOMBRE})")
