"""M10.1 - Multi-Date Image Management (100% Pure, Zero Mutation)."""

from datetime import date
from itertools import groupby
from typing import Any, Dict, Iterable, List, Mapping, Tuple


def parse_iso_date(date_str: str) -> date:
    """Parse tanggal ISO (YYYY-MM-DD) secara murni dengan validasi ketat."""
    if not isinstance(date_str, str) or not date_str.strip():
        raise TypeError("acquisition_date harus berupa string ISO YYYY-MM-DD")
    try:
        return date.fromisoformat(date_str.strip())
    except ValueError as exc:
        raise ValueError(
            f"Format tanggal tidak valid: '{date_str}'. Gunakan YYYY-MM-DD"
        ) from exc


def validate_image_record(image: Mapping[str, Any]) -> Dict[str, Any]:
    """Validasi dan kembalikan salinan baru (tanpa memutasi input) dari satu record citra."""
    if not isinstance(image, Mapping):
        raise TypeError("Setiap item citra harus berupa dictionary/mapping")

    image_path = image.get("image_path")
    acquisition_date = image.get("acquisition_date")

    if not isinstance(image_path, str) or not image_path.strip():
        raise ValueError("image_path harus berupa string non-kosong")

    parsed_date = parse_iso_date(acquisition_date)

    return {
        **dict(image),
        "image_path": image_path.strip(),
        "acquisition_date": parsed_date.isoformat(),
    }


def sort_observations_by_date(
    images: Iterable[Mapping[str, Any]],
) -> Tuple[Dict[str, Any], ...]:
    """Urutkan daftar observasi citra secara kronologis tanpa memutasi input."""
    if isinstance(images, (str, bytes)) or not isinstance(images, Iterable):
        raise TypeError("images harus berupa koleksi (list/tuple) citra")

    validated = tuple(map(validate_image_record, images))
    return tuple(
        sorted(
            validated,
            key=lambda item: (item["acquisition_date"], item["image_path"]),
        )
    )


def manage_multi_date_images(
    images: Iterable[Mapping[str, Any]],
) -> Dict[str, List[str]]:
    """
    Mengelompokkan path citra udara berdasarkan tanggal akuisisi secara kronologis.

    Pure function: tidak memutasi koleksi input maupun dictionary di dalamnya.
    """
    ordered = sort_observations_by_date(images)
    return {
        acq_date: [item["image_path"] for item in group]
        for acq_date, group in groupby(
            ordered, key=lambda item: item["acquisition_date"]
        )
    }


def extract_session_images(
    session: Mapping[str, Any],
) -> Tuple[Dict[str, Any], ...]:
    """
    Mengekstrak daftar record citra standar dari payload session milik Modul 1.
    """
    if not isinstance(session, Mapping):
        raise TypeError("session harus berupa dictionary/mapping")

    session_id = session.get("session_id")
    default_date = session.get("acquisition_date")
    session_metadata = dict(session.get("metadata") or {})

    if "images" in session and session["images"] is not None:
        raw_images = session["images"]
        if isinstance(raw_images, (str, bytes)) or not isinstance(
            raw_images, Iterable
        ):
            raise TypeError("session['images'] harus berupa list/tuple")

        def enrich(img: Any) -> Dict[str, Any]:
            if isinstance(img, str):
                base = {"image_path": img}
            elif isinstance(img, Mapping):
                base = dict(img)
            else:
                raise TypeError("Item dalam session['images'] harus str atau dict")

            merged_meta = {**session_metadata, **dict(base.get("metadata") or {})}
            acq = (
                base.get("acquisition_date")
                or merged_meta.get("acquisition_date")
                or default_date
            )
            return validate_image_record(
                {
                    **base,
                    "session_id": base.get("session_id", session_id),
                    "acquisition_date": acq,
                    "metadata": merged_meta,
                }
            )

        return sort_observations_by_date(map(enrich, raw_images))

    if "image_path" in session:
        acq = default_date or session_metadata.get("acquisition_date")
        return (
            validate_image_record(
                {
                    "session_id": session_id,
                    "image_path": session["image_path"],
                    "acquisition_date": acq,
                    "metadata": session_metadata,
                }
            ),
        )

    raise ValueError("Payload session Modul 1 harus memiliki 'images' atau 'image_path'")
