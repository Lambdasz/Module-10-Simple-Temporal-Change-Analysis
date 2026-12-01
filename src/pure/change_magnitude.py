"""M10.6 - Change Magnitude Analysis (100% Pure, Zero Mutation)."""

from functools import reduce
from typing import Any, Callable, Dict, List, Mapping, Sequence


def _validate_non_negative_number(val: Any, label: str = "Nilai pengamatan") -> float:
    if not isinstance(val, (int, float)) or isinstance(val, bool):
        raise TypeError(f"{label} harus berupa angka")
    if val < 0:
        raise ValueError(f"{label} tidak boleh negatif")
    return float(val)


def create_magnitude_classifier(
    medium_threshold: float = 5.0,
    high_threshold: float = 15.0,
) -> Callable[[float], str]:
    """Higher-order closure factory untuk mengklasifikasikan besaran perubahan."""
    if medium_threshold < 0 or high_threshold < medium_threshold:
        raise ValueError(
            "Threshold tidak valid: harus memenuhi 0 <= medium_threshold <= high_threshold"
        )

    def classifier(magnitude: float) -> str:
        val = _validate_non_negative_number(magnitude, "magnitude")
        if val >= high_threshold:
            return "tinggi"
        if val >= medium_threshold:
            return "sedang"
        return "rendah"

    return classifier


classify_change_magnitude = create_magnitude_classifier(
    medium_threshold=5.0,
    high_threshold=15.0,
)
classify_change_magnitude.__doc__ = (
    "Mengkategorikan tingkat besaran perubahan (magnitude)."
)


def calculate_change_magnitude(
    before_values: Mapping[str, float],
    after_values: Mapping[str, float],
    classifier: Callable[[float], str] = classify_change_magnitude,
) -> List[Dict[str, Any]]:
    """Menghitung besaran perubahan (magnitude) pada dua periode secara murni."""
    if not isinstance(before_values, dict):
        raise TypeError("before_values harus berupa dictionary")

    if not isinstance(after_values, dict):
        raise TypeError("after_values harus berupa dictionary")

    if set(before_values) != set(after_values):
        raise ValueError("Lokasi pada kedua periode harus sama")

    def build_entry(location_id: str) -> Dict[str, Any]:
        b_val = _validate_non_negative_number(before_values[location_id])
        a_val = _validate_non_negative_number(after_values[location_id])
        diff = a_val - b_val
        mag = abs(diff)
        return {
            "location_id": location_id,
            "before": before_values[location_id],
            "after": after_values[location_id],
            "change": round(diff, 2),
            "magnitude": round(mag, 2),
            "direction": (
                "meningkat"
                if a_val > b_val
                else "menurun"
                if a_val < b_val
                else "tetap"
            ),
            "level": classifier(mag),
        }

    return list(map(build_entry, sorted(before_values)))


def summarize_magnitude_levels(
    results: Sequence[Mapping[str, Any]],
) -> Dict[str, Any]:
    """Menghitung distribusi kategori magnitude & rata-rata magnitude dengan reduce."""
    initial = {"tinggi": 0, "sedang": 0, "rendah": 0, "sum_magnitude": 0.0}
    totals = reduce(
        lambda acc, item: {
            **acc,
            item["level"]: acc.get(item["level"], 0) + 1,
            "sum_magnitude": acc["sum_magnitude"] + item["magnitude"],
        },
        results,
        initial,
    )
    count = len(results)
    return {
        "total_locations": count,
        "tinggi": totals["tinggi"],
        "sedang": totals["sedang"],
        "rendah": totals["rendah"],
        "avg_magnitude": round(totals["sum_magnitude"] / count, 2) if count else 0.0,
    }
