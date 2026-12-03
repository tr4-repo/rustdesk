# Baja de la release "tr4" del fork el último tr4-cliente-*.exe (Windows) y tr4-soporte-*.apk (Android)
# y regenera la página. Ejecútalo en el servidor después de cada compilación nueva:
#   powershell -ExecutionPolicy Bypass -File C:\RustDesk-Webctualizar-descarga.ps1
$ErrorActionPreference = 'Stop'
$ProgressPreference    = 'SilentlyContinue'
$Dir   = 'C:\RustDesk-Web'
$Sitio = Join-Path $Dir 'sitio'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$rel = Invoke-RestMethod 'https://api.github.com/repos/tr4-repo/rustdesk/releases/tags/tr4' -Headers @{ 'User-Agent' = 'tr4-web' }

# Descarga el archivo de la release que cumple $Patron y borra las versiones anteriores del sitio
function Publicar-Archivo([string]$Patron) {
    $a = $rel.assets | Where-Object { $_.name -like $Patron } | Select-Object -First 1
    if (-not $a) { throw "No hay ningún $Patron en la release tr4" }
    $tmp = Join-Path $Dir 'descarga.tmp'
    Invoke-WebRequest $a.browser_download_url -OutFile $tmp -UseBasicParsing
    if ((Get-Item $tmp).Length -ne $a.size) { Remove-Item $tmp; throw "La descarga de $($a.name) quedó incompleta" }
    Get-ChildItem $Sitio -Filter $Patron | Remove-Item -Force
    Move-Item $tmp (Join-Path $Sitio $a.name)
    Write-Host "Publicado: $($a.name) ($([math]::Round($a.size / 1MB)) MB, subido a GitHub el $($a.updated_at))"
    return $a
}

$exe = Publicar-Archivo 'tr4-cliente-*.exe'
$apk = Publicar-Archivo 'tr4-soporte-*.apk'

$html = [IO.File]::ReadAllText((Join-Path $Dir 'plantilla.html'), [Text.Encoding]::UTF8)
$html = $html.Replace('{{ARCHIVO}}', $exe.name).
    Replace('{{VERSION}}', ($exe.name -replace '^tr4-cliente-', '' -replace '-x86_64\.exe$', '')).
    Replace('{{TAMANO}}', [string][math]::Round($exe.size / 1MB)).
    Replace('{{APK}}', $apk.name).
    Replace('{{VERSION_APK}}', ($apk.name -replace '^tr4-soporte-', '' -replace '-aarch64\.apk$', '')).
    Replace('{{TAMANO_APK}}', [string][math]::Round($apk.size / 1MB))
[IO.File]::WriteAllText((Join-Path $Sitio 'index.html'), $html, (New-Object Text.UTF8Encoding $false))
