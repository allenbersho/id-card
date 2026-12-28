# Farmer ID Card Generation Software

An offline **Python desktop application** built with **PySide6** that extracts farmer details from uploaded Farmer Registration PDF documents and generates personalized Farmer ID cards using a predefined template (`template/front.jpeg` and `template/back.jpeg`).

## Current Status (v0.1 — Initial UI)
- Clean PySide6 desktop interface themed after the AgriRecord Farmer ID template.
- Supports uploading one or more Farmer Registration PDFs via file dialog or drag-and-drop.
- Displays uploaded PDF queue with file size and status.
- Placeholder form for reviewing/editing farmer details and template preview tabs (Front / Back).

## Planned Features
- Offline OCR & rule-based extraction (PyMuPDF + OpenCV + Tesseract OCR).
- Automatic validation & manual editing of extracted fields (Name, Gender, DOB, Mobile, Aadhaar, Farmer ID, Address, Land Details).
- QR code generation and high-resolution ID card rendering with Pillow.
- Bulk PDF processing and PNG / print-ready PDF export.
- Local storage of farmer records.

## Setup & Run

```powershell
pip install -r requirements.txt
python main.py
```
