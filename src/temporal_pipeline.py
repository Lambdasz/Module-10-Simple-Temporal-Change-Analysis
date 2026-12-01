"""Backward-compatible shim ke src.pure.temporal_pipeline."""

import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from src.pure.temporal_pipeline import (
        analyze_session_pair,
        analyze_temporal_from_raw_payloads,
        compose,
        consecutive_pairs,
        pipe,
        run_temporal_analysis,
        safe_run_temporal_analysis,
    )
else:
    from .pure.temporal_pipeline import (
        analyze_session_pair,
        analyze_temporal_from_raw_payloads,
        compose,
        consecutive_pairs,
        pipe,
        run_temporal_analysis,
        safe_run_temporal_analysis,
    )

__all__ = [
    "analyze_session_pair",
    "analyze_temporal_from_raw_payloads",
    "compose",
    "consecutive_pairs",
    "pipe",
    "run_temporal_analysis",
    "safe_run_temporal_analysis",
]
