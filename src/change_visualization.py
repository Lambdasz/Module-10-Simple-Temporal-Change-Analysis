"""M10.8 - Facade menggabungkan Pure Formatter (src.pure) & I/O Renderer (src.io)."""

import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from src.io.cli_renderer import display_analytical_results, visualize_changes
    from src.pure.visualization_prep import (
        build_visualization_data,
        format_analytical_report,
    )
else:
    from .io.cli_renderer import display_analytical_results, visualize_changes
    from .pure.visualization_prep import (
        build_visualization_data,
        format_analytical_report,
    )

__all__ = [
    "build_visualization_data",
    "display_analytical_results",
    "format_analytical_report",
    "visualize_changes",
]

if __name__ == "__main__":
    display_analytical_results(
        land_cover_results=[
            {"location_id": "area-A", "before": "vegetation", "after": "built_up", "changed": True},
        ],
        tree_results=[
            {"location_id": "area-A", "before": 120, "after": 105, "change": -15, "direction": "berkurang"},
        ],
        veg_results={"before": 60.0, "after": 72.0, "change": 12.0, "direction": "meningkat"},
        period_label="2026-01-10 -> 2026-02-10",
    )
