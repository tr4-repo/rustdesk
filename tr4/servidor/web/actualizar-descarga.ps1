# Baja el último tr4-cliente-*.exe de la release "tr4" del fork y regenera la página.
# Ejecútalo en el servidor después de cada compilación nueva:
#   powershell -ExecutionPolicy Bypass -File C:\RustDesk-Web\actualizar-descarga.ps1
$ErrorActionPreference = 'Stop'
$ProgressPreference    = 'SilentlyContinue'
$Dir   = 'C:\RustDesk-Web'
$Sitio = Join-Path $Dir 'sitio'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$rel = Invoke-RestMethod 'https://api.github.com/repos/tr4-repo/rustdesk/releases/tags/tr4' -Headers @{ 'User-Agent' = 'tr4-web' }
$a = $rel.assets | Where-Object { $_.name -like 'tr4-cliente-*.exe' } | Select-Object -First 1
if (-not $a) { throw 'No hay ningún tr4-cliente-*.exe en la release tr4' }

$tmp = Join-Path $Dir 'descarga.tmp'
Invoke-WebRequest $a.browser_download_url -OutFile $tmp -UseBasicParsing
if ((Get-Item $tmp).Length -ne $a.size) { Remove-Item $tmp; throw 'La descarga quedó incompleta' }

Get-ChildItem $Sitio -Filter 'tr4-cliente-*.exe' | Remove-Item -Force
Move-Item $tmp (Join-Path $Sitio $a.name)

$version = $a.name -replace '^tr4-cliente-', '' -replace '-x86_64\.exe$', ''
$html = [IO.File]::ReadAllText((Join-Path $Dir 'plantilla.html'), [Text.Encoding]::UTF8)
$html = $html.Replace('{{ARCHIVO}}', $a.name).Replace('{{VERSION}}', $version).Replace('{{TAMANO}}', [string][math]::Round($a.size / 1MB))
[IO.File]::WriteAllText((Join-Path $Sitio 'index.html'), $html, (New-Object Text.UTF8Encoding $false))

Write-Output "Publicado: $($a.name) ($([math]::Round($a.size / 1MB)) MB, subido a GitHub el $($a.updated_at))"
