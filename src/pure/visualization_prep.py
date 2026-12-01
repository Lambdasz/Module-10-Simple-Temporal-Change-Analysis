"""M10.8 (Pure Core) - Persiapan Data Visualisasi & Formatter Laporan Murni."""

from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple, Union


def _veg_lines(
    veg_results: Optional[Union[Mapping[str, Any], Sequence[Mapping[str, Any]]]],
) -> Tuple[str, ...]:
    if not veg_results:
        return ()
    if isinstance(veg_results, Mapping):
        direction = veg_results.get("direction", "")
        suffix = f" ({direction})" if direction else ""
        return (
            "\n[M10.3 Vegetation Coverage Change]",
            f" - {veg_results['before']}% -> {veg_results['after']}% "
            f"(perubahan {veg_results['change']:+.2f} percentage points){suffix}",
        )
    return (
        "\n[M10.3 Vegetation Coverage Change]",
        *tuple(
            f" - {item['location_id']}: {item['before']}% -> {item['after']}% "
            f"({item['change']:+.2f} pp, {item['direction']})"
            for item in veg_results
        ),
    )


def _land_cover_lines(
    land_cover_results: Optional[Sequence[Mapping[str, Any]]],
) -> Tuple[str, ...]:
    if not land_cover_results:
        return ()
    changed = tuple(filter(lambda item: bool(item.get("changed")), land_cover_results))
    body = (
        tuple(
            f" - {item['location_id']}: {item['before']} -> {item['after']}"
            for item in changed
        )
        if changed
        else (" - Tidak ada perubahan kelas tutupan lahan.",)
    )
    return ("\n[M10.4 Land-Cover Changes]", *body)


def _tree_lines(
    tree_results: Optional[Sequence[Mapping[str, Any]]],
) -> Tuple[str, ...]:
    if not tree_results:
        return ()
    return (
        "\n[M10.5 Tree Count Changes]",
        *tuple(
            f" - {item['location_id']}: {item['before']} -> {item['after']} pohon "
            f"({item['change']:+d}, {item['direction']})"
            for item in tree_results
        ),
    )


def _magnitude_lines(
    magnitude_results: Optional[Sequence[Mapping[str, Any]]],
) -> Tuple[str, ...]:
    if not magnitude_results:
        return ()
    return (
        "\n[M10.6 Change Magnitude Analysis]",
        *tuple(
            f" - {item['location_id']}: magnitude {item['magnitude']:.2f} "
            f"({item['direction']}, kategori {item['level']})"
            for item in magnitude_results
        ),
    )


def _significant_lines(
    significant_results: Optional[Sequence[Mapping[str, Any]]],
) -> Tuple[str, ...]:
    if not significant_results:
        return ()
    sig_only = tuple(
        filter(lambda item: bool(item.get("significant")), significant_results)
    )
    body = (
        tuple(
            f" - {item['location_id']}: SIGNIFIKAN "
            f"(magnitude {item['magnitude']:.2f}, perubahan {item['change']:+.2f}, "
            f"kategori {item['level']})"
            for item in sig_only
        )
        if sig_only
        else (" - Tidak ada lokasi yang melewati threshold signifikansi.",)
    )
    return ("\n[M10.7 Significant Change Areas]", *body)


def format_analytical_report(
    land_cover_results: Optional[Sequence[Mapping[str, Any]]] = None,
    tree_results: Optional[Sequence[Mapping[str, Any]]] = None,
    veg_results: Optional[
        Union[Mapping[str, Any], Sequence[Mapping[str, Any]]]
    ] = None,
    magnitude_results: Optional[Sequence[Mapping[str, Any]]] = None,
    significant_results: Optional[Sequence[Mapping[str, Any]]] = None,
    period_label: Optional[str] = None,
) -> str:
    """
    Pure function (tanpa mutasi dan tanpa side-effect I/O):
    menyusun laporan teks hasil analisis M10.3–M10.7.
    """
    header = ("=== Hasil Analisis Perubahan Temporal (Module 10) ===",) + (
        (f"Periode: {period_label}",) if period_label else ()
    )
    sections = (
        _veg_lines(veg_results)
        + _land_cover_lines(land_cover_results)
        + _tree_lines(tree_results)
        + _magnitude_lines(magnitude_results)
        + _significant_lines(significant_results)
    )
    if not sections:
        sections = ("\n[Status] Tidak ada data lokasi yang tersedia untuk dianalisis.",)
    return "\n".join(header + sections)


def _extract_chart_item(item: Mapping[str, Any]) -> Dict[str, Any]:
    raw_value = item.get("magnitude")
    if raw_value is None:
        raw_value = item.get("change")
    if raw_value is None and "changed" in item:
        raw_value = 1 if item["changed"] else 0

    return {
        "location_id": item["location_id"],
        "before": item.get("before"),
        "after": item.get("after"),
        "change": item.get("change"),
        "value": raw_value if raw_value is not None else 0,
        "significant": bool(item.get("significant", item.get("changed", False))),
        "threshold": item.get("threshold"),
        "label": (
            item.get("level")
            or item.get("direction")
            or ("berubah" if item.get("changed") else "tetap")
        ),
    }


def build_visualization_data(
    before_image_path: str,
    after_image_path: str,
    analysis_results: Optional[Any] = None,
) -> Dict[str, Any]:
    """
    Pure function: menyusun struktur data visualisasi siap-render untuk
    Web UI Module 10, Leaflet.js (Modul 3), Dashboard (Modul 11), atau matplotlib.
    """
    is_valid_seq = isinstance(analysis_results, Sequence) and not isinstance(
        analysis_results, (str, bytes)
    )
    chart_series: List[Dict[str, Any]] = (
        [
            _extract_chart_item(item)
            for item in analysis_results
            if isinstance(item, Mapping) and "location_id" in item
        ]
        if is_valid_seq
        else []
    )

    return {
        "before_image_path": before_image_path,
        "after_image_path": after_image_path,
        "is_empty": len(chart_series) == 0,
        "chart_series": chart_series,
    }
