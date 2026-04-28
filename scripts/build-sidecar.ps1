$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$target = 'x86_64-pc-windows-msvc'
$sidecarName = "novel-backend-$target.exe"
$outputDir = Join-Path $root 'backend\dist-bin'
$workDir = Join-Path $root 'backend\build-pyinstaller'
$specDir = Join-Path $root 'backend'
$tauriBinDir = Join-Path $root 'src-tauri\binaries'

python -m pip install --upgrade pip
python -m pip install -r backend/requirements.txt pyinstaller

python -m PyInstaller `
  --noconfirm `
  --onefile `
  --name novel-backend `
  --distpath $outputDir `
  --workpath $workDir `
  --specpath $specDir `
  backend/launcher.py

New-Item -ItemType Directory -Force $tauriBinDir | Out-Null
Copy-Item (Join-Path $outputDir 'novel-backend.exe') (Join-Path $tauriBinDir $sidecarName) -Force

Write-Host "Sidecar ready: src-tauri/binaries/$sidecarName"
