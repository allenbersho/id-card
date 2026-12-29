# One-command build script for Alen CardStudio Windows executable
$ErrorActionPreference = "Stop"

Write-Host "Building Alen CardStudio with PyInstaller..." -ForegroundColor Cyan
python -m PyInstaller --noconfirm --clean AlenCardStudio.spec

if (Test-Path "dist\AlenCardStudio\AlenCardStudio.exe") {
    Write-Host "`nBuild complete: dist\AlenCardStudio\AlenCardStudio.exe" -ForegroundColor Green
} else {
    Write-Error "Build failed: executable not found."
}
