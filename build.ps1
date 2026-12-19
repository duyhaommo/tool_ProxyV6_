# Build V6Gate thanh ban .exe dang thu muc (Nuitka --standalone).
#
# Can: Python 3.11-3.12 x64, Visual Studio Build Tools (C++) hoac de Nuitka tu tai MinGW.
#   python -m pip install -r requirements.txt nuitka
#   .\build.ps1 -Version 3.0.0
# Ket qua: dist\V6Gate\V6Gate.exe  va  dist\V6Gate_<ver>_win64.zip
param([string]$Version = "0.0.0")
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

# "v3.0.0" -> "3.0.0" (ten file) va "3.0.0.0" (so phien ban ghi vao .exe, bat buoc dang so)
$ver = $Version -replace '^v', ''
$num = [regex]::Match($ver, '^\d+(\.\d+){0,3}').Value
if (-not $num) { $num = "0.0.0" }
$parts = @($num.Split('.'))
while ($parts.Count -lt 4) { $parts += "0" }
$fileVer = $parts -join '.'

Remove-Item build, dist -Recurse -Force -ErrorAction SilentlyContinue

python -m nuitka app.py `
  --standalone `
  --enable-plugin=pyside6 `
  --windows-console-mode=disable `
  --windows-uac-admin `
  --windows-icon-from-ico=assets/icon.ico `
  --include-data-dir=v6gate/icons=v6gate/icons `
  --include-data-files=README.md=README.md `
  --include-data-files=bin/README.txt=bin/README.txt `
  --company-name="Claude - Duyhaommo" `
  --product-name="V6Gate" `
  --file-description="V6Gate - IPv6 proxy manager" `
  --copyright="Claude - Duyhaommo" `
  --file-version=$fileVer `
  --product-version=$fileVer `
  --output-filename=V6Gate.exe `
  --output-dir=build `
  --assume-yes-for-downloads
if ($LASTEXITCODE -ne 0) { throw "Nuitka build that bai ($LASTEXITCODE)" }

New-Item dist -ItemType Directory | Out-Null
Copy-Item build\app.dist dist\V6Gate -Recurse
$zip = "dist\V6Gate_${ver}_win64.zip"
Compress-Archive -Path dist\V6Gate -DestinationPath $zip
Write-Host "Xong: dist\V6Gate\V6Gate.exe"
Write-Host "Ban nen: $zip"
