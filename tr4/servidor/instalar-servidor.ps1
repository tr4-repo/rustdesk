# Instala RustDesk Server (hbbs + hbbr) en Windows Server como tareas de inicio (SYSTEM)
$ErrorActionPreference = 'Stop'
$Version = '1.1.16'
$Dir     = 'C:\RustDesk-Server'
$Url     = "https://github.com/rustdesk/rustdesk-server/releases/download/$Version/rustdesk-server-windows-x86_64-unsigned.zip"

New-Item -ItemType Directory -Force $Dir | Out-Null
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$zip = Join-Path $env:TEMP 'rustdesk-server.zip'
Invoke-WebRequest -Uri $Url -OutFile $zip -UseBasicParsing
$tmp = Join-Path $env:TEMP 'rustdesk-server-x'
if (Test-Path $tmp) { Remove-Item -Recurse -Force $tmp }
Expand-Archive $zip -DestinationPath $tmp -Force
Get-ChildItem $tmp -Recurse -Include hbbs.exe,hbbr.exe,rustdesk-utils.exe | Copy-Item -Destination $Dir -Force
Remove-Item -Recurse -Force $tmp, $zip

# Tareas programadas: arrancan con Windows, como SYSTEM, se reinician si caen
foreach ($svc in 'hbbs','hbbr') {
    $action   = New-ScheduledTaskAction -Execute (Join-Path $Dir "$svc.exe") -WorkingDirectory $Dir
    $trigger  = New-ScheduledTaskTrigger -AtStartup
    $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
                  -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1)
    $principal = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest
    Register-ScheduledTask -TaskName "RustDesk-$svc" -Action $action -Trigger $trigger -Settings $settings `
        -Principal $principal -Force | Out-Null
    Start-ScheduledTask -TaskName "RustDesk-$svc"
}

# Firewall de Windows
Get-NetFirewallRule -DisplayName 'RustDesk Server*' -ErrorAction SilentlyContinue | Remove-NetFirewallRule
New-NetFirewallRule -DisplayName 'RustDesk Server TCP' -Direction Inbound -Protocol TCP -LocalPort 21115-21119 -Action Allow | Out-Null
New-NetFirewallRule -DisplayName 'RustDesk Server UDP' -Direction Inbound -Protocol UDP -LocalPort 21116 -Action Allow | Out-Null

Start-Sleep -Seconds 5
Get-NetTCPConnection -State Listen | Where-Object { $_.LocalPort -ge 21115 -and $_.LocalPort -le 21119 } |
    Select-Object LocalAddress, LocalPort, OwningProcess | Format-Table -AutoSize
Write-Output "CLAVE_PUBLICA:"
Get-Content (Join-Path $Dir 'id_ed25519.pub')
