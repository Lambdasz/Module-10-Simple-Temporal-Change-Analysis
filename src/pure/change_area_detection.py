"""M10.7 - Change Area Detection (100% Pure, Zero Mutation)."""

from typing import Any, Callable, Dict, List, Mapping, Sequence

from .change_magnitude import calculate_change_magnitude


def detect_significant_change_areas(
    before_values: Mapping[str, float],
    after_values: Mapping[str, float],
    threshold: float = 10.0,
) -> List[Dict[str, Any]]:
    """
    Mengidentifikasi lokasi yang mengalami perubahan signifikan
    berdasarkan hasil analisis magnitude (M10.6).
    """
    if not isinstance(threshold, (int, float)) or isinstance(threshold, bool):
        raise TypeError("threshold harus berupa angka")

    if threshold < 0:
        raise ValueError("threshold tidak boleh negatif")

    magnitude_results = calculate_change_magnitude(before_values, after_values)

    return [
        {
            **item,
            "threshold": float(threshold),
            "significant": item["magnitude"] >= threshold,
        }
        for item in magnitude_results
    ]


def filter_areas_by_predicate(
    results: Sequence[Mapping[str, Any]],
    predicate: Callable[[Mapping[str, Any]], bool],
) -> List[Dict[str, Any]]:
    """Higher-order function untuk menyaring area perubahan berdasarkan predikat."""
    if not isinstance(results, list):
        raise TypeError("results harus berupa list")
    return list(filter(predicate, results))


def get_significant_areas(
    results: Sequence[Mapping[str, Any]],
) -> List[Dict[str, Any]]:
    """Mengambil daftar lokasi yang terdeteksi mengalami perubahan signifikan."""
    return filter_areas_by_predicate(
        results, lambda item: bool(item.get("significant"))
    )
