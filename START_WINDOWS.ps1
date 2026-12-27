$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (-not (Test-Path '.venv\Scripts\python.exe')) { py -3.12 -m venv .venv }
$python = '.\.venv\Scripts\python.exe'
& $python -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'Backend dependencies failed' }
& $python -m pip install -r requirements-ml.txt
if ($LASTEXITCODE -ne 0) { throw 'PyTorch installation failed' }
Write-Host 'Open http://127.0.0.1:8000 in Chrome or Edge. Synthetic research data only.'
& $python run.py
