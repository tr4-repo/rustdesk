# TR4 RustDesk: servidor propio + cliente con logo

## 1. Servidor (ya instalado)

| Dato | Valor |
|---|---|
| Servidor | `167.114.118.180` |
| Dominio | `soporte.tr4srl.com` → registro A en Cloudflare, **Solo DNS (nube gris)** |
| Versión | RustDesk Server OSS 1.1.16 (gratis) |
| Carpeta | `C:\RustDesk-Server` (hbbs.exe, hbbr.exe y las claves `id_ed25519` / `id_ed25519.pub`) |
| Base de datos | `C:\Windows\ServiceProfiles\LocalService\AppData\Roaming\RustDesk\config\db_v2.sqlite3` (+ `-shm` y `-wal`) |
| Arranque | Tareas programadas `RustDesk-hbbs` y `RustDesk-hbbr` (al iniciar Windows, como SYSTEM, se reinician si fallan) |
| Firewall | TCP 21115-21119, UDP 21116 |
| **Clave pública** | `M5nC7Y3zGrqcZvkzfqtLaFZcvCgMDXTo81aRext9mB0=` |

**Importante:** haz una copia de `C:\RustDesk-Server\id_ed25519` (clave privada). Si se pierde,
el servidor genera otra y todos los clientes dejan de conectar hasta que se recompilen.

Comandos útiles (en el servidor, PowerShell como admin):

```powershell
Get-ScheduledTask RustDesk-* | Select TaskName, State          # estado
Stop-ScheduledTask RustDesk-hbbs; Start-ScheduledTask RustDesk-hbbs   # reiniciar
```

Para reinstalar o actualizar la versión: edita `$Version` en `tr4/servidor/instalar-servidor.ps1` y ejecútalo de nuevo.

### Página de descarga: https://soporte.tr4srl.com

Por teléfono: *"entre a soporte.tr4srl.com y presione Descargar"*. La página (con los pasos para
ejecutar TR4-Asistencia remota) la sirve **Caddy** en el mismo servidor, con HTTPS gratuito de
Let's Encrypt que se renueva solo. No interfiere con RustDesk (usa los puertos 80/443).

| Dato | Valor |
|---|---|
| Carpeta | `C:\RustDesk-Web` (`caddy.exe`, `Caddyfile`, `plantilla.html`, `sitio\`, `datos\` = certificados, `logs\`) |
| Instaladores publicados | `C:\RustDesk-Web\sitio\tr4-cliente-<versión>-x86_64.exe` y `tr4-soporte-<versión>-aarch64.apk` (junto a `index.html`) |
| Arranque | Tarea programada `RustDesk-Web` (al iniciar Windows, como SYSTEM, se reinicia si falla) |
| Firewall | Regla "RustDesk Web (HTTP/HTTPS)", TCP 80 y 443 |
| Página | Un solo HTML (logo e iconos incrustados como SVG); lo único aparte es el `.exe` |

**Después de cada compilación nueva**, en el servidor (PowerShell como admin):

```powershell
powershell -ExecutionPolicy Bypass -File C:\RustDesk-Web\actualizar-descarga.ps1
```

Baja el último `tr4-cliente-*.exe` y el último `tr4-soporte-*.apk` de la release y regenera la página
con las versiones nuevas. La página detecta si se abre desde un teléfono Android: entonces muestra
primero el botón del APK y sus pasos (instalar, Play Protect, compartir pantalla, Accesibilidad).
Para cambiar textos o diseño edita `tr4/servidor/web/plantilla.html`, cópiala a `C:\RustDesk-Web\` y ejecuta
el mismo comando. Para reinstalar todo: copia `tr4/servidor/web` al servidor y ejecuta `instalar-web.ps1`.

## 2. Usarlo YA con el cliente oficial (sin logo)

En cada PC: RustDesk → Ajustes → Red → Servidor ID/Relay:
- Servidor ID: `soporte.tr4srl.com`
- Key: `M5nC7Y3zGrqcZvkzfqtLaFZcvCgMDXTo81aRext9mB0=`

O renombra el instalador oficial a:
`rustdesk-host=soporte.tr4srl.com,key=M5nC7Y3zGrqcZvkzfqtLaFZcvCgMDXTo81aRext9mB0=.exe`
y queda configurado solo.

## 3. Cliente propio con logo TR4 (gratis, compilado en GitHub)

**Versión actual (1.5.3):** https://github.com/tr4-repo/rustdesk/releases/tag/tr4

Cada compilación genera dos variantes:

| Archivo | Nombre de la app | Para quién | Qué hace |
|---|---|---|---|
| `tr4-soporte-1.5.3-x86_64.exe/.msi` | `TR4-Soporte` | Tú y tus técnicos | Cliente completo: controlar otros equipos y ser controlado |
| `tr4-cliente-1.5.3-x86_64.exe/.msi` | `TR4-Asistencia` | Equipos de tus clientes | Ventana compacta "solo recibir": muestra ID y contraseña, no puede controlar a otros |

Ambas usan el icono TR4 de asistencia (hexágono azul con una insignia verde de auriculares).
En la variante **cliente** el acceso directo del escritorio se llama **"TR4-Asistencia remota"**.

**Nombre propio (sin "RustDesk"):** cada variante se instala con su nombre en
`C:\Program Files\<nombre>\<nombre>.exe`, con su propio servicio de Windows y su propia
configuración (`%AppData%\<nombre>`). El título de ventana y los textos de la interfaz usan ese
nombre, y la app muestra "Con tecnología de RustDesk". En las propiedades del `.exe` figura
"TR4 Soporte remoto" / "TR4 Asistencia remota" como producto; el copyright original de RustDesk
se mantiene, como pide la licencia. Al ser un cliente personalizado, no ofrece actualizar a la
versión oficial de RustDesk. Los nombres están en `NOMBRES` de `tr4/aplicar_marca.py`
(solo letras, números y guion).

**Cambiar de una versión llamada "RustDesk" a una con nombre propio:** desinstala primero la
anterior (Configuración → Aplicaciones → RustDesk). La nueva es otra aplicación para Windows:
se instala en otra carpeta y genera **un ID y una contraseña nuevos**.

El MSI muestra como "licencia" la política de privacidad de RustDesk; con nombre propio, el
instalador oficial sustituye en ese texto "RustDesk/Purslane" por el nombre de la app. Si TR4
quiere su propio texto, se cambia en `res/msi/Package/License.rtf` (desde `aplicar_marca.py`).

**Transferir archivo sin volver a pedir contraseña:** dentro de una sesión abierta, el menú del rayo
(Transferir archivo, Ver cámara, Terminal) entra sin contraseña aunque el cliente haya aceptado la
conexión con el botón **Aceptar**. En RustDesk original eso solo funciona si el técnico escribió la
contraseña. Lo hace `aplicar_marca.py` (parches en `src/server/connection.rs` y `src/client.rs`) y
solo vale mientras la sesión principal siga abierta. Hace falta la versión nueva en los dos lados:
el técnico (TR4-Soporte) y el equipo del cliente (TR4-Asistencia o el APK). Con un equipo que tenga
una versión anterior, vuelve a pedir contraseña como antes.

**Escala adaptativa por defecto:** al conectarse a un equipo, su pantalla se ajusta a la ventana en
vez de verse a tamaño real con barras de desplazamiento. Vale para equipos que aún no se habían
usado; en los demás se cambia una vez en la barra superior de la sesión (icono del monitor → Escala adaptativa) y queda
recordado. Se puede cambiar en Ajustes → Pantalla → Estilo de vista predeterminado.

**Actualización automática (Windows instalado):** el servicio de TR4-Soporte / TR4-Asistencia
revisa el Release **tr4** 30 s después de arrancar y luego una vez al día. Si hay una compilación
más nueva **publicada como actualización** y nadie está conectado a ese equipo, la descarga, comprueba
la firma de TR4 y el sha256 del `.exe`, y la instala sola. Ya no acepta versiones de RustDesk oficial
(solo la clave de TR4). La versión es el número de compilación: la fecha UTC del commit
(`AAAAMMDDhhmmss`, aparece en el log como `TR4: compilación instalada ..., publicada ...`).

- **Clave (una sola vez):** ejecuta en esta PC
  `powershell -ExecutionPolicy Bypass -File tr4\herramientas\crear-clave-actualizacion.ps1`. Escribe
  `tr4/actualizacion/clave-publica.txt` (se sube al repositorio), guarda la parte privada en
  `Documents\TR4-clave-actualizacion` y la copia al portapapeles para el secreto
  **`TR4_UPDATE_ED25519_SEED`** de GitHub. Guárdala en un lugar seguro: si se pierde, los equipos
  instalados dejan de aceptar actualizaciones hasta reinstalarlos a mano. Sin `clave-publica.txt`
  se compila como antes, sin actualización automática.
- **Publicar una versión:** compila (**"TR4 - Cliente Windows"**), pruébala y luego
  **Actions → "TR4 - Publicar actualización" → Run workflow** (1 min). Mientras no se ejecute, los
  equipos no se actualizan, aunque el `.exe` nuevo ya esté en el Release. Si después se reemplaza el
  `.exe` del Release (por ejemplo, firmado con el certificado), hay que ejecutarlo otra vez.
- Solo se actualizan equipos con una versión que ya traiga esto: la primera vez hay que instalarla
  a mano. La casilla "Actualización automática" de Ajustes se oculta (siempre está activa).
- Android no puede instalar solo: el APK nuevo se instala a mano.

### Android: `tr4-soporte-1.5.3-aarch64.apk`

Cliente completo (dar y recibir soporte) para teléfonos y tabletas Android de 64 bits (casi todos
los actuales). Se compila aparte: **Actions → "TR4 - Android" → Run workflow** (~40-60 min) y queda
en la misma release **tr4**.

| Dato | Valor |
|---|---|
| Nombre bajo el icono | **TR4 Soporte** (también en Ajustes → Accesibilidad) |
| Identificador | `com.tr4srl.soporte` — distinto del de RustDesk, así que pueden convivir. **No cambiarlo nunca**: con otro, Android lo trata como otra app y no se puede actualizar encima |
| Servidor y clave | Integrados, igual que en Windows |
| Firma | Con la clave de los secretos `ANDROID_*` del repositorio (ver abajo) |

**Clave de firma (una sola vez):** ejecuta en esta PC
`powershell -ExecutionPolicy Bypass -File tr4\herramientas\crear-clave-android.ps1`. Crea
`Documents\TR4-clave-android\tr4-android.jks`, copia su texto al portapapeles y explica qué cuatro
secretos crear en GitHub (Settings → Secrets and variables → Actions). Guarda el `.jks` y su
contraseña en un lugar seguro: **si se pierden, los teléfonos no aceptan las actualizaciones** y hay
que desinstalar e instalar de nuevo. Sin esos secretos el APK sale con una firma temporal distinta en
cada compilación (sirve para probar, no para repartir).

Para que un ingeniero controle el teléfono, en el teléfono hay que permitir **"Instalar apps
desconocidas"** (solo al instalar), conceder **grabar la pantalla** (Android lo pide en cada sesión)
y activar **TR4 Soporte** en **Ajustes → Accesibilidad** (para que funcionen los toques). Los pasos
para el usuario están en https://soporte.tr4srl.com.

Al iniciar el servicio, la app muestra un aviso propio de TR4 (en lugar del aviso general de estafas de
RustDesk): compartir solo si el usuario pidió ayuda a TR4, y verificar en soporte.tr4srl.com. El texto
está en `TEXTOS_ANDROID` de `tr4/aplicar_marca.py`. La notificación fija mientras el servicio está
activo también dice **TR4 Soporte** (no "RustDesk").

## 4. Cómo trabajar con este repositorio

Todo lo propio de TR4 vive en la carpeta `tr4/` de https://github.com/tr4-repo/rustdesk
(el resto es el código de RustDesk sin tocar, así se puede sincronizar con el original).

1. Cambia lo que necesites dentro de `tr4/` (en la web de GitHub, en una copia local o con Claude Code en la nube).
2. Sube el cambio a `master`.
3. En GitHub: **Actions → "TR4 - Cliente Windows" → Run workflow**. Tarda ~40-60 min y deja el
   `.exe` y el `.msi` de ambas variantes en **Releases → tr4**. Para el APK, lo mismo con **"TR4 - Android"**.
4. En el servidor, publica el instalador nuevo en la página: `C:\RustDesk-Web\actualizar-descarga.ps1`.

El "Custom Client Generator" de RustDesk es de pago (Pro); compilar el código abierto en GitHub
Actions es gratis en repositorios públicos. El cliente compilado trae el servidor y la clave ya
integrados, el icono TR4 (en `.exe`, barra de tareas, bandeja) y el logo TR4 en la pantalla principal.

### Contenido de `tr4/`

| Ruta | Qué es |
|---|---|
| `aplicar_marca.py` | Lo ejecuta el workflow al compilar: copia los iconos, fija servidor/clave y nombre; en la variante cliente, el modo "solo recibir" y el acceso directo; en la variante android, nombre, identificador e iconos de Android |
| `res/` | Iconos (hexágono azul + auriculares) y `logo.png`, generados desde `marca/TR4Logo.svg`; `res/android/` = los mismos en formato Android |
| `marca/` | `TR4Logo.svg` (logo original) |
| `herramientas/generar_iconos.py` | Regenera `res/` si cambias el logo (`pip install resvg-py pillow`, luego `python tr4/herramientas/generar_iconos.py`) |
| `herramientas/generar_workflow.py` | Regenera `.github/workflows/tr4-windows.yml` (Windows x64) y `tr4-android.yml` (Android arm64) desde el `flutter-build.yml` oficial: `python tr4/herramientas/generar_workflow.py` |
| `herramientas/crear-clave-android.ps1` | Crea la clave de firma del APK (una sola vez) |
| `herramientas/crear-clave-actualizacion.ps1` | Crea la clave que firma las actualizaciones automáticas de Windows (una sola vez) |
| `herramientas/firmar_actualizacion.py` | Firma `tr4-<variante>-update.json`; lo usa el workflow "TR4 - Publicar actualización" |
| `actualizacion/` | `tr4_actualizacion.rs` (código que `aplicar_marca.py` añade al cliente) y `clave-publica.txt` |
| `herramientas/limpiar-instalacion.ps1` | Quita una instalación de TR4-Soporte / TR4-Asistencia que quedó a medias o que no se deja desinstalar (como administrador) |
| `servidor/instalar-servidor.ps1` | Instala RustDesk Server (hbbs/hbbr) en Windows Server |
| `servidor/web/` | Página de descarga: `instalar-web.ps1`, `actualizar-descarga.ps1`, `Caddyfile`, `plantilla.html` |

Notas:
- Las compilaciones guardan en caché de GitHub las librerías (vcpkg) y las dependencias de Rust ya
  compiladas: la primera tras un cambio de versión tarda ~50 min, las siguientes bastante menos. Si
  alguna vez falla algo raro, se puede borrar en **Actions → Management → Caches** y compilar de nuevo.
- El `.exe` no va firmado digitalmente: Windows SmartScreen mostrará un aviso la primera vez
  ("Más información → Ejecutar de todas formas").
- Si en un equipo que tenía una versión anterior el icono no cambia tras reinstalar, es la caché
  de iconos de Windows (reiniciar el Explorador o el equipo lo corrige).
- Licencia: AGPL-3.0, como RustDesk. El repositorio debe seguir siendo público mientras se repartan
  los instaladores.
