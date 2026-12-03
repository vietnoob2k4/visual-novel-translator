$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
py -3 -m venv .venv
if ($LASTEXITCODE -ne 0) { throw 'Cannot create virtual environment' }
& .\.venv\Scripts\python.exe -m pip install 'pyinstaller>=6,<7'
if ($LASTEXITCODE -ne 0) { throw 'Cannot install PyInstaller' }
& .\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --onefile --windowed --name VNTranslator main.py
if ($LASTEXITCODE -ne 0) { throw 'Build failed' }
Write-Host 'Created dist\VNTranslator.exe. Textractor and translation models are installed separately.'
