"""M10.4 - Land-Cover Change (100% Pure, Zero Mutation)."""

from functools import reduce
from typing import Any, Dict, List, Mapping, Sequence


def _validate_label(label: Any) -> str:
    if not isinstance(label, str) or not label.strip():
        raise TypeError("Kelas tutupan lahan harus berupa string non-kosong")
    return label.strip()


def identify_land_cover_changes(
    before_classes: Mapping[str, str],
    after_classes: Mapping[str, str],
) -> List[Dict[str, Any]]:
    """Bandingkan kelas tutupan lahan dari dua periode secara murni."""
    if not isinstance(before_classes, dict):
        raise TypeError("before_classes harus berupa dictionary")

    if not isinstance(after_classes, dict):
        raise TypeError("after_classes harus berupa dictionary")

    if set(before_classes) != set(after_classes):
        raise ValueError("Lokasi pada kedua periode harus sama")

    def build_entry(location_id: str) -> Dict[str, Any]:
        before_lbl = _validate_label(before_classes[location_id])
        after_lbl = _validate_label(after_classes[location_id])
        return {
            "location_id": location_id,
            "before": before_lbl,
            "after": after_lbl,
            "changed": before_lbl != after_lbl,
        }

    return list(map(build_entry, sorted(before_classes)))


def get_changed_areas(results: Sequence[Mapping[str, Any]]) -> List[Dict[str, Any]]:
    """Mengambil lokasi yang mengalami perubahan tutupan lahan."""
    if not isinstance(results, list):
        raise TypeError("results harus berupa list")
    return list(filter(lambda item: bool(item.get("changed")), results))


def summarize_land_cover_transitions(
    results: Sequence[Mapping[str, Any]],
) -> Dict[str, Any]:
    """Menghitung ringkasan transisi kelas tutupan lahan menggunakan reduce."""
    changed = tuple(filter(lambda item: bool(item.get("changed")), results))
    transitions = reduce(
        lambda acc, item: {
            **acc,
            f"{item['before']} -> {item['after']}": acc.get(
                f"{item['before']} -> {item['after']}", 0
            )
            + 1,
        },
        changed,
        {},
    )
    return {
        "total_locations": len(results),
        "changed_count": len(changed),
        "unchanged_count": len(results) - len(changed),
        "transitions": transitions,
    }
