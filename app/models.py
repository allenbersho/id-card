"""Data models for extracted Farmer ID card records."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class LandDetail:
    """Single row of land details shown on the back of the Farmer ID card."""

    district: str = ""
    sub_dist: str = ""
    village: str = ""
    khata: str = ""
    khasra: str = ""
    area: str = ""

    def is_empty(self) -> bool:
        return not any(
            v.strip()
            for v in (self.district, self.sub_dist, self.village, self.khata, self.khasra, self.area)
        )


@dataclass
class FarmerRecord:
    """All fields needed to populate the front and back of the Farmer ID card."""

    source_pdf: str = ""
    name: str = ""
    gender: str = ""
    dob: str = ""
    mobile: str = ""
    aadhaar: str = ""
    farmer_id: str = ""
    address: str = ""
    land_details: list[LandDetail] = field(default_factory=list)

    # Extraction metadata
    raw_text: str = ""
    extraction_method: str = ""  # "text", "ocr", "none"
    warnings: list[str] = field(default_factory=list)
    extracted: bool = False
