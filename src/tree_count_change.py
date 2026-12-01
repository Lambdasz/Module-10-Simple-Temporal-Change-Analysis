"""M10.5 - Backward-compatible shim ke src.pure.tree_count_change."""

import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from src.pure.tree_count_change import (
        calculate_tree_count_change,
        summarize_tree_count_changes,
    )
else:
    from .pure.tree_count_change import (
        calculate_tree_count_change,
        summarize_tree_count_changes,
    )

__all__ = ["calculate_tree_count_change", "summarize_tree_count_changes"]

if __name__ == "__main__":
    results = calculate_tree_count_change(
        {"area-A": 120, "area-B": 80, "area-C": 50},
        {"area-A": 105, "area-B": 95, "area-C": 50},
    )
    print("=== M10.5 TREE COUNT CHANGE ===")
    print(results)
