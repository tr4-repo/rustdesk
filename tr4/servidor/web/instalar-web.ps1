# Instala la página de descarga https://soporte.tr4srl.com (Caddy + HTTPS automático de Let's Encrypt)
# Requisitos: el registro DNS soporte.tr4srl.com apunta a este servidor en "Solo DNS" y los puertos 80/443 están libres.
$ErrorActionPreference = 'Stop'
$ProgressPreference    = 'SilentlyContinue'
$Dir = 'C:\RustDesk-Web'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

foreach ($d in $Dir, "$Dir\sitio", "$Dir\datos", "$Dir\logs") { New-Item -ItemType Directory -Force $d | Out-Null }

# 1. Caddy: última versión oficial, verificada con su suma SHA-512
if (Get-ScheduledTask -TaskName 'RustDesk-Web' -ErrorAction SilentlyContinue) { Stop-ScheduledTask -TaskName 'RustDesk-Web' }
Get-Process caddy -ErrorAction SilentlyContinue | Stop-Process -Force
$rel  = Invoke-RestMethod 'https://api.github.com/repos/caddyserver/caddy/releases/latest' -Headers @{ 'User-Agent' = 'tr4-web' }
$zipA = $rel.assets | Where-Object { $_.name -match '_windows_amd64\.zip$' } | Select-Object -First 1
$sumA = $rel.assets | Where-Object { $_.name -match '_checksums\.txt$' } | Select-Object -First 1
$zip  = Join-Path $env:TEMP $zipA.name
Invoke-WebRequest $zipA.browser_download_url -OutFile $zip -UseBasicParsing
$sumas = Join-Path $env:TEMP $sumA.name
Invoke-WebRequest $sumA.browser_download_url -OutFile $sumas -UseBasicParsing
$linea = Get-Content $sumas | Where-Object { $_ -match [regex]::Escape($zipA.name) } | Select-Object -First 1
Remove-Item $sumas
if (-not $linea) { throw "No se encontró la suma de $($zipA.name)" }
$esperado = ($linea -split '\s+')[0]
$real = (Get-FileHash $zip -Algorithm SHA512).Hash
if ($real -ne $esperado.ToUpper()) { throw "Suma SHA-512 de $($zipA.name) no coincide" }
$tmp = Join-Path $env:TEMP 'caddy-x'
if (Test-Path $tmp) { Remove-Item -Recurse -Force $tmp }
Expand-Archive $zip -DestinationPath $tmp -Force
Copy-Item (Join-Path $tmp 'caddy.exe') $Dir -Force
Remove-Item -Recurse -Force $tmp, $zip
Write-Output "Caddy $($rel.tag_name) instalado (SHA-512 verificado)"

# 2. Configuración, página y script de actualización
Copy-Item "$PSScriptRoot\Caddyfile", "$PSScriptRoot\plantilla.html", "$PSScriptRoot\actualizar-descarga.ps1" $Dir -Force
$ErrorActionPreference = 'Continue'   # Caddy escribe sus mensajes informativos en stderr
$salida = & "$Dir\caddy.exe" validate --config "$Dir\Caddyfile" --adapter caddyfile 2>&1
$ErrorActionPreference = 'Stop'
if ($LASTEXITCODE -ne 0) { $salida | ForEach-Object { "$_" }; throw 'Caddyfile inválido' }
Write-Output 'Caddyfile válido'
& "$Dir\actualizar-descarga.ps1"

# 3. Tarea programada: arranca con Windows, como SYSTEM, se reinicia si cae
$action    = New-ScheduledTaskAction -Execute "$Dir\caddy.exe" -Argument "run --config `"$Dir\Caddyfile`" --adapter caddyfile" -WorkingDirectory $Dir
$trigger   = New-ScheduledTaskTrigger -AtStartup
$settings  = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
               -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1)
$principal = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest
Register-ScheduledTask -TaskName 'RustDesk-Web' -Action $action -Trigger $trigger -Settings $settings -Principal $principal -Force | Out-Null

# 4. Firewall de Windows
Get-NetFirewallRule -DisplayName 'RustDesk Web*' -ErrorAction SilentlyContinue | Remove-NetFirewallRule
New-NetFirewallRule -DisplayName 'RustDesk Web (HTTP/HTTPS)' -Direction Inbound -Protocol TCP -LocalPort 80,443 -Action Allow | Out-Null

Start-ScheduledTask -TaskName 'RustDesk-Web'
Start-Sleep -Seconds 8
Get-NetTCPConnection -State Listen -LocalPort 80,443 -ErrorAction SilentlyContinue |
    Select-Object LocalAddress, LocalPort, OwningProcess | Format-Table -AutoSize
