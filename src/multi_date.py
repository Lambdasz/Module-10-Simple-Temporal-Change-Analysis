"""M10.1 - Backward-compatible shim ke src.pure.multi_date."""

import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from src.pure.multi_date import (
        extract_session_images,
        manage_multi_date_images,
        parse_iso_date,
        sort_observations_by_date,
        validate_image_record,
    )
else:
    from .pure.multi_date import (
        extract_session_images,
        manage_multi_date_images,
        parse_iso_date,
        sort_observations_by_date,
        validate_image_record,
    )

__all__ = [
    "extract_session_images",
    "manage_multi_date_images",
    "parse_iso_date",
    "sort_observations_by_date",
    "validate_image_record",
]

if __name__ == "__main__":
    sample_images = [
        {"image_path": "data/session_2026_02_after.png", "acquisition_date": "2026-02-10"},
        {"image_path": "data/session_2026_01_before.png", "acquisition_date": "2026-01-10"},
        {"image_path": "data/session_2026_03_latest.png", "acquisition_date": "2026-02-10"},
    ]
    print("=== M10.1 MULTI-DATE IMAGE MANAGEMENT ===")
    print(manage_multi_date_images(sample_images))
