"""M10.3 - Vegetation Coverage Change (100% Pure, Zero Mutation)."""

from functools import reduce
from typing import Any, Dict, List, Mapping, Sequence


def _validate_percentage(value: Any, label: str) -> float:
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        raise TypeError(f"{label} harus berupa angka (int/float)")
    if value < 0 or value > 100:
        raise ValueError(f"{label} harus berada dalam rentang 0 sampai 100")
    return float(value)


def _direction(before: float, after: float) -> str:
    if after > before:
        return "meningkat"
    if after < before:
        return "menurun"
    return "tetap"


def calculate_vegetation_change(
    before_coverage: float,
    after_coverage: float,
) -> Dict[str, Any]:
    """
    Menghitung perubahan persentase tutupan vegetasi antara dua periode (skalar).
    """
    before_val = _validate_percentage(before_coverage, "before_coverage")
    after_val = _validate_percentage(after_coverage, "after_coverage")
    change = round(after_val - before_val, 2)
    relative_pct = (
        round((change / before_val) * 100, 2) if before_val > 0 else None
    )

    return {
        "before": before_val,
        "after": after_val,
        "change": change,
        "direction": _direction(before_val, after_val),
        "relative_change_pct": relative_pct,
    }


def calculate_vegetation_coverage_by_location(
    before_coverages: Mapping[str, float],
    after_coverages: Mapping[str, float],
) -> List[Dict[str, Any]]:
    """
    Menghitung perubahan tutupan vegetasi per lokasi ({location_id: persentase})
    dari hasil Plugin M5 (Vegetation Coverage Analytics) melalui Modul 2.
    """
    if not isinstance(before_coverages, Mapping):
        raise TypeError("before_coverages harus berupa dictionary")
    if not isinstance(after_coverages, Mapping):
        raise TypeError("after_coverages harus berupa dictionary")
    if set(before_coverages) != set(after_coverages):
        raise ValueError("Lokasi pada kedua periode harus sama")

    return [
        {
            "location_id": location_id,
            **calculate_vegetation_change(
                before_coverages[location_id],
                after_coverages[location_id],
            ),
        }
        for location_id in sorted(before_coverages)
    ]


def summarize_vegetation_changes(
    results: Sequence[Mapping[str, Any]],
) -> Dict[str, Any]:
    """Menghitung ringkasan agregat perubahan vegetasi menggunakan reduce."""
    if not isinstance(results, Sequence) or isinstance(results, (str, bytes)):
        raise TypeError("results harus berupa list/sequence")

    if not results:
        return {
            "total_locations": 0,
            "avg_before": 0.0,
            "avg_after": 0.0,
            "avg_change": 0.0,
            "increased_count": 0,
            "decreased_count": 0,
            "unchanged_count": 0,
        }

    initial = {
        "sum_before": 0.0,
        "sum_after": 0.0,
        "sum_change": 0.0,
        "increased_count": 0,
        "decreased_count": 0,
        "unchanged_count": 0,
    }

    totals = reduce(
        lambda acc, item: {
            "sum_before": acc["sum_before"] + item["before"],
            "sum_after": acc["sum_after"] + item["after"],
            "sum_change": acc["sum_change"] + item["change"],
            "increased_count": acc["increased_count"]
            + (1 if item["direction"] == "meningkat" else 0),
            "decreased_count": acc["decreased_count"]
            + (1 if item["direction"] == "menurun" else 0),
            "unchanged_count": acc["unchanged_count"]
            + (1 if item["direction"] == "tetap" else 0),
        },
        results,
        initial,
    )

    count = len(results)
    return {
        "total_locations": count,
        "avg_before": round(totals["sum_before"] / count, 2),
        "avg_after": round(totals["sum_after"] / count, 2),
        "avg_change": round(totals["sum_change"] / count, 2),
        "increased_count": totals["increased_count"],
        "decreased_count": totals["decreased_count"],
        "unchanged_count": totals["unchanged_count"],
    }
