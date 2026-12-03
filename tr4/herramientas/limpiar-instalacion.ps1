# Elimina una instalación de TR4-Soporte / TR4-Asistencia que quedó a medias o que no se puede
# desinstalar desde Configuración → Aplicaciones. No toca la configuración del usuario
# (%AppData%\<nombre>): el ID se conserva si se vuelve a instalar.
#
# Uso (PowerShell como administrador):
#   powershell -ExecutionPolicy Bypass -File limpiar-instalacion.ps1                 # ambas
#   powershell -ExecutionPolicy Bypass -File limpiar-instalacion.ps1 -Nombres TR4-Soporte
param([string[]]$Nombres = @('TR4-Soporte', 'TR4-Asistencia'))

$admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $admin) { Write-Host 'Ejecútalo en PowerShell como administrador.' -ForegroundColor Red; exit 1 }

foreach ($n in $Nombres) {
    Write-Host "== $n" -ForegroundColor Cyan
    $dir = Join-Path $env:ProgramFiles $n
    $ext = $n.ToLower()

    if (Get-Service -Name $n -ErrorAction SilentlyContinue) {
        sc.exe stop $n | Out-Null
        Start-Sleep -Seconds 2
        sc.exe delete $n | Out-Null
        Write-Host "  servicio eliminado"
    }
    Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.Path -and $_.Path -like "$dir\*" } | ForEach-Object {
        Stop-Process -Id $_.Id -Force -ErrorAction SilentlyContinue
        Write-Host "  proceso cerrado: $($_.Name)"
    }

    $claves = @(
        "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\$n",
        "Registry::HKEY_CLASSES_ROOT\.$ext",
        "Registry::HKEY_CLASSES_ROOT\$ext"
    )
    foreach ($k in $claves) {
        if (Test-Path $k) { Remove-Item $k -Recurse -Force; Write-Host "  registro eliminado: $k" }
    }

    netsh advfirewall firewall delete rule name="$n Service" | Out-Null

    $accesos = @(
        "$env:PUBLIC\Desktop\$n.lnk",
        "$env:ProgramData\Microsoft\Windows\Start Menu\Programs\$n",
        "$env:ProgramData\Microsoft\Windows\Start Menu\Programs\Startup\$n Tray.lnk"
    )
    if ($n -eq 'TR4-Asistencia') { $accesos += "$env:PUBLIC\Desktop\TR4-Asistencia remota.lnk" }
    foreach ($a in $accesos) {
        if (Test-Path $a) { Remove-Item $a -Recurse -Force; Write-Host "  acceso directo eliminado: $a" }
    }

    if (Test-Path $dir) {
        Remove-Item $dir -Recurse -Force -ErrorAction SilentlyContinue
        if (Test-Path $dir) { Write-Host "  no se pudo borrar $dir (¿algún archivo en uso? reinicia y repite)" -ForegroundColor Yellow }
        else { Write-Host "  carpeta eliminada: $dir" }
    }
}
Write-Host 'Listo. Ya puedes instalar de nuevo (.exe o .msi).' -ForegroundColor Green
