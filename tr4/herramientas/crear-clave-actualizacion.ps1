# Crea la clave que firma las actualizaciones automáticas de TR4 (una sola vez).
#
# - La parte privada (semilla) queda en Documentos\TR4-clave-actualizacion y en el portapapeles,
#   para pegarla en el secreto TR4_UPDATE_ED25519_SEED de GitHub. NO va al repositorio.
# - La parte pública se escribe en tr4\actualizacion\clave-publica.txt (sí va al repositorio:
#   se integra en el cliente al compilar).
#
# Guarda la carpeta en un lugar seguro. Si se pierde la clave, los equipos instalados ya no
# aceptan actualizaciones y hay que reinstalarlos a mano con una compilación que traiga la nueva.
#
# Uso (PowerShell normal, desde la carpeta del fork):
#   powershell -ExecutionPolicy Bypass -File tr4\herramientas\crear-clave-actualizacion.ps1
param(
    [string]$Carpeta = (Join-Path $env:USERPROFILE 'Documents\TR4-clave-actualizacion')
)
$ErrorActionPreference = 'Stop'

$publica = Join-Path (Split-Path $PSScriptRoot -Parent) 'actualizacion\clave-publica.txt'
$semilla = Join-Path $Carpeta 'tr4-actualizacion-semilla.txt'
if (Test-Path $semilla) { throw "Ya existe $semilla. No la sobrescribo: la clave debe ser siempre la misma." }
if (Test-Path $publica) { throw "Ya existe $publica. Si de verdad quieres cambiar la clave, bórralo primero." }

$python = Get-Command python -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source
if (-not $python) { throw 'No se encontró python: instala Python 3 y vuelve a ejecutar.' }
# En Windows PowerShell 5.1, con 'Stop' cualquier texto que python escriba en stderr (un aviso de pip
# o el error esperado de "import") detiene el script; para los comandos externos se mira $LASTEXITCODE.
$ErrorActionPreference = 'Continue'
& $python -c 'import cryptography' 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host 'Instalando el paquete cryptography de Python...'
    & $python -m pip install --user --quiet cryptography 2>&1 | ForEach-Object { "$_" }
    & $python -c 'import cryptography' 2>$null
    if ($LASTEXITCODE -ne 0) { throw 'No se pudo instalar cryptography (pip install --user cryptography)' }
}
$ErrorActionPreference = 'Stop'

New-Item -ItemType Directory -Force $Carpeta | Out-Null
$codigo = @'
import base64, pathlib, sys
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519
privada = ed25519.Ed25519PrivateKey.generate()
semilla = privada.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw, serialization.NoEncryption())
publica = privada.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
pathlib.Path(sys.argv[1]).write_text(base64.b64encode(semilla).decode("ascii"), encoding="ascii")
pathlib.Path(sys.argv[2]).write_text(base64.b64encode(publica).decode("ascii") + "\n", encoding="ascii")
'@
$script = Join-Path $Carpeta 'crear-clave.py'
Set-Content -Encoding ascii $script $codigo
try {
    $ErrorActionPreference = 'Continue'
    & $python $script $semilla $publica 2>&1 | ForEach-Object { "$_" }
    if ($LASTEXITCODE -ne 0) { throw 'Falló la creación de la clave' }
} finally {
    $ErrorActionPreference = 'Stop'
    Remove-Item $script -ErrorAction SilentlyContinue
}

Get-Content -Raw $semilla | Set-Clipboard

Write-Host ''
Write-Host "Clave creada. Parte privada: $semilla" -ForegroundColor Green
Write-Host "Parte pública: $publica"
Write-Host 'La parte privada ya está copiada en el portapapeles.'
Write-Host ''
Write-Host 'En GitHub: tr4-repo/rustdesk > Settings > Secrets and variables > Actions > New repository secret'
Write-Host '  Name:   TR4_UPDATE_ED25519_SEED'
Write-Host '  Secret: pega el portapapeles'
Write-Host ''
Write-Host "Después guarda la carpeta $Carpeta en un lugar seguro (gestor de contraseñas, USB)" -ForegroundColor Yellow
Write-Host 'y vacía el portapapeles copiando cualquier otro texto.' -ForegroundColor Yellow
