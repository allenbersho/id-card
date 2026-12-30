"""Data models for extracted Farmer ID card and Ration Card records."""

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
    photo_bytes: bytes = b""  # Extracted farmer portrait PNG/JPEG
    land_details: list[LandDetail] = field(default_factory=list)

    # Extraction metadata
    raw_text: str = ""
    extraction_method: str = ""  # "text", "ocr", "none"
    warnings: list[str] = field(default_factory=list)
    extracted: bool = False


@dataclass
class FamilyMember:
    """Single family member entry in a Tamil Nadu Smart Ration Card."""

    name: str = ""
    gender: str = ""
    dob: str = ""
    relationship: str = ""

    def is_empty(self) -> bool:
        return not any(
            v.strip()
            for v in (self.name, self.gender, self.dob, self.relationship)
        )


@dataclass
class RationRecord:
    """All fields extracted from a Tamil Nadu TNPDS Ration Card PDF (Tamil Unicode)."""

    source_pdf: str = ""

    # Card details (மின்னணு அட்டை விவரங்கள்)
    card_number: str = ""      # குடும்ப அட்டை எண்
    shop_code: str = ""        # கடை குறியீடு
    ufc_number: str = ""       # மின்னணு அட்டை எண் (UFC)
    total_members: str = ""    # குடும்ப உறுப்பினர்கள்
    nfsa_type: str = ""        # NFSA அட்டை வகை (Card.Type)
    cylinder_count: str = ""   # சிலிண்டர் எண்ணிக்கை
    year: str = ""             # Issue / Print Year (e.g., 2026)
    qr_data: str = ""          # Custom or auto-generated QR payload text

    # Family head details (குடும்ப தலைவர் விவரங்கள்)
    head_name: str = ""          # பெயர்
    father_or_husband: str = ""  # தந்தை / கணவர் பெயர்
    dob: str = ""                # பிறந்த தேதி
    gender: str = ""             # பாலினம்
    photo_bytes: bytes = b""     # Extracted family head portrait JPEG/PNG

    # Family members (குடும்ப உறுப்பினர் விபரங்கள்)
    members: list[FamilyMember] = field(default_factory=list)

    # Address details (முகவரி விவரங்கள்)
    address_line1: str = ""  # முகவரி வரி 1
    address_line2: str = ""  # முகவரி வரி 2
    address_line3: str = ""  # முகவரி வரி 3
    village: str = ""        # கிராமம்
    taluk: str = ""          # தாலுகா
    district: str = ""       # மாவட்டம்
    pincode: str = ""        # அஞ்சல் குறியீடு

    # Extraction metadata
    raw_text: str = ""
    extraction_method: str = ""  # "text", "none"
    warnings: list[str] = field(default_factory=list)
    extracted: bool = False
