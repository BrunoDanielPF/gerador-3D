param(
    [switch]$Instalar,
    [switch]$Diagnostico,
    [string]$CriarConta
)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if ($Instalar) {
    & "$PSScriptRoot/instalar.ps1"
    & "$PSScriptRoot/instalar-experimento-hunyuan.ps1"
}
$python = Join-Path $PSScriptRoot '.venv/Scripts/python.exe'
if (!(Test-Path $python)) { throw 'Execute .\estudio-privado.ps1 -Instalar primeiro.' }
if ($Diagnostico -or $Instalar) {
    & $python -m private_studio.diagnose
    if ($LASTEXITCODE) { throw 'Há requisitos pendentes.' }
    if (!$CriarConta) { return }
}
if ($CriarConta) {
    & $python -m private_studio.store $CriarConta
    if ($LASTEXITCODE) { throw 'Não foi possível criar a conta.' }
    return
}
& $python -m uvicorn private_studio.server:build --factory --host 127.0.0.1 --port 8766 --no-access-log --no-proxy-headers
