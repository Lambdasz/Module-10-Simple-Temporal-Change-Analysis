"""M10.5 - Tree Count Change (100% Pure, Zero Mutation)."""

from functools import reduce
from typing import Any, Dict, List, Mapping, Sequence


def _validate_tree_count(count: Any) -> int:
    if not isinstance(count, int) or isinstance(count, bool):
        raise TypeError("Jumlah pohon harus berupa bilangan bulat")
    if count < 0:
        raise ValueError("Jumlah pohon tidak boleh negatif")
    return count


def calculate_tree_count_change(
    before_counts: Mapping[str, int],
    after_counts: Mapping[str, int],
) -> List[Dict[str, Any]]:
    """Membandingkan jumlah pohon pada dua periode secara murni."""
    if not isinstance(before_counts, dict):
        raise TypeError("before_counts harus berupa dictionary")

    if not isinstance(after_counts, dict):
        raise TypeError("after_counts harus berupa dictionary")

    if set(before_counts) != set(after_counts):
        raise ValueError("Lokasi pada kedua periode harus sama")

    def build_entry(location_id: str) -> Dict[str, Any]:
        b_val = _validate_tree_count(before_counts[location_id])
        a_val = _validate_tree_count(after_counts[location_id])
        return {
            "location_id": location_id,
            "before": b_val,
            "after": a_val,
            "change": a_val - b_val,
            "direction": (
                "bertambah"
                if a_val > b_val
                else "berkurang"
                if a_val < b_val
                else "tetap"
            ),
        }

    return list(map(build_entry, sorted(before_counts)))


def summarize_tree_count_changes(
    results: Sequence[Mapping[str, Any]],
) -> Dict[str, Any]:
    """Menghitung ringkasan total perubahan jumlah pohon menggunakan reduce."""
    initial = {
        "total_before": 0,
        "total_after": 0,
        "net_change": 0,
        "increased_areas": 0,
        "decreased_areas": 0,
        "unchanged_areas": 0,
    }
    return reduce(
        lambda acc, item: {
            "total_before": acc["total_before"] + item["before"],
            "total_after": acc["total_after"] + item["after"],
            "net_change": acc["net_change"] + item["change"],
            "increased_areas": acc["increased_areas"]
            + (1 if item["direction"] == "bertambah" else 0),
            "decreased_areas": acc["decreased_areas"]
            + (1 if item["direction"] == "berkurang" else 0),
            "unchanged_areas": acc["unchanged_areas"]
            + (1 if item["direction"] == "tetap" else 0),
        },
        results,
        initial,
    )
