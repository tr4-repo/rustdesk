# Crea la clave de firma del APK de Android (una sola vez) y prepara el texto para los secretos de GitHub.
#
# La clave NO va al repositorio (es público). Guárdala junto con su contraseña en un lugar seguro:
# si se pierde, los teléfonos no aceptan las actualizaciones y hay que desinstalar e instalar de nuevo.
#
# Uso (PowerShell normal, no hace falta administrador):
#   powershell -ExecutionPolicy Bypass -File tr4\herramientas\crear-clave-android.ps1
param(
    [string]$Carpeta = (Join-Path $env:USERPROFILE 'Documents\TR4-clave-android'),
    [string]$Alias = 'tr4'
)
$ErrorActionPreference = 'Stop'

$keytool = Get-Command keytool -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source
if (-not $keytool) {
    $keytool = Get-ChildItem 'C:\Program Files\Java', 'C:\Program Files\Eclipse Adoptium', 'C:\Program Files\Microsoft', 'C:\Program Files\Android' `
        -Recurse -Filter keytool.exe -Depth 4 -ErrorAction SilentlyContinue |
        Sort-Object FullName -Descending | Select-Object -First 1 -ExpandProperty FullName
}
if (-not $keytool) { throw 'No se encontró keytool.exe: instala Java (JDK) y vuelve a ejecutar.' }

$jks = Join-Path $Carpeta 'tr4-android.jks'
if (Test-Path $jks) { throw "Ya existe $jks. No la sobrescribo: la clave debe ser siempre la misma." }
New-Item -ItemType Directory -Force $Carpeta | Out-Null

do {
    $p1 = Read-Host 'Contraseña para la clave (mínimo 8 caracteres)' -AsSecureString
    $p2 = Read-Host 'Repite la contraseña' -AsSecureString
    $t1 = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($p1))
    $t2 = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($p2))
    if ($t1 -ne $t2) { Write-Host 'No coinciden, otra vez.' -ForegroundColor Yellow }
    elseif ($t1.Length -lt 8) { Write-Host 'Muy corta, otra vez.' -ForegroundColor Yellow }
} until ($t1 -eq $t2 -and $t1.Length -ge 8)

$env:TR4_CLAVE_ANDROID = $t1
try {
    & $keytool -genkeypair -keystore $jks -storetype PKCS12 -alias $Alias -keyalg RSA -keysize 4096 `
        -validity 36500 -dname 'CN=TR4 Soporte, O=TR4' -storepass:env TR4_CLAVE_ANDROID -keypass:env TR4_CLAVE_ANDROID
    if ($LASTEXITCODE -ne 0) { throw 'keytool falló' }
} finally {
    Remove-Item Env:\TR4_CLAVE_ANDROID -ErrorAction SilentlyContinue
    $t1 = $t2 = $null
}

$b64 = [Convert]::ToBase64String([IO.File]::ReadAllBytes($jks))
$b64 | Set-Content -Encoding ascii (Join-Path $Carpeta 'tr4-android.jks.base64.txt')
$b64 | Set-Clipboard

Write-Host ''
Write-Host "Clave creada: $jks" -ForegroundColor Green
Write-Host 'El texto para ANDROID_SIGNING_KEY ya está copiado en el portapapeles'
Write-Host "(también en $(Join-Path $Carpeta 'tr4-android.jks.base64.txt'))."
Write-Host ''
Write-Host 'En GitHub: tr4-repo/rustdesk > Settings > Secrets and variables > Actions > New repository secret'
Write-Host '  ANDROID_SIGNING_KEY          pega el portapapeles'
Write-Host "  ANDROID_ALIAS                $Alias"
Write-Host '  ANDROID_KEY_STORE_PASSWORD   la contraseña que escribiste'
Write-Host '  ANDROID_KEY_PASSWORD         la misma contraseña'
Write-Host ''
Write-Host 'Después guarda tr4-android.jks y la contraseña en un lugar seguro (gestor de contraseñas, USB)' -ForegroundColor Yellow
Write-Host 'y borra tr4-android.jks.base64.txt.' -ForegroundColor Yellow
