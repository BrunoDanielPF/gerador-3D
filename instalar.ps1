$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (!(Test-Path '.venv/Scripts/python.exe')) {
    python -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Falha ao criar ambiente Python.' }
}
& ./.venv/Scripts/python.exe -m pip install torch==2.8.0 --index-url https://download.pytorch.org/whl/cu126
if ($LASTEXITCODE -ne 0) { throw 'Falha ao instalar PyTorch CUDA.' }
& ./.venv/Scripts/python.exe -m pip install -r requirements-lock.txt
if ($LASTEXITCODE -ne 0) { throw 'Falha ao instalar dependências.' }
if (!(Test-Path 'vendor/TripoSR/tsr/system.py')) {
    git clone https://github.com/VAST-AI-Research/TripoSR.git vendor/TripoSR
    if ($LASTEXITCODE -ne 0) { throw 'Falha ao obter TripoSR.' }
    git -C vendor/TripoSR checkout 107cefdc244c39106fa830359024f6a2f1c78871
    if ($LASTEXITCODE -ne 0) { throw 'Falha ao selecionar a versão verificada do TripoSR.' }
}
& ./.venv/Scripts/python.exe -c "import torch; print('CUDA:', torch.cuda.is_available()); print(torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'GPU indisponível')"
