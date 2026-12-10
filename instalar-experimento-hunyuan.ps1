$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (!(Test-Path '.venv/Scripts/python.exe')) { throw 'Execute instalar.ps1 primeiro.' }
if (!(Test-Path 'vendor/Hunyuan3D-2/hy3dgen')) {
    git clone https://github.com/Tencent-Hunyuan/Hunyuan3D-2.git vendor/Hunyuan3D-2
    if ($LASTEXITCODE -ne 0) { throw 'Falha ao obter Hunyuan3D-2.' }
    git -C vendor/Hunyuan3D-2 checkout f8db63096c8282cb27354314d896feba5ba6ff8a
    if ($LASTEXITCODE -ne 0) { throw 'Falha ao selecionar a versão do experimento.' }
}
& ./.venv/Scripts/python.exe -m pip install torchvision==0.23.0 --index-url https://download.pytorch.org/whl/cu126
if ($LASTEXITCODE -ne 0) { throw 'Falha ao instalar torchvision CUDA.' }
& ./.venv/Scripts/python.exe -m pip install -r requirements-hunyuan.txt
if ($LASTEXITCODE -ne 0) { throw 'Falha ao instalar dependências do experimento.' }
Write-Output 'Experimento preparado. Consulte docs/EXPERIMENTOS-GEOMETRIA.md para executar e interpretar os resultados.'
