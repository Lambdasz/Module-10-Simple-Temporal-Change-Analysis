"""M10.4 - Backward-compatible shim ke src.pure.land_cover_change."""

import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from src.pure.land_cover_change import (
        get_changed_areas,
        identify_land_cover_changes,
        summarize_land_cover_transitions,
    )
else:
    from .pure.land_cover_change import (
        get_changed_areas,
        identify_land_cover_changes,
        summarize_land_cover_transitions,
    )

__all__ = [
    "get_changed_areas",
    "identify_land_cover_changes",
    "summarize_land_cover_transitions",
]

if __name__ == "__main__":
    results = identify_land_cover_changes(
        {"area-A": "vegetation", "area-B": "water", "area-C": "bare_soil"},
        {"area-A": "built_up", "area-B": "water", "area-C": "vegetation"},
    )
    print("=== M10.4 LAND-COVER CHANGE ===")
    print(results)
    print("Changed:", get_changed_areas(results))
