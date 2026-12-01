"""Lapisan Pure Functional Core Module 10 (0 side-effect, 0 mutasi)."""

from .before_after import compare_before_after, select_before_after_sessions
from .change_area_detection import (
    detect_significant_change_areas,
    filter_areas_by_predicate,
    get_significant_areas,
)
from .change_magnitude import (
    calculate_change_magnitude,
    classify_change_magnitude,
    create_magnitude_classifier,
    summarize_magnitude_levels,
)
from .fp_utils import (
    Result,
    compose,
    consecutive_pairs,
    err,
    freeze_mapping,
    ok,
    pipe,
    safe_call,
)
from .land_cover_change import (
    get_changed_areas,
    identify_land_cover_changes,
    summarize_land_cover_transitions,
)
from .module_contracts import (
    DEFAULT_PLUGINS,
    Module1Session,
    PluginSessionResult,
    SessionImage,
    SkippedImage,
    build_module3_layer_payload,
    build_module11_summary_payload,
    execute_plugins_per_session,
    normalize_module1_session,
    normalize_module2_session_result,
    request_sessions_from_module1,
)
from .multi_date import (
    extract_session_images,
    manage_multi_date_images,
    parse_iso_date,
    sort_observations_by_date,
    validate_image_record,
)
from .temporal_pipeline import (
    analyze_session_pair,
    analyze_temporal_from_raw_payloads,
    run_temporal_analysis,
    safe_run_temporal_analysis,
)
from .tree_count_change import (
    calculate_tree_count_change,
    summarize_tree_count_changes,
)
from .vegetation_coverage import (
    calculate_vegetation_change,
    calculate_vegetation_coverage_by_location,
    summarize_vegetation_changes,
)
from .visualization_prep import (
    build_visualization_data,
    format_analytical_report,
)

__all__ = [
    "DEFAULT_PLUGINS",
    "Module1Session",
    "PluginSessionResult",
    "Result",
    "SessionImage",
    "SkippedImage",
    "analyze_session_pair",
    "analyze_temporal_from_raw_payloads",
    "build_module3_layer_payload",
    "build_module11_summary_payload",
    "build_visualization_data",
    "calculate_change_magnitude",
    "calculate_tree_count_change",
    "calculate_vegetation_change",
    "calculate_vegetation_coverage_by_location",
    "classify_change_magnitude",
    "compare_before_after",
    "compose",
    "consecutive_pairs",
    "create_magnitude_classifier",
    "detect_significant_change_areas",
    "err",
    "execute_plugins_per_session",
    "extract_session_images",
    "filter_areas_by_predicate",
    "format_analytical_report",
    "freeze_mapping",
    "get_changed_areas",
    "get_significant_areas",
    "identify_land_cover_changes",
    "manage_multi_date_images",
    "normalize_module1_session",
    "normalize_module2_session_result",
    "ok",
    "parse_iso_date",
    "pipe",
    "request_sessions_from_module1",
    "run_temporal_analysis",
    "safe_call",
    "safe_run_temporal_analysis",
    "select_before_after_sessions",
    "sort_observations_by_date",
    "summarize_land_cover_transitions",
    "summarize_magnitude_levels",
    "summarize_tree_count_changes",
    "summarize_vegetation_changes",
    "validate_image_record",
]
