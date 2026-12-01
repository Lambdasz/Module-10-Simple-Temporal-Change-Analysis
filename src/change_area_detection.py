"""M10.7 - Backward-compatible shim ke src.pure.change_area_detection."""

import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from src.pure.change_area_detection import (
        detect_significant_change_areas,
        filter_areas_by_predicate,
        get_significant_areas,
    )
else:
    from .pure.change_area_detection import (
        detect_significant_change_areas,
        filter_areas_by_predicate,
        get_significant_areas,
    )

__all__ = [
    "detect_significant_change_areas",
    "filter_areas_by_predicate",
    "get_significant_areas",
]

if __name__ == "__main__":
    results = detect_significant_change_areas(
        {"area-A": 60.0, "area-B": 50.0, "area-C": 75.0},
        {"area-A": 72.0, "area-B": 52.0, "area-C": 55.0},
        threshold=10.0,
    )
    print("=== M10.7 CHANGE AREA DETECTION ===")
    print(results)
    print("Significant:", get_significant_areas(results))
