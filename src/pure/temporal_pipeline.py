"""
End-to-End Functional Pipeline untuk Module 10 (100% Pure, Zero Mutation).
"""

from typing import Any, Callable, Dict, List, Mapping, Sequence, Tuple

from .before_after import compare_before_after
from .change_area_detection import (
    detect_significant_change_areas,
    get_significant_areas,
)
from .change_magnitude import (
    calculate_change_magnitude,
    summarize_magnitude_levels,
)
from .fp_utils import Result, compose, consecutive_pairs, pipe, safe_call
from .land_cover_change import (
    get_changed_areas,
    identify_land_cover_changes,
    summarize_land_cover_transitions,
)
from .module_contracts import (
    DEFAULT_PLUGINS,
    Module1Session,
    PluginSessionResult,
    build_module3_layer_payload,
    build_module11_summary_payload,
    execute_plugins_per_session,
    normalize_module1_session,
    normalize_module2_session_result,
    request_sessions_from_module1,
)
from .multi_date import manage_multi_date_images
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


def _select_magnitude_inputs(
    before_plugin: PluginSessionResult,
    after_plugin: PluginSessionResult,
    magnitude_source: str,
) -> Tuple[Dict[str, float], Dict[str, float]]:
    if magnitude_source == "vegetation_coverage":
        return before_plugin.vegetation_dict(), after_plugin.vegetation_dict()
    if magnitude_source == "tree_count":
        return (
            {k: float(v) for k, v in before_plugin.tree_count_dict().items()},
            {k: float(v) for k, v in after_plugin.tree_count_dict().items()},
        )
    if magnitude_source == "observation_values":
        return before_plugin.observation_dict(), after_plugin.observation_dict()
    raise ValueError(
        "magnitude_source harus salah satu dari: "
        "'vegetation_coverage', 'tree_count', atau 'observation_values'"
    )


def analyze_session_pair(
    before_session: Module1Session,
    after_session: Module1Session,
    before_plugin: PluginSessionResult,
    after_plugin: PluginSessionResult,
    threshold: float = 10.0,
    magnitude_source: str = "observation_values",
) -> Dict[str, Any]:
    """
    Pure function: menjalankan seluruh analisis M10.1–M10.8 untuk sepasang
    session (before & after) yang sudah memiliki hasil plugin dari Modul 2.
    Menangani baik kondisi normal maupun kondisi kosong (tidak ada lokasi/deteksi).
    """
    all_images = tuple(
        img.to_dict()
        for sess in (before_session, after_session)
        for img in sess.images
    )

    # M10.1: Kelompokkan citra berdasarkan tanggal akuisisi
    grouped_images = manage_multi_date_images(all_images)

    # M10.2: Bandingkan pasangan citra before & after
    before_after_info = compare_before_after(
        before_session.images[0].to_dict(),
        after_session.images[0].to_dict(),
    )

    # M10.3: Perubahan tutupan vegetasi (Plugin M5 lewat Modul 2)
    before_veg = before_plugin.vegetation_dict()
    after_veg = after_plugin.vegetation_dict()
    has_veg = bool(before_veg or after_veg)
    veg_by_location = (
        calculate_vegetation_coverage_by_location(before_veg, after_veg)
        if has_veg
        else []
    )
    veg_summary = summarize_vegetation_changes(veg_by_location)
    veg_overall = (
        calculate_vegetation_change(
            veg_summary["avg_before"], veg_summary["avg_after"]
        )
        if veg_by_location
        else None
    )

    # M10.4: Perubahan tutupan lahan (Plugin M8 lewat Modul 2)
    before_lc = before_plugin.land_cover_dict()
    after_lc = after_plugin.land_cover_dict()
    has_lc = bool(before_lc or after_lc)
    land_cover_results = (
        identify_land_cover_changes(before_lc, after_lc) if has_lc else []
    )
    land_cover_changed = get_changed_areas(land_cover_results)
    land_cover_summary = summarize_land_cover_transitions(land_cover_results)

    # M10.5: Perubahan jumlah pohon (Plugin M7 lewat Modul 2)
    before_trees = before_plugin.tree_count_dict()
    after_trees = after_plugin.tree_count_dict()
    has_trees = bool(before_trees or after_trees)
    tree_count_results = (
        calculate_tree_count_change(before_trees, after_trees) if has_trees else []
    )
    tree_count_summary = summarize_tree_count_changes(tree_count_results)

    # M10.6 & M10.7: Magnitude perubahan & deteksi area signifikan
    before_mag, after_mag = _select_magnitude_inputs(
        before_plugin, after_plugin, magnitude_source
    )
    has_mag = bool(before_mag or after_mag)
    magnitude_results = (
        calculate_change_magnitude(before_mag, after_mag) if has_mag else []
    )
    magnitude_summary = summarize_magnitude_levels(magnitude_results)
    significant_area_results = (
        detect_significant_change_areas(before_mag, after_mag, threshold=threshold)
        if has_mag
        else []
    )
    significant_areas = get_significant_areas(significant_area_results)

    is_empty = not (
        veg_by_location or land_cover_results or tree_count_results or magnitude_results
    )

    # M10.8 (Pure): Data visualisasi & laporan teks
    visualization_data = build_visualization_data(
        before_after_info["before"]["image_path"],
        before_after_info["after"]["image_path"],
        significant_area_results or land_cover_results,
    )
    text_report = format_analytical_report(
        land_cover_results=land_cover_results,
        tree_results=tree_count_results,
        veg_results=veg_by_location or veg_overall,
        magnitude_results=magnitude_results,
        significant_results=significant_area_results,
        period_label=before_after_info["period_label"],
    )

    # Output Modul 3.4 (`SpatialResultPayload` sesuai `module_10/functions.rs`)
    layer_for_module3 = build_module3_layer_payload(
        before_after_info=before_after_info,
        vegetation_by_location=veg_by_location,
        land_cover_results=land_cover_results,
        tree_count_results=tree_count_results,
        significant_area_results=significant_area_results,
        before_spatial=dict(before_plugin.spatial_metadata),
        after_spatial=dict(after_plugin.spatial_metadata),
        before_session_id=before_session.session_id,
        after_session_id=after_session.session_id,
    )

    # Output Modul 11.5 (`TemporalChangeResult` + `ComparisonRecord`)
    summary_for_module11 = build_module11_summary_payload(
        before_after_info=before_after_info,
        vegetation_summary=veg_summary,
        land_cover_summary=land_cover_summary,
        tree_count_summary=tree_count_summary,
        magnitude_summary=magnitude_summary,
        significant_areas=significant_areas,
        before_session=before_session,
        after_session=after_session,
        before_coverage_source=before_plugin.coverage_source,
        after_coverage_source=after_plugin.coverage_source,
    )

    # Output User (selisih hasil lengkap + pelaporan skipped images Modul 1.4)
    skipped_images = [
        *[s.to_dict() for s in before_session.skipped],
        *[s.to_dict() for s in after_session.skipped],
    ]
    diff_for_user = {
        "is_empty": is_empty,
        "empty_reason": (
            "Tidak ada hasil deteksi lokasi dari plugin Modul 2 pada sesi terpilih."
            if is_empty
            else None
        ),
        "threshold": float(threshold),
        "magnitude_source": magnitude_source,
        "coverage_sources": {
            "before": before_plugin.coverage_source,
            "after": after_plugin.coverage_source,
        },
        "skipped_images": skipped_images,
        "sessions": {
            "before_session_id": before_session.session_id,
            "after_session_id": after_session.session_id,
        },
        "multi_date_images": grouped_images,
        "before_after": before_after_info,
        "vegetation_coverage_change": {
            "overall": veg_overall,
            "by_location": veg_by_location,
        },
        "land_cover_change": {
            "all": land_cover_results,
            "changed_areas": land_cover_changed,
        },
        "tree_count_change": tree_count_results,
        "change_magnitude": magnitude_results,
        "change_area_detection": {
            "all": significant_area_results,
            "significant_areas": significant_areas,
        },
        "visualization_data": visualization_data,
        "text_report": text_report,
    }

    return {
        "is_empty": is_empty,
        "module_3_layer_data": layer_for_module3,
        "module_11_summary": summary_for_module11,
        "user_diff": diff_for_user,
    }


def analyze_temporal_from_raw_payloads(
    before_raw_session: Mapping[str, Any],
    after_raw_session: Mapping[str, Any],
    before_raw_plugin_result: Mapping[str, Any],
    after_raw_plugin_result: Mapping[str, Any],
    threshold: float = 10.0,
    magnitude_source: str = "observation_values",
    auto_order: bool = True,
) -> Dict[str, Any]:
    """Pure entry point untuk payload mentah dari Modul 1 dan Modul 2."""
    before_sess = normalize_module1_session(before_raw_session)
    after_sess = normalize_module1_session(after_raw_session)

    pairs = (
        (before_sess, before_raw_plugin_result),
        (after_sess, after_raw_plugin_result),
    )
    ordered = (
        tuple(sorted(pairs, key=lambda pair: (pair[0].acquisition_date, pair[0].session_id)))
        if auto_order
        else pairs
    )
    first_sess, first_raw_plugin = ordered[0]
    second_sess, second_raw_plugin = ordered[1]

    first_plugin = normalize_module2_session_result(first_raw_plugin, first_sess)
    second_plugin = normalize_module2_session_result(second_raw_plugin, second_sess)

    return analyze_session_pair(
        before_session=first_sess,
        after_session=second_sess,
        before_plugin=first_plugin,
        after_plugin=second_plugin,
        threshold=threshold,
        magnitude_source=magnitude_source,
    )


def run_temporal_analysis(
    selected_session_ids: Sequence[str],
    session_provider: Callable[[str], Mapping[str, Any]],
    plugin_executor: Callable[[Dict[str, Any], Tuple[str, ...]], Mapping[str, Any]],
    threshold: float = 10.0,
    available_plugins: Sequence[str] = DEFAULT_PLUGINS,
    magnitude_source: str = "observation_values",
    preserve_order: bool = False,
) -> Dict[str, Any]:
    """
    Orkestrator utama sesuai Sequence Diagram `TEMPORAL ANALYSIS`.
    Jika `preserve_order=True`, urutan input user dipertahankan (berguna untuk
    mendeteksi error tanggal terbalik saat before > after).
    """
    sessions = (
        tuple(
            map(
                lambda sid: normalize_module1_session(session_provider(sid)),
                selected_session_ids,
            )
        )
        if preserve_order
        else request_sessions_from_module1(selected_session_ids, session_provider)
    )
    if len(sessions) < 2:
        raise ValueError("Analisis temporal memerlukan minimal 2 session_id")

    plugin_results = execute_plugins_per_session(
        sessions,
        plugin_executor=plugin_executor,
        available_plugins=available_plugins,
    )

    if len(sessions) == 2:
        return analyze_session_pair(
            before_session=sessions[0],
            after_session=sessions[1],
            before_plugin=plugin_results[0],
            after_plugin=plugin_results[1],
            threshold=threshold,
            magnitude_source=magnitude_source,
        )

    session_pairs = consecutive_pairs(sessions)
    plugin_pairs = consecutive_pairs(plugin_results)

    consecutive_comparisons: List[Dict[str, Any]] = [
        analyze_session_pair(
            before_session=s_before,
            after_session=s_after,
            before_plugin=p_before,
            after_plugin=p_after,
            threshold=threshold,
            magnitude_source=magnitude_source,
        )
        for (s_before, s_after), (p_before, p_after) in zip(
            session_pairs, plugin_pairs
        )
    ]

    overall_comparison = analyze_session_pair(
        before_session=sessions[0],
        after_session=sessions[-1],
        before_plugin=plugin_results[0],
        after_plugin=plugin_results[-1],
        threshold=threshold,
        magnitude_source=magnitude_source,
    )

    return {
        "multi_session": True,
        "session_order": [s.session_id for s in sessions],
        "overall": overall_comparison,
        "consecutive_comparisons": consecutive_comparisons,
    }


def safe_run_temporal_analysis(
    selected_session_ids: Sequence[str],
    session_provider: Callable[[str], Mapping[str, Any]],
    plugin_executor: Callable[[Dict[str, Any], Tuple[str, ...]], Mapping[str, Any]],
    threshold: float = 10.0,
    available_plugins: Sequence[str] = DEFAULT_PLUGINS,
    magnitude_source: str = "observation_values",
    preserve_order: bool = False,
) -> Result[Dict[str, Any], str]:
    """
    Versi fungsional berbasis Result monad (`Ok` / `Err`) sehingga UI dan
    pemanggil antarmodul dapat menangani galat tanpa crash exception.
    """
    return safe_call(
        run_temporal_analysis,
        selected_session_ids,
        session_provider,
        plugin_executor,
        threshold=threshold,
        available_plugins=available_plugins,
        magnitude_source=magnitude_source,
        preserve_order=preserve_order,
        error_code="TEMPORAL_ANALYSIS_ERROR",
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
