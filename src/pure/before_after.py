"""M10.2 - Before-and-After Comparison (100% Pure, Zero Mutation)."""

from typing import Any, Dict, Iterable, Mapping, Tuple

from .multi_date import parse_iso_date, validate_image_record


def compare_before_after(
    before_image: Mapping[str, Any],
    after_image: Mapping[str, Any],
) -> Dict[str, Any]:
    """
    Membandingkan dua observasi citra (before dan after) secara murni.

    Mempertahankan key 'before' dan 'after' agar kompatibel dengan pemanggil lama,
    sekaligus menambahkan validasi urutan kronologis serta selisih hari.
    """
    valid_before = validate_image_record(before_image)
    valid_after = validate_image_record(after_image)

    before_date = parse_iso_date(valid_before["acquisition_date"])
    after_date = parse_iso_date(valid_after["acquisition_date"])

    if after_date < before_date:
        raise ValueError(
            "Tanggal citra 'after' tidak boleh lebih awal dari citra 'before' "
            f"({valid_after['acquisition_date']} < {valid_before['acquisition_date']})"
        )

    before_ts = str(valid_before.get("capturedAt") or valid_before.get("captured_at") or "")
    after_ts = str(valid_after.get("capturedAt") or valid_after.get("captured_at") or "")
    if before_date == after_date and before_ts and after_ts and after_ts < before_ts:
        raise ValueError(
            "Waktu pengambilan citra 'after' tidak boleh lebih awal dari citra 'before' "
            f"({after_ts} < {before_ts})"
        )

    days_between = (after_date - before_date).days

    return {
        "before": valid_before,
        "after": valid_after,
        "days_between": days_between,
        "period_label": f"{valid_before['acquisition_date']} -> {valid_after['acquisition_date']}",
    }


def select_before_after_sessions(
    sessions: Iterable[Mapping[str, Any]],
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """
    Menerima tepat 2 session dari Modul 1 lalu mengurutkannya secara kronologis
    menjadi pasangan (before_session, after_session) tanpa memutasi input.
    """
    if isinstance(sessions, (str, bytes)) or not isinstance(sessions, Iterable):
        raise TypeError("sessions harus berupa list/tuple berisi 2 session")

    session_list = tuple(dict(s) for s in sessions)
    if len(session_list) != 2:
        raise ValueError(
            f"Perbandingan before-and-after memerlukan tepat 2 sesi, diterima {len(session_list)}"
        )

    ordered = tuple(
        sorted(
            session_list,
            key=lambda s: parse_iso_date(s["acquisition_date"]),
        )
    )
    return ordered[0], ordered[1]
