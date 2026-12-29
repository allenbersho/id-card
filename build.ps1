# One-command build script for Alen CardStudio (PyInstaller + Inno Setup installer)
$ErrorActionPreference = "Stop"

Write-Host "[1/2] Building Alen CardStudio executable with PyInstaller..." -ForegroundColor Cyan
python -m PyInstaller --noconfirm --clean AlenCardStudio.spec

if (-not (Test-Path "dist\AlenCardStudio\AlenCardStudio.exe")) {
    Write-Error "PyInstaller build failed: dist\AlenCardStudio\AlenCardStudio.exe not found."
}
Write-Host "PyInstaller complete: dist\AlenCardStudio\AlenCardStudio.exe" -ForegroundColor Green

$iscc = @(
    "C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
    "C:\Program Files\Inno Setup 6\ISCC.exe",
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
) | Where-Object { Test-Path $_ } | Select-Object -First 1

if ($iscc) {
    Write-Host "`n[2/2] Building Windows installer with Inno Setup..." -ForegroundColor Cyan
    & $iscc "AlenCardStudio.iss"
    if ($LASTEXITCODE -ne 0) {
        Write-Error "Inno Setup failed with exit code $LASTEXITCODE."
    }
    Write-Host "`nInstaller complete: installer\" -ForegroundColor Green
} else {
    Write-Warning "Inno Setup (ISCC.exe) not found. Install it to build the setup installer."
}
