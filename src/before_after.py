"""M10.2 - Backward-compatible shim ke src.pure.before_after."""

import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from src.pure.before_after import (
        compare_before_after,
        select_before_after_sessions,
    )
else:
    from .pure.before_after import (
        compare_before_after,
        select_before_after_sessions,
    )

__all__ = ["compare_before_after", "select_before_after_sessions"]

if __name__ == "__main__":
    result = compare_before_after(
        {"image_path": "data/session_2026_01_before.png", "acquisition_date": "2026-01-10"},
        {"image_path": "data/session_2026_02_after.png", "acquisition_date": "2026-02-10"},
    )
    print("=== M10.2 BEFORE-AND-AFTER COMPARISON ===")
    print(result)
