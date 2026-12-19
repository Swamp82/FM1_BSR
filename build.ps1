# Builds dist\FM1-Unbrick-Setup.exe. Needs: Python 3.10+, `pip install pyserial pyinstaller`,
# and Inno Setup 6 (winget install JRSoftware.InnoSetup).
param([string]$Version = "1.0.0")
$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
$tool = Join-Path $root "vendor\MvaveFM1Unbricker"
$work = Join-Path $env:TEMP "fm1-unbrick-build"

python -m PyInstaller --noconfirm --clean --windowed --onedir --name "FM-1 Unbrick" `
  --distpath "$root\dist" --workpath $work --specpath $work --paths $tool `
  --hidden-import fm1_transporter_recover --hidden-import fm1_unbrick `
  --hidden-import serial.tools.list_ports `
  --add-data "$tool\transporter\fm1_transporter-a632d92-fm1bsr2-placeholder.uf2;transporter" `
  --add-data "$tool\transporter\placeholder_loader.pattern;transporter" `
  "$root\app\fm1_unbrick_app.pyw"
if ($LASTEXITCODE) { throw "PyInstaller failed" }

$iscc = @("$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
          "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe") | Where-Object { Test-Path $_ } |
        Select-Object -First 1
if (-not $iscc) { throw "Inno Setup 6 not found" }
& $iscc "/DAppVersion=$Version" "$root\installer\fm1_unbrick.iss"
if ($LASTEXITCODE) { throw "Inno Setup failed" }
Get-FileHash "$root\dist\FM1-Unbrick-Setup.exe" -Algorithm SHA256
