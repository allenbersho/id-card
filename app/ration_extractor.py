"""Offline Tamil Unicode extractor for Tamil Nadu TNPDS Smart Ration Card PDFs.

Uses PyMuPDF line-ordered text extraction (NOT find_tables, which scrambles Tamil
combining vowel signs) and normalizes text to Unicode NFC for clean rendering
with the Nirmala UI system font.
"""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import Callable

import fitz  # PyMuPDF

from app.models import FamilyMember, RationRecord

ProgressCallback = Callable[[int, str], None]

# Standard Tamil/English system font bundled with Windows 10/11
TAMIL_FONT_FAMILY = "Nirmala UI"
TAMIL_FONT_PATH = Path(r"C:\Windows\Fonts\Nirmala.ttc")


def _report(callback: ProgressCallback | None, percent: int, message: str) -> None:
    if callback is not None:
        callback(percent, message)


def _norm(text: str) -> str:
    """Normalize Tamil Unicode text to NFC and clean extra spaces."""
    text = unicodedata.normalize("NFC", text or "")
    text = re.sub(r"[ \t]+", " ", text).strip()
    return text


def _next_line_value(lines: list[str], label_prefixes: tuple[str, ...], start_idx: int = 0) -> str:
    """Return the line immediately following an exact/prefix label match."""
    for idx in range(start_idx, len(lines)):
        line = lines[idx]
        for prefix in label_prefixes:
            if line == prefix:
                if idx + 1 < len(lines):
                    return lines[idx + 1].strip()
            elif line.startswith(prefix + ":") or line.startswith(prefix + " :"):
                return line.split(":", 1)[1].strip()
    return ""


def _extract_head_photo(doc: fitz.Document, page: fitz.Page) -> bytes:
    """Extract the family head portrait image positioned in the upper-right section."""
    best_bytes = b""
    best_area = 0.0
    for img in page.get_images(full=True):
        xref = img[0]
        rects = page.get_image_rects(xref)
        if not rects:
            continue
        r = rects[0]
        # Ignore tiny icons and the top-center government emblem
        if r.width < 30 or r.height < 30:
            continue
        if r.y0 < 110:
            continue
        area = r.width * r.height
        if area > best_area:
            try:
                extracted = doc.extract_image(xref)
                best_bytes = extracted.get("image", b"")
                best_area = area
            except Exception:
                continue
    return best_bytes


def _parse_members_section(lines: list[str]) -> list[FamilyMember]:
    """Parse sequential member rows between குடும்ப உறுப்பினர் விபரங்கள் and முகவரி விவரங்கள்."""
    start = None
    end = len(lines)
    for idx, line in enumerate(lines):
        if "குடும்ப உறுப்பினர் விப" in line or "குடும்ப உறுப்பினர்கள் வி" in line:
            start = idx + 1
        elif start is not None and "முகவரி விவரங்கள்" in line:
            end = idx
            break

    if start is None:
        return []

    section = lines[start:end]
    members: list[FamilyMember] = []
    i = 0
    while i < len(section):
        if re.fullmatch(r"\d+", section[i]):
            # Expect: index, name, gender, dob, relationship
            if i + 4 < len(section):
                member = FamilyMember(
                    name=section[i + 1],
                    gender=section[i + 2],
                    dob=section[i + 3],
                    relationship=section[i + 4],
                )
                if not member.is_empty():
                    members.append(member)
                i += 5
                continue
        i += 1
    return members


def _parse_ration_lines(lines: list[str], record: RationRecord) -> None:
    """Populate RationRecord fields from NFC-normalized PDF text lines."""
    # Card details
    record.card_number = _next_line_value(lines, ("குடும்ப அட்டை எண்",))
    record.shop_code = _next_line_value(lines, ("கடை குறியீடு",))
    record.ufc_number = _next_line_value(lines, ("மின்னணு அட்டை எண் (UFC)", "மின்னணு அட்டை எண்"))
    record.total_members = _next_line_value(lines, ("குடும்ப உறுப்பினர்கள்",))
    record.nfsa_type = _next_line_value(lines, ("NFSA அட்டை வகை",))
    record.cylinder_count = _next_line_value(lines, ("சிலிண்டர் எண்ணிக்கை",))

    # Locate Family Head section so "பெயர்", "பாலினம்", "பிறந்த தேதி" match the head (not members table)
    head_start = 0
    for idx, line in enumerate(lines):
        if "குடும்ப தலைவர் விவரங்கள்" in line:
            head_start = idx + 1
            break

    record.head_name = _next_line_value(lines, ("பெயர்",), start_idx=head_start)
    record.father_or_husband = _next_line_value(lines, ("தந்தை / கணவர் பெயர்",), start_idx=head_start)
    record.dob = _next_line_value(lines, ("பிறந்த தேதி",), start_idx=head_start)
    record.gender = _next_line_value(lines, ("பாலினம்",), start_idx=head_start)

    # Family members table
    record.members = _parse_members_section(lines)

    # Address details section
    addr_start = 0
    for idx, line in enumerate(lines):
        if "முகவரி விவரங்கள்" in line:
            addr_start = idx + 1
            break

    record.address_line1 = _next_line_value(lines, ("முகவரி வரி 1",), start_idx=addr_start)
    record.address_line2 = _next_line_value(lines, ("முகவரி வரி 2",), start_idx=addr_start)
    record.address_line3 = _next_line_value(lines, ("முகவரி வரி 3",), start_idx=addr_start)
    record.village = _next_line_value(lines, ("கிராமம்",), start_idx=addr_start)
    record.taluk = _next_line_value(lines, ("தாலுகா",), start_idx=addr_start)
    record.district = _next_line_value(lines, ("மாவட்டம்",), start_idx=addr_start)
    record.pincode = _next_line_value(lines, ("அஞ்சல் குறியீடு",), start_idx=addr_start)

    # Extract Year from header timestamp (e.g., "29 December 2026 | 12:12:28 PM")
    for line in lines[:8]:
        yr_match = re.search(r"\b(20\d{2})\b", line)
        if yr_match:
            record.year = yr_match.group(1)
            break

    # Default QRData payload summarizing the card
    qr_parts = [p for p in (record.ufc_number or record.card_number, record.head_name, record.nfsa_type, record.shop_code) if p]
    if qr_parts:
        record.qr_data = "\n".join(qr_parts)


def validate_ration_record(record: RationRecord) -> list[str]:
    """Return gentle Tamil/English validation warnings for missing key fields."""
    warnings: list[str] = []
    if not record.card_number.strip():
        warnings.append("குடும்ப அட்டை எண் (Card Number) is missing.")
    if not record.head_name.strip():
        warnings.append("குடும்ப தலைவர் பெயர் (Head Name) is missing.")
    if not record.dob.strip():
        warnings.append("பிறந்த தேதி (DOB) is missing.")
    if not record.address_line1.strip():
        warnings.append("முகவரி வரி 1 (Address Line 1) is missing.")
    if record.pincode.strip() and not re.fullmatch(r"\d{6}", record.pincode.strip()):
        warnings.append("அஞ்சல் குறியீடு (Pincode) should be 6 digits.")
    return warnings


def extract_ration_record(
    pdf_path: Path | str,
    progress_callback: ProgressCallback | None = None,
) -> RationRecord:
    """Extract all Tamil content and head photo from a TNPDS Ration Card PDF."""
    path = Path(pdf_path)
    record = RationRecord(source_pdf=str(path), extracted=True)

    _report(progress_callback, 15, "Opening Ration Card PDF...")
    if not path.exists():
        record.extraction_method = "none"
        record.warnings = [f"File not found: {path}"]
        return record

    try:
        with fitz.open(path) as doc:
            _report(progress_callback, 35, "Extracting Tamil Unicode text...")
            raw_chunks: list[str] = []
            for page in doc:
                txt = page.get_text("text") or ""
                if txt.strip():
                    raw_chunks.append(unicodedata.normalize("NFC", txt))

            _report(progress_callback, 60, "Extracting family head photograph...")
            if len(doc) > 0:
                record.photo_bytes = _extract_head_photo(doc, doc[0])
    except Exception as exc:
        record.extraction_method = "none"
        record.warnings = [f"Could not read PDF: {exc}"]
        return record

    full_text = "\n".join(raw_chunks).strip()
    record.raw_text = full_text

    if len(full_text) < 20:
        record.extraction_method = "none"
        record.warnings.append(
            "No embedded Tamil text found in this PDF. Please upload a digital TNPDS PDF or enter details manually."
        )
        return record

    record.extraction_method = "text"
    lines = [_norm(line) for line in full_text.splitlines() if _norm(line)]

    _report(progress_callback, 82, "Parsing card details, family members & address...")
    _parse_ration_lines(lines, record)

    _report(progress_callback, 94, "Validating extracted Tamil fields...")
    record.warnings.extend(validate_ration_record(record))
    _report(progress_callback, 100, "Extraction complete!")
    return record
