# Crea RadioChat portable para Windows de 64 bits. En PowerShell, con Python 3.13 instalado:
#   powershell -ExecutionPolicy Bypass -File empaqueta\windows.ps1
$ErrorActionPreference = "Stop"
$raiz = Split-Path -Parent $PSScriptRoot
Set-Location $raiz
function Ejecuta { $orden, $resto = $args; & $orden @resto; if ($LASTEXITCODE) { throw "Fallo: $args" } }
$version = [regex]::Match((Get-Content nucleo\comun.py -Raw), 'VERSION = "(.*)"').Groups[1].Value
$python = if ($env:PYTHON) { $env:PYTHON } else { "python" }
Ejecuta $python -m venv construye\entorno-windows
$py = "$raiz\construye\entorno-windows\Scripts\python.exe"
Ejecuta $py -m pip install --quiet --disable-pip-version-check --upgrade -r requirements.txt "pyinstaller>=6.22"
Ejecuta $py -m PyInstaller --noconfirm --distpath construye\windows --workpath construye\trabajo empaqueta\radiochat.spec
Copy-Item empaqueta\windows-LEEME.txt construye\windows\RadioChat\LEEME-README.txt
New-Item -ItemType Directory -Force salida | Out-Null
$zip = "salida\RadioChat-$version-windows-x64-portable.zip"
Compress-Archive -Path construye\windows\RadioChat -DestinationPath $zip -Force
Write-Host "Listo: $zip"
