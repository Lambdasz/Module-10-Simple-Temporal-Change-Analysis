"""M10.6 - Backward-compatible shim ke src.pure.change_magnitude."""

import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from src.pure.change_magnitude import (
        calculate_change_magnitude,
        classify_change_magnitude,
        create_magnitude_classifier,
        summarize_magnitude_levels,
    )
else:
    from .pure.change_magnitude import (
        calculate_change_magnitude,
        classify_change_magnitude,
        create_magnitude_classifier,
        summarize_magnitude_levels,
    )

__all__ = [
    "calculate_change_magnitude",
    "classify_change_magnitude",
    "create_magnitude_classifier",
    "summarize_magnitude_levels",
]

if __name__ == "__main__":
    results = calculate_change_magnitude(
        {"area-A": 60.0, "area-B": 50.0, "area-C": 75.0},
        {"area-A": 72.0, "area-B": 52.0, "area-C": 55.0},
    )
    print("=== M10.6 CHANGE MAGNITUDE ANALYSIS ===")
    print(results)
