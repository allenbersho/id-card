# Alen CardStudio

An offline **Python desktop application** built with **PySide6** that extracts details from uploaded registration PDF documents and generates personalized, print-ready ID cards using predefined templates (`template/agricuture/` and `template/ration/`).

## Download (Windows Installer)

Download the latest **Windows 10/11 (64-bit)** setup installer from the **[Releases page](https://github.com/allenbersho/id-card/releases)**:

- **Direct link (v1.2.0):** [`AlenCardStudio-Setup-1.2.0.exe`](https://github.com/allenbersho/id-card/releases/latest/download/AlenCardStudio-Setup-1.2.0.exe)

> **Note:** Since the installer is unsigned, Windows SmartScreen may display *"Windows protected your PC"* on first launch. Click **More info → Run anyway** to install.

## Features (v1.0.0)
- Clean **Home selection screen** with royal-blue/teal-wave theme, **Agri Card** module (ready), and **Ration Card** module (coming soon).
- **Completely offline** operation — no cloud services or API keys required.
- **Automatic PDF extraction**: direct text extraction via PyMuPDF + built-in offline OCR via `rapidocr-onnxruntime` and OpenCV table grid detection for scanned documents (with live extraction animation).
- **Live editable form & preview**: review or type details manually (even without uploading a PDF) and see updates live on both Front and Back cards.
- **Fresh QR code generation** embedded automatically on the Farmer ID card.
- **Custom card dimensions & print quality**: presets (CR80, Large Pocket, Inches, Template Native, 600 DPI), custom width/height/units (`mm`, `cm`, `in`, `px`), DPI (`72–600`), corner radius, print bleed, aspect-ratio lock, and lossless **PNG / print-ready PDF** export.

## Run from Source

```powershell
python -m pip install -r requirements.txt
python main.py
```

## Build Windows Executable & Installer

Runs both **PyInstaller** (`dist\AlenCardStudio\`) and **Inno Setup** (`installer\AlenCardStudio-Setup-1.0.0.exe`):

```powershell
.\build.ps1
```
