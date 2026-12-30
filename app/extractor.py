"""Offline PDF text/OCR extraction and rule-based parsing for Farmer Registration PDFs.

Supports both standard labeled PDFs and official AgriStack / Tamil Nadu Farmer
Registration Forms (digital or scanned image-based).
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Callable

import fitz  # PyMuPDF

from app.models import FarmerRecord, LandDetail

ProgressCallback = Callable[[int, str], None]

_TESSERACT_CANDIDATES = [
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
]

_RAPID_OCR_ENGINE = None


def _report(callback: ProgressCallback | None, percent: int, message: str) -> None:
    if callback is not None:
        callback(percent, message)


def _clean_value(value: str) -> str:
    """Normalize whitespace and strip stray leading/trailing punctuation."""
    value = value.replace("，", ",").replace("：", ":")
    value = re.sub(r"[ \t]+", " ", value).strip()
    value = value.strip(":-–—|,; ")
    return value


def _split_joined_words(value: str) -> str:
    """Insert a space where OCR dropped it between lowercase and Uppercase (e.g., PremaLatha -> Prema Latha)."""
    # Avoid touching IDs or all-caps strings
    value = re.sub(r"([a-z])([A-Z])", r"\1 \2", value)
    value = re.sub(r"\s+", " ", value).strip()
    return value


def _extract_label_value(
    text: str,
    patterns: list[str],
    stop_at_newline: bool = True,
) -> str:
    """Return the first non-empty regex capture group matching any label pattern."""
    flags = re.IGNORECASE | re.MULTILINE
    for pattern in patterns:
        match = re.search(pattern, text, flags)
        if match:
            raw = match.group(1)
            if stop_at_newline:
                raw = raw.splitlines()[0]
            cleaned = _clean_value(raw)
            if cleaned:
                return cleaned
    return ""


def _group_ocr_lines(ocr_result: list) -> str:
    """Group RapidOCR bounding boxes into reading-order lines with double-space column gaps."""
    items: list[tuple[float, float, float, float, str]] = []
    for entry in ocr_result:
        if not entry or len(entry) < 2:
            continue
        box, text = entry[0], str(entry[1]).strip()
        if not text:
            continue
        ys = [pt[1] for pt in box]
        xs = [pt[0] for pt in box]
        y_center = (min(ys) + max(ys)) / 2.0
        height = max(12.0, max(ys) - min(ys))
        items.append((y_center, min(xs), max(xs), height, text))

    if not items:
        return ""

    items.sort(key=lambda t: t[0])

    lines: list[list[tuple[float, float, float, float, str]]] = []
    for item in items:
        y_center, _, _, height, _ = item
        placed = False
        for line in reversed(lines[-4:]):
            ref_y = line[0][0]
            ref_h = max(line[0][3], height)
            if abs(y_center - ref_y) <= ref_h * 0.6:
                line.append(item)
                placed = True
                break
        if not placed:
            lines.append([item])

    output_lines: list[str] = []
    for line in lines:
        line.sort(key=lambda t: t[1])
        parts: list[str] = []
        prev_x_right = None
        for _, x_left, x_right, height, text in line:
            if prev_x_right is not None:
                gap = x_left - prev_x_right
                sep = "  " if gap > height * 0.8 else " "
                parts.append(sep + text)
            else:
                parts.append(text)
            prev_x_right = x_right
        output_lines.append("".join(parts))
    return "\n".join(output_lines)


def _resize_for_ocr(img, max_side: int = 1600):
    """Downscale oversized page images to speed up CPU OCR while preserving legibility."""
    import cv2

    h, w = img.shape[:2]
    largest = max(h, w)
    if largest <= max_side:
        return img
    scale = max_side / float(largest)
    return cv2.resize(img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)


def _cluster_line_positions(proj, min_val: float, gap: int = 12) -> list[int]:
    """Find merged center positions of detected table grid lines."""
    import numpy as np

    idxs = np.where(proj > min_val)[0]
    if len(idxs) == 0:
        return []
    groups: list[list[int]] = [[int(idxs[0])]]
    for i in idxs[1:]:
        val = int(i)
        if val - groups[-1][-1] <= gap:
            groups[-1].append(val)
        else:
            groups.append([val])
    return [int(np.mean(g)) for g in groups]


def _extract_tables_from_ocr_page(img, ocr_items: list) -> list[list[list[str]]]:
    """Detect bordered tables on a scanned page image and place OCR text into exact cells."""
    import cv2
    import numpy as np

    if not ocr_items:
        return []

    gray = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
    bw = cv2.adaptiveThreshold(~gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY, 15, -2)
    h_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (max(40, img.shape[1] // 25), 1))
    v_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(30, img.shape[0] // 25)))
    h_lines = cv2.morphologyEx(bw, cv2.MORPH_OPEN, h_kernel, iterations=2)
    v_lines = cv2.morphologyEx(bw, cv2.MORPH_OPEN, v_kernel, iterations=2)

    grid = cv2.add(h_lines, v_lines)
    contours, _ = cv2.findContours(grid, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    tables: list[list[list[str]]] = []
    for contour in contours:
        tx, ty, tw, th = cv2.boundingRect(contour)
        if tw < 300 or th < 100:
            continue

        y_edges = [
            ty + y
            for y in _cluster_line_positions(np.sum(h_lines[ty : ty + th, tx : tx + tw] > 0, axis=1), tw * 0.5)
        ]
        x_edges = [
            tx + x
            for x in _cluster_line_positions(np.sum(v_lines[ty : ty + th, tx : tx + tw] > 0, axis=0), th * 0.5)
        ]
        if len(y_edges) < 3 or len(x_edges) < 3:
            continue

        num_rows = len(y_edges) - 1
        num_cols = len(x_edges) - 1
        cell_items: list[list[list[tuple[float, float, str]]]] = [
            [[] for _ in range(num_cols)] for _ in range(num_rows)
        ]

        for entry in ocr_items:
            if not entry or len(entry) < 2:
                continue
            box, text = entry[0], str(entry[1]).strip()
            if not text:
                continue
            xc = sum(pt[0] for pt in box) / 4.0
            yc = sum(pt[1] for pt in box) / 4.0
            r_idx = next((i for i in range(num_rows) if y_edges[i] <= yc <= y_edges[i + 1]), None)
            c_idx = next((j for j in range(num_cols) if x_edges[j] <= xc <= x_edges[j + 1]), None)
            if r_idx is not None and c_idx is not None:
                cell_items[r_idx][c_idx].append((yc, xc, text))

        rows: list[list[str]] = []
        for r_idx in range(num_rows):
            row: list[str] = []
            for c_idx in range(num_cols):
                items = sorted(cell_items[r_idx][c_idx], key=lambda t: (t[0], t[1]))
                row.append(" ".join(t[2] for t in items).strip())
            if any(row):
                rows.append(row)

        if len(rows) >= 2:
            tables.append(rows)

    return tables


def _clean_cell_wrap(value: str) -> str:
    """Fix common mid-word line wraps inside narrow table cells."""
    value = _clean_value(value).rstrip(",")
    if not value:
        return ""
    # Join wrapped word fragments where the second chunk starts lowercase (e.g., "Thiruvatt ar" -> "Thiruvattar")
    value = re.sub(r"([A-Za-z]{3,})\s+([a-z]{2,})", r"\1\2", value)
    # Fix trailing single uppercase suffix joined to lowercase (e.g., "KulasekharamB" -> "Kulasekharam B")
    value = re.sub(r"([a-z]{3,})([A-Z])$", r"\1 \2", value)
    # Join known split district name wrap in Tamil Nadu AgriStack PDFs
    if value.upper() == "KANNIYA KUMARI":
        return "KANNIYAKUMARI"
    return value


def _extract_farmer_photo_from_ocr_page(img, ocr_items: list) -> bytes:
    """Detect and crop the farmer portrait right below the 'Farmer Photograph' label."""
    import cv2
    import numpy as np

    if not ocr_items:
        return b""

    label_box = None
    for entry in ocr_items:
        if not entry or len(entry) < 2:
            continue
        text = str(entry[1]).lower()
        if "photograph" in text or "photo" in text:
            label_box = entry[0]
            break

    if label_box is None:
        return b""

    xs = [pt[0] for pt in label_box]
    ys = [pt[1] for pt in label_box]
    lx1, lx2 = int(min(xs)), int(max(xs))
    ly2 = int(max(ys))

    # Search cleanly below the label for the square/portrait photo box
    ry1 = max(0, ly2 + 2)
    ry2 = min(img.shape[0], ly2 + 280)
    rx1 = max(0, lx1 - 60)
    rx2 = min(img.shape[1], lx2 + 80)
    roi = img[ry1:ry2, rx1:rx2]
    if roi.size == 0:
        return b""

    gray = cv2.cvtColor(roi, cv2.COLOR_RGB2GRAY)
    mask = (gray < 245).astype(np.uint8) * 255
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)

    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    best_rect = None
    best_area = 0
    for c in contours:
        x, y, cw, ch = cv2.boundingRect(c)
        if not (55 <= cw <= 280 and 65 <= ch <= 280):
            continue
        ratio = cw / float(ch)
        # Filter out wide section divider bars — keep only portrait/square photo shapes
        if not (0.55 <= ratio <= 1.35):
            continue
        area = cw * ch
        if area > best_area:
            best_area = area
            best_rect = (x, y, cw, ch)

    if best_rect is None:
        return b""

    x, y, cw, ch = best_rect
    crop = roi[y : y + ch, x : x + cw]
    # Re-crop tightly as PNG bytes
    ok, buf = cv2.imencode(".png", cv2.cvtColor(crop, cv2.COLOR_RGB2BGR))
    return buf.tobytes() if ok else b""


def _extract_farmer_photo_digital(doc: fitz.Document, page: fitz.Page) -> bytes:
    """Fallback for digital PDFs with a standalone embedded portrait image."""
    best_bytes = b""
    best_area = 0.0
    for img in page.get_images(full=True):
        xref = img[0]
        rects = page.get_image_rects(xref)
        if not rects:
            continue
        r = rects[0]
        if not (40 <= r.width <= 320 and 45 <= r.height <= 320):
            continue
        ratio = r.width / max(1.0, r.height)
        if not (0.55 <= ratio <= 1.35):
            continue
        area = r.width * r.height
        if area > best_area:
            try:
                best_bytes = doc.extract_image(xref).get("image", b"")
                best_area = area
            except Exception:
                continue
    return best_bytes


def _try_rapidocr_pdf(
    pdf_path: Path,
    progress_callback: ProgressCallback | None = None,
) -> tuple[str, list[list[list[str]]], bytes, str | None]:
    """Run completely offline OCR using rapidocr-onnxruntime, extract bordered tables and photo."""
    global _RAPID_OCR_ENGINE
    try:
        import numpy as np
        from rapidocr_onnxruntime import RapidOCR
    except ImportError:
        return "", [], b"", "rapidocr-onnxruntime is not installed."

    try:
        if _RAPID_OCR_ENGINE is None:
            _report(progress_callback, 32, "Loading offline OCR engine...")
            _RAPID_OCR_ENGINE = RapidOCR()

        chunks: list[str] = []
        ocr_tables: list[list[list[str]]] = []
        photo_bytes = b""
        with fitz.open(pdf_path) as doc:
            total_pages = max(1, len(doc))
            for idx, page in enumerate(doc):
                pct = 36 + int(((idx + 1) / total_pages) * 40)
                _report(progress_callback, pct, f"Running offline OCR on page {idx + 1} of {total_pages}...")
                pix = page.get_pixmap(dpi=145)
                img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
                if pix.n == 4:
                    img = img[:, :, :3].copy()
                elif pix.n == 1:
                    img = np.repeat(img, 3, axis=2)

                img = _resize_for_ocr(img, max_side=1600)
                result, _ = _RAPID_OCR_ENGINE(img)
                page_items = result or []
                if page_items:
                    if not photo_bytes:
                        photo_bytes = _extract_farmer_photo_from_ocr_page(img, page_items)
                    page_text = _group_ocr_lines(page_items)
                    if page_text.strip():
                        chunks.append(page_text)
                    page_tables = _extract_tables_from_ocr_page(img, page_items)
                    if page_tables:
                        ocr_tables.extend(page_tables)

        return "\n\n".join(chunks).strip(), ocr_tables, photo_bytes, None
    except Exception as exc:
        return "", [], b"", f"RapidOCR failed ({exc})."


def _try_tesseract_pdf(
    pdf_path: Path,
    progress_callback: ProgressCallback | None = None,
) -> tuple[str, str | None]:
    """Secondary offline OCR fallback using OpenCV + Tesseract if installed."""
    try:
        import cv2
        import numpy as np
        import pytesseract
    except ImportError:
        return (
            "",
            "This PDF appears to be scanned/image-based, and no offline OCR engine is available. "
            "Install rapidocr-onnxruntime or Tesseract OCR, or enter details manually.",
        )

    if not os.environ.get("TESSERACT_CMD"):
        for candidate in _TESSERACT_CANDIDATES:
            if Path(candidate).exists():
                pytesseract.pytesseract.tesseract_cmd = candidate
                break

    chunks: list[str] = []
    try:
        with fitz.open(pdf_path) as doc:
            total_pages = max(1, len(doc))
            for idx, page in enumerate(doc):
                pct = 36 + int(((idx + 1) / total_pages) * 40)
                _report(progress_callback, pct, f"Running Tesseract OCR on page {idx + 1} of {total_pages}...")
                pix = page.get_pixmap(dpi=220)
                img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
                if pix.n == 4:
                    gray = cv2.cvtColor(img, cv2.COLOR_RGBA2GRAY)
                elif pix.n == 3:
                    gray = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
                else:
                    gray = img

                denoised = cv2.fastNlMeansDenoising(gray, h=10)
                thresh = cv2.adaptiveThreshold(
                    denoised,
                    255,
                    cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                    cv2.THRESH_BINARY,
                    31,
                    15,
                )
                text = pytesseract.image_to_string(thresh)
                if text.strip():
                    chunks.append(text)
    except Exception as exc:
        return "", f"OCR could not run ({exc}). You can edit fields manually."

    return "\n".join(chunks).strip(), None


def _extract_tables(doc: fitz.Document) -> list[list[list[str]]]:
    """Extract table grids from all pages using PyMuPDF if supported."""
    tables: list[list[list[str]]] = []
    for page in doc:
        if not hasattr(page, "find_tables"):
            continue
        try:
            found = page.find_tables()
            for table in found.tables:
                rows = table.extract() or []
                cleaned_rows = [
                    [re.sub(r"\s+", " ", (cell or "")).strip() for cell in row]
                    for row in rows
                    if row and any((cell or "").strip() for cell in row)
                ]
                if cleaned_rows:
                    tables.append(cleaned_rows)
        except Exception:
            continue
    return tables


def _match_column_index(headers: list[str], keywords: tuple[str, ...]) -> int | None:
    for idx, header in enumerate(headers):
        h = header.lower().strip()
        if any(kw in h for kw in keywords):
            return idx
    return None


def _parse_land_details_from_tables(tables: list[list[list[str]]]) -> list[LandDetail]:
    """Find land details tables (including AgriStack headers) and map columns into LandDetail rows."""
    results: list[LandDetail] = []
    for rows in tables:
        header_row_idx = None
        col_map: dict[str, int] = {}

        for r_idx, row in enumerate(rows[:4]):
            norm_row = [re.sub(r"\s+", " ", h.lower()).strip() for h in row]

            district_idx = next(
                (i for i, h in enumerate(norm_row) if ("district" in h or "dist" in h) and "sub" not in h),
                None,
            )
            sub_dist_idx = _match_column_index(norm_row, ("sub district", "sub dist", "sub-dist", "subdist", "taluk", "tehsil", "block"))
            village_idx = _match_column_index(norm_row, ("village",))
            khata_idx = next(
                (i for i, h in enumerate(norm_row) if any(k in h for k in ("khata", "patta", "survey")) or h in {"s no.", "s no", "s.no", "s.no."}),
                None,
            )
            khasra_idx = _match_column_index(norm_row, ("khasra", "s/s no", "s/s", "plot", "gat", "sub division"))
            area_idx = next(
                (i for i, h in enumerate(norm_row) if "assigned" in h and "area" in h),
                None,
            )
            if area_idx is None:
                area_idx = _match_column_index(norm_row, ("totalarea", "total area", "area", "hectare", "acre", "extent"))

            found_map = {
                "district": district_idx,
                "sub_dist": sub_dist_idx,
                "village": village_idx,
                "khata": khata_idx,
                "khasra": khasra_idx,
                "area": area_idx,
            }
            valid = {k: v for k, v in found_map.items() if v is not None}
            if len(valid) >= 2 and ("khata" in valid or "khasra" in valid or "area" in valid):
                header_row_idx = r_idx
                col_map = valid
                break

        if header_row_idx is None:
            continue

        for row in rows[header_row_idx + 1 :]:
            def _get(key: str) -> str:
                idx = col_map.get(key)
                if idx is None or idx >= len(row):
                    return ""
                return _clean_cell_wrap(row[idx])

            detail = LandDetail(
                district=_get("district"),
                sub_dist=_get("sub_dist"),
                village=_get("village"),
                khata=_get("khata"),
                khasra=_get("khasra"),
                area=_get("area"),
            )
            if not detail.is_empty():
                results.append(detail)

    return results


def _normalize_gender(value: str) -> str:
    v = value.strip().lower()
    if not v:
        return ""
    if re.fullmatch(r"(?:male|m|ஆண்)", v):
        return "Male"
    if re.fullmatch(r"(?:female|f|பெண்)", v):
        return "Female"
    if re.fullmatch(r"(?:other|transgender|o|மூன்றாம் பாலினம்)", v):
        return "Other"
    if "female" in v:
        return "Female"
    if "male" in v:
        return "Male"
    if "other" in v or "trans" in v:
        return "Other"
    return ""


def _normalize_mobile(value: str) -> str:
    digits = re.sub(r"\D", "", value)
    if len(digits) == 12 and digits.startswith("91"):
        return digits[2:]
    if len(digits) == 11 and digits.startswith("0"):
        return digits[1:]
    return digits or value.strip()


def _normalize_aadhaar(value: str) -> str:
    cleaned = re.sub(r"\s+", "", value)
    if re.fullmatch(r"[Xx*]{8}\d{4}", cleaned):
        return f"XXXX XXXX {cleaned[-4:]}"
    digits = re.sub(r"\D", "", cleaned)
    if len(digits) == 12:
        return f"{digits[:4]} {digits[4:8]} {digits[8:]}"
    return value.strip()


def _parse_fields(text: str, tables: list[list[list[str]]], record: FarmerRecord) -> None:
    """Populate FarmerRecord fields from extracted text and tables using rule-based patterns."""
    # --- Name ---
    # 1) AgriStack specific: "FarmerName asperAadhaarin EnglishPremaLatha Alex  Farmer'sName in Local Language"
    name_raw = _extract_label_value(
        text,
        [
            r"Farmer\s*Name\s*as\s*per\s*Aadhaa?r\s*in\s*English\s*[:\-–]?\s*(.+?)(?=\s{2,}|\s*Farmer(?:'?s)?\s*Name|\s*Gender|\s*Identifier|$)",
            r"Name\s*as\s*per\s*Aadhaa?r\s*(?:in\s*English)?\s*[:\-–]?\s*(.+?)(?=\s{2,}|\s*Farmer(?:'?s)?\s*Name|\s*Gender|$)",
            r"as\s*per\s*Aadhaa?r\s*in\s*English\s*[:\-–]?\s*(.+?)(?=\s{2,}|\s*Farmer(?:'?s)?\s*Name|\s*Gender|$)",
            r"(?:Farmer(?:'s)?\s*Name|Name\s*of\s*(?:the\s*)?Farmer|Applicant\s*Name|பெயர்)\s*[:\-–]\s*(.+?)(?=\s{2,}|\s*Farmer(?:'?s)?\s*Name|\s*Gender|$)",
            r"(?:^|\n)\s*Name\s*[:\-–]\s*(.+?)(?=\s{2,}|$)",
        ],
    )
    if name_raw:
        # Clean stray trailing words from adjacent form column headers
        name_raw = re.sub(r"\s+Farmer(?:'?s)?(?:\s+Name.*)?$", "", name_raw, flags=re.IGNORECASE)
        name_raw = _clean_value(name_raw)
        # Restore space if OCR joined words like "PremaLatha" -> "Prema Latha"
        name_raw = _split_joined_words(name_raw)
    record.name = name_raw

    # --- Gender (allow missing space between label and value, e.g., "GenderFemale") ---
    gender_raw = _extract_label_value(
        text,
        [
            r"(?:Gender|Sex|பாலினம்)\s*[:\-–]?\s*(Female|Male|Transgender|Other|ஆண்|பெண்)",
        ],
    )
    if not gender_raw:
        standalone = re.search(r"\b(Female|Male|Transgender)\b", text, re.IGNORECASE)
        if standalone:
            gender_raw = standalone.group(1)
    if not gender_raw:
        # Handle OCR gluing like "GenderFemale" or "SexMale"
        glued = re.search(r"(?:gender|sex)(female|male|transgender|other)", text, re.IGNORECASE)
        if glued:
            gender_raw = glued.group(1)
    record.gender = _normalize_gender(gender_raw)

    # --- Date of Birth ---
    record.dob = _extract_label_value(
        text,
        [
            r"(?:Date\s*of\s*Birth|D\.?\s*O\.?\s*B\.?|Birth\s*Date|பிறந்த\s*தேதி)\s*[:\-–]?\s*(\d{1,2}[\/\-.]\d{1,2}[\/\-.]\d{2,4})",
            r"(?:Year\s*of\s*Birth|YOB)\s*[:\-–]?\s*(\d{4})",
        ],
    )

    # --- Mobile Number ---
    mobile_raw = _extract_label_value(
        text,
        [
            r"(?:Mobile\s*(?:No\.?|Number)?|Phone\s*(?:No\.?|Number)?|Contact\s*(?:No\.?)?|கைபேசி)\s*[:\-–]?\s*(\+?\d[\d\s\-]{8,14})",
        ],
    )
    if not mobile_raw:
        fallback_mobile = re.search(r"\b([6-9]\d{9})\b", text)
        if fallback_mobile:
            mobile_raw = fallback_mobile.group(1)
    record.mobile = _normalize_mobile(mobile_raw)

    # --- Aadhaar ---
    aadhaar_raw = _extract_label_value(
        text,
        [
            r"(?:Aadhaar|Aadhar|UID)(?:\s*(?:No\.?|Number))?\s*[:\-–]?\s*([Xx*\d][Xx*\d\s\-]{10,16})",
        ],
    )
    if not aadhaar_raw:
        fallback_aadhaar = re.search(
            r"\b(?:[Xx*]{4}[\s\-]?[Xx*]{4}[\s\-]?\d{4}|\d{4}[\s\-]\d{4}[\s\-]\d{4})\b",
            text,
        )
        if fallback_aadhaar:
            aadhaar_raw = fallback_aadhaar.group(0)
    record.aadhaar = _normalize_aadhaar(aadhaar_raw)

    # --- Farmer ID (supports value on the NEXT line after "Farmer ID:") ---
    farmer_id_raw = _extract_label_value(
        text,
        [
            r"Farmer\s*(?:ID|Id)\s*[:\-–]?\s*\r?\n?\s*([A-Za-z0-9\/\-_]{5,30})",
            r"(?:Agri\s*ID|Enrol(?:l)?ment\s*(?:ID|No\.?)|Registration\s*(?:ID|No\.?))\s*[:\-–]?\s*\r?\n?\s*([A-Za-z0-9\/\-_]{5,30})",
        ],
    )
    if farmer_id_raw.lower() in {"details", "photograph", "form", "number", "registration"}:
        farmer_id_raw = ""
    if not farmer_id_raw:
        # AgriStack Farmer IDs are typically 11-12 digit numbers near "Farmer ID"
        m = re.search(r"Farmer\s*ID[\s\S]{0,60}?(\b\d{10,14}\b)", text, re.IGNORECASE)
        if m:
            farmer_id_raw = m.group(1)
    record.farmer_id = farmer_id_raw

    # --- Address (supports AgriStack "AddressInEnglish13/173,PULIERANGHY，  Address In Local Language") ---
    addr_raw = _extract_label_value(
        text,
        [
            r"Address\s*In\s*English\s*[:\-–]?\s*(.+?)(?=\s{2,}|\s*Address\s*In\s*Local|\s*Farmer\s*type|\s*Occupation|$)",
        ],
    )
    if not addr_raw:
        addr_match = re.search(
            r"(?:Permanent\s*Address|Residential\s*Address|Address|முகவரி)\s*[:\-–]\s*"
            r"(.+?)(?=\n\s*(?:Land\s*Details|Land\s*Ownership|Farmer\s*type|Farmer\s*ID|Mobile|Phone|Aadhaar|Aadhar|Date\s*of\s*Birth|DOB|Gender|District\s*Sub|Khata|Khasra|Bank\s*Details|$))",
            text,
            re.IGNORECASE | re.DOTALL,
        )
        if addr_match:
            lines = [line.strip() for line in addr_match.group(1).splitlines() if line.strip()]
            addr_raw = ", ".join(lines) if len(lines) <= 3 else "\n".join(lines)
    if addr_raw:
        addr_raw = _clean_value(addr_raw)
        # Ensure clean space after comma when OCR omits it (e.g., "13/173,PULIERANGHY")
        addr_raw = re.sub(r",\s*", ", ", addr_raw).rstrip(", ")
    record.address = addr_raw

    # --- Land details from tables first ---
    record.land_details = _parse_land_details_from_tables(tables)

    # Fallback: individual labeled fields (require explicit colon/dash so headers never leak in)
    if not record.land_details:
        district = _extract_label_value(text, [r"(?:^|\n)\s*District\s*[:\-–]\s*([A-Za-z\s]+)"])
        sub_dist = _extract_label_value(
            text,
            [r"(?:Sub\s*[\-]?\s*Dist(?:rict)?|Taluk|Tehsil|Block)\s*[:\-–]\s*([A-Za-z\s]+)"],
        )
        village = _extract_label_value(text, [r"(?:^|\n)\s*Village\s*[:\-–]\s*([A-Za-z\s]+)"])
        khata = _extract_label_value(text, [r"(?:Khata(?:\s*No\.?)?|Patta(?:\s*No\.?)?)\s*[:\-–]\s*([A-Za-z0-9\/\-]+)"])
        khasra = _extract_label_value(
            text,
            [r"(?:Khasra(?:\s*No\.?)?|Survey\s*(?:No\.?)?|Plot\s*(?:No\.?)?)\s*[:\-–]\s*([A-Za-z0-9\/\-]+)"],
        )
        area = _extract_label_value(text, [r"(?:Area|Land\s*Area|Total\s*Area)\s*[:\-–]\s*([\d.]+\s*[A-Za-z.]*)"])

        fallback_row = LandDetail(
            district=district,
            sub_dist=sub_dist,
            village=village,
            khata=khata,
            khasra=khasra,
            area=area,
        )
        if not fallback_row.is_empty():
            record.land_details.append(fallback_row)


def validate_record(record: FarmerRecord) -> list[str]:
    """Validate extracted/edited fields and return human-readable warning messages."""
    warnings: list[str] = []
    if not record.name.strip():
        warnings.append("Name is missing.")
    if not record.gender.strip():
        warnings.append("Gender is missing.")
    if not record.dob.strip():
        warnings.append("Date of Birth is missing.")
    if not record.mobile.strip():
        warnings.append("Mobile number is missing.")
    elif not re.fullmatch(r"\d{10}", re.sub(r"\D", "", record.mobile)):
        warnings.append("Mobile number should be 10 digits.")
    if not record.farmer_id.strip():
        warnings.append("Farmer ID is missing.")
    if record.aadhaar.strip():
        cleaned = re.sub(r"[\s\-]", "", record.aadhaar)
        if not (re.fullmatch(r"\d{12}", cleaned) or re.fullmatch(r"[Xx*]{8}\d{4}", cleaned)):
            warnings.append("Aadhaar format looks unusual (expected 12 digits or XXXX XXXX 1234).")
    return warnings


def extract_farmer_record(
    pdf_path: Path | str,
    progress_callback: ProgressCallback | None = None,
) -> FarmerRecord:
    """Extract all Farmer ID card fields from a Farmer Registration PDF."""
    path = Path(pdf_path)
    record = FarmerRecord(source_pdf=str(path), extracted=True)

    _report(progress_callback, 10, "Opening PDF document...")
    if not path.exists():
        record.extraction_method = "none"
        record.warnings = [f"File not found: {path}"]
        return record

    tables: list[list[list[str]]] = []
    page_texts: list[str] = []

    try:
        with fitz.open(path) as doc:
            _report(progress_callback, 22, f"Scanning {len(doc)} page(s) for embedded text...")
            for page in doc:
                text = page.get_text("text") or ""
                if text.strip():
                    page_texts.append(text)
            tables = _extract_tables(doc)
    except Exception as exc:
        record.extraction_method = "none"
        record.warnings = [f"Could not read PDF: {exc}"]
        return record

    full_text = "\n".join(page_texts).strip()

    if len(full_text) >= 20:
        record.extraction_method = "text"
        record.raw_text = full_text
        try:
            with fitz.open(path) as doc:
                if len(doc) > 0:
                    record.photo_bytes = _extract_farmer_photo_digital(doc, doc[0])
        except Exception:
            pass
        _report(progress_callback, 70, "Embedded text found! Parsing fields...")
    else:
        _report(progress_callback, 28, "Scanned PDF detected — starting offline OCR...")
        ocr_text, ocr_tables, photo_bytes, rapid_err = _try_rapidocr_pdf(path, progress_callback=progress_callback)
        if photo_bytes:
            record.photo_bytes = photo_bytes
        if ocr_text:
            record.extraction_method = "ocr"
            record.raw_text = ocr_text
            full_text = ocr_text
            if ocr_tables:
                tables.extend(ocr_tables)
        else:
            tess_text, tess_err = _try_tesseract_pdf(path, progress_callback=progress_callback)
            if tess_text:
                record.extraction_method = "ocr"
                record.raw_text = tess_text
                full_text = tess_text
            else:
                record.extraction_method = "none"
                record.raw_text = full_text
                msg = tess_err or rapid_err or "No readable text found in PDF."
                record.warnings.append(msg)

    _report(progress_callback, 84, "Parsing farmer details & land records...")
    if full_text or tables:
        _parse_fields(full_text, tables, record)

    _report(progress_callback, 94, "Validating extracted fields...")
    record.warnings.extend(validate_record(record))
    _report(progress_callback, 100, "Extraction complete!")
    return record
