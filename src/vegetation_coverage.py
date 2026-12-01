"""M10.3 - Backward-compatible shim ke src.pure.vegetation_coverage."""

import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from src.pure.vegetation_coverage import (
        calculate_vegetation_change,
        calculate_vegetation_coverage_by_location,
        summarize_vegetation_changes,
    )
else:
    from .pure.vegetation_coverage import (
        calculate_vegetation_change,
        calculate_vegetation_coverage_by_location,
        summarize_vegetation_changes,
    )

__all__ = [
    "calculate_vegetation_change",
    "calculate_vegetation_coverage_by_location",
    "summarize_vegetation_changes",
]

if __name__ == "__main__":
    print("=== M10.3 VEGETATION COVERAGE CHANGE ===")
    print(calculate_vegetation_change(60.0, 72.0))
