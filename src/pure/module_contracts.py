"""
Kontrak Integrasi Antar-Modul (100% Pure, Zero Mutation).

Diselaraskan 100% dengan schema asli `Aerial-Analytics-Platform`:
- Input Modul 1.4 (`models/session.rs` & `module_10/observations.rs`):
  `Session` + `Image` (`id`, `sessionId`, `filePath`, `capturedAt`, `locationLat`,
  `locationLon`, `gpsAltitudeM`, `width`, `height`, `analysisReady`), termasuk
  pelaporan citra yang dilewati (`skipped`: `missing_capture_time` | `not_analysis_ready`).
- Input Modul 2 (`plugin_manager/result_store.rs` & `models.rs`):
  `ImagePluginResult` / `StandardJobResultDto` (`pluginId`, `metrics` dengan key
  `coverage_percentage` [M5], `vegetation_coverage_pct` [M6], `land_cover` [M8],
  `tree_count` [M7], serta `artifacts` seperti `vegetation_mask` / `mask_image`).
- Output Modul 3.4 (`module_10/functions.rs` — `get_change_area_result`):
  `SpatialResultPayload` (`layer_id`, `layer_name`, `display_preference`, `spatial_results`).
- Output Modul 11.5 (`module_10/functions.rs` & `module_11/dashboard.rs`):
  `TemporalChangeResult` (`vegetation_coverage_change: {before, after, delta}`,
  `land_cover_transition`, `tree_count_delta`) + `ComparisonRecord`.
"""

from dataclasses import dataclass
from functools import reduce
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from .fp_utils import freeze_mapping
from .multi_date import parse_iso_date


DEFAULT_PLUGINS: Tuple[str, ...] = (
    "vegetation-coverage-analytics",  # Plugin M5
    "rgb-land-cover-classification",  # Plugin M8
    "tree-detection-counting",        # Plugin M7
)


@dataclass(frozen=True)
class SkippedImage:
    """Citra Modul 1.4 yang dilewati (selaras dengan `observations.rs`)."""

    image_id: str
    file_path: str
    reason: str  # "missing_capture_time" | "not_analysis_ready"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "imageId": self.image_id,
            "filePath": self.file_path,
            "reason": self.reason,
        }


@dataclass(frozen=True)
class SessionImage:
    """Representasi immutable satu observasi citra dari Modul 1.4 (`Image`)."""

    image_path: str
    acquisition_date: str
    image_id: str = ""
    captured_at: str = ""
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    altitude_m: Optional[float] = None
    width: Optional[int] = None
    height: Optional[int] = None
    metadata: Tuple[Tuple[str, Any], ...] = ()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "image_id": self.image_id,
            "imageId": self.image_id,
            "image_path": self.image_path,
            "filePath": self.image_path,
            "acquisition_date": self.acquisition_date,
            "capturedAt": self.captured_at or f"{self.acquisition_date}T00:00:00",
            "latitude": self.latitude,
            "longitude": self.longitude,
            "altitudeM": self.altitude_m,
            "width": self.width,
            "height": self.height,
            "metadata": dict(self.metadata),
        }


@dataclass(frozen=True)
class Module1Session:
    """Representasi immutable satu session dari Modul 1.4 (`Session` + `Image[]`)."""

    session_id: str
    acquisition_date: str
    images: Tuple[SessionImage, ...]
    project_id: Optional[str] = None
    name: Optional[str] = None
    skipped: Tuple[SkippedImage, ...] = ()
    metadata: Tuple[Tuple[str, Any], ...] = ()

    @property
    def primary_image_path(self) -> str:
        return self.images[0].image_path

    @property
    def primary_image_id(self) -> str:
        return self.images[0].image_id

    def to_dict(self) -> Dict[str, Any]:
        return {
            "session_id": self.session_id,
            "id": self.session_id,
            "projectId": self.project_id,
            "name": self.name or self.session_id,
            "acquisition_date": self.acquisition_date,
            "image_path": self.primary_image_path,
            "images": [img.to_dict() for img in self.images],
            "skipped": [s.to_dict() for s in self.skipped],
            "metadata": dict(self.metadata),
        }


@dataclass(frozen=True)
class PluginSessionResult:
    """Representasi immutable hasil eksekusi plugin Modul 2 untuk satu session."""

    session_id: str
    acquisition_date: str
    vegetation_coverage: Tuple[Tuple[str, float], ...]
    land_cover: Tuple[Tuple[str, str], ...]
    tree_count: Tuple[Tuple[str, int], ...]
    observation_values: Tuple[Tuple[str, float], ...]
    coverage_source: str = "plugin:unknown"
    artifacts: Tuple[Tuple[str, Any], ...] = ()
    spatial_metadata: Tuple[Tuple[str, Any], ...] = ()
    extra_plugins: Tuple[Tuple[str, Any], ...] = ()

    def vegetation_dict(self) -> Dict[str, float]:
        return dict(self.vegetation_coverage)

    def land_cover_dict(self) -> Dict[str, str]:
        return dict(self.land_cover)

    def tree_count_dict(self) -> Dict[str, int]:
        return dict(self.tree_count)

    def observation_dict(self) -> Dict[str, float]:
        return dict(self.observation_values)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "session_id": self.session_id,
            "acquisition_date": self.acquisition_date,
            "coverage_source": self.coverage_source,
            "vegetation_coverage": self.vegetation_dict(),
            "land_cover": self.land_cover_dict(),
            "tree_count": self.tree_count_dict(),
            "observation_values": self.observation_dict(),
            "artifacts": dict(self.artifacts),
            "spatial_metadata": dict(self.spatial_metadata),
            "extra_plugins": dict(self.extra_plugins),
        }


def _pick_first_present(
    mapping: Mapping[str, Any],
    keys: Sequence[str],
) -> Any:
    matches = tuple(
        mapping[k] for k in keys if k in mapping and mapping[k] is not None
    )
    return matches[0] if matches else None


def _extract_iso_date_only(raw_dt: Any) -> Optional[str]:
    """Ekstrak YYYY-MM-DD dari ISO date atau EXIF NaiveDateTime (YYYY-MM-DDTHH:MM:SS)."""
    if not isinstance(raw_dt, str) or not raw_dt.strip():
        return None
    date_part = raw_dt.strip()[:10]
    return parse_iso_date(date_part).isoformat()


def _validate_numeric_entry(
    loc_id: Any,
    val: Any,
    field_name: str,
    integer_only: bool,
) -> Tuple[str, Any]:
    if not isinstance(val, (int, float)) or isinstance(val, bool):
        raise TypeError(f"Nilai {field_name} pada '{loc_id}' harus berupa angka")
    if integer_only and not isinstance(val, int):
        raise TypeError(
            f"Nilai {field_name} pada '{loc_id}' harus berupa bilangan bulat"
        )
    return (str(loc_id), int(val) if integer_only else float(val))


def _normalize_numeric_map(
    raw_value: Any,
    field_name: str,
    integer_only: bool = False,
) -> Tuple[Tuple[str, Any], ...]:
    if raw_value is None:
        return ()

    if isinstance(raw_value, (int, float)) and not isinstance(raw_value, bool):
        if integer_only and not isinstance(raw_value, int):
            raise TypeError(f"{field_name} harus berupa bilangan bulat")
        return (("default", int(raw_value) if integer_only else float(raw_value)),)

    if isinstance(raw_value, Mapping):
        return tuple(
            _validate_numeric_entry(loc_id, val, field_name, integer_only)
            for loc_id, val in sorted(raw_value.items(), key=lambda kv: str(kv[0]))
        )

    raise TypeError(
        f"{field_name} dari Modul 2 harus berupa dict {{location_id: nilai}} atau angka"
    )


def _validate_string_entry(
    loc_id: Any,
    val: Any,
    field_name: str,
) -> Tuple[str, str]:
    if not isinstance(val, str) or not val.strip():
        raise TypeError(
            f"Nilai {field_name} pada '{loc_id}' harus berupa string non-kosong"
        )
    return (str(loc_id), val.strip())


def _normalize_string_map(
    raw_value: Any,
    field_name: str,
) -> Tuple[Tuple[str, str], ...]:
    if raw_value is None:
        return ()

    if isinstance(raw_value, str) and raw_value.strip():
        return (("default", raw_value.strip()),)

    if isinstance(raw_value, Mapping):
        return tuple(
            _validate_string_entry(loc_id, val, field_name)
            for loc_id, val in sorted(raw_value.items(), key=lambda kv: str(kv[0]))
        )

    raise TypeError(
        f"{field_name} dari Modul 2 harus berupa dict {{location_id: kelas}} atau string"
    )


# ==============================================================================
# 1. ADAPTER INPUT ASLI DARI MODUL 1.4 (Session + Image + SkippedImage)
# ==============================================================================


def _classify_module1_image(
    raw_img: Any,
    fallback_date: Optional[str],
    session_metadata: Mapping[str, Any],
    index: int,
) -> Tuple[Optional[SessionImage], Optional[SkippedImage]]:
    """
    Selaras dengan `observations::observation_from_image` di repo utama:
    - `analysisReady === false` -> SkippedImage(reason="not_analysis_ready")
    - Tidak ada `capturedAt`/`acquisition_date` -> SkippedImage(reason="missing_capture_time")
    """
    if isinstance(raw_img, str):
        img_dict: Dict[str, Any] = {"image_path": raw_img}
    elif isinstance(raw_img, Mapping):
        img_dict = dict(raw_img)
    else:
        raise TypeError("Item citra dari Modul 1.4 harus berupa str atau dictionary")

    path = _pick_first_present(img_dict, ("filePath", "file_path", "image_path", "path"))
    if not isinstance(path, str) or not path.strip():
        raise ValueError("Setiap citra dari Modul 1.4 wajib memiliki filePath/image_path")
    clean_path = path.strip()

    image_id = str(
        _pick_first_present(img_dict, ("id", "imageId", "image_id")) or f"img-{index + 1}"
    )

    analysis_ready = (
        img_dict["analysisReady"]
        if "analysisReady" in img_dict
        else img_dict.get("analysis_ready")
    )
    if analysis_ready is False:
        return None, SkippedImage(
            image_id=image_id, file_path=clean_path, reason="not_analysis_ready"
        )

    merged_meta = {**dict(session_metadata), **dict(img_dict.get("metadata") or {})}
    raw_captured = _pick_first_present(
        img_dict,
        ("capturedAt", "captured_at", "acquisition_date", "acquisitionDate", "date"),
    ) or merged_meta.get("acquisition_date") or fallback_date

    if raw_captured is None or (isinstance(raw_captured, str) and not raw_captured.strip()):
        return None, SkippedImage(
            image_id=image_id, file_path=clean_path, reason="missing_capture_time"
        )

    acq_date = _extract_iso_date_only(raw_captured)
    if not acq_date:
        return None, SkippedImage(
            image_id=image_id, file_path=clean_path, reason="missing_capture_time"
        )

    lat = _pick_first_present(img_dict, ("locationLat", "location_lat", "latitude"))
    lon = _pick_first_present(img_dict, ("locationLon", "location_lon", "longitude"))
    alt = _pick_first_present(img_dict, ("gpsAltitudeM", "gps_altitude_m", "altitudeM"))
    width = img_dict.get("width")
    height = img_dict.get("height")

    return (
        SessionImage(
            image_id=image_id,
            image_path=clean_path,
            acquisition_date=acq_date,
            captured_at=str(raw_captured).strip(),
            latitude=float(lat) if lat is not None else None,
            longitude=float(lon) if lon is not None else None,
            altitude_m=float(alt) if alt is not None else None,
            width=int(width) if width is not None else None,
            height=int(height) if height is not None else None,
            metadata=freeze_mapping(merged_meta),
        ),
        None,
    )


def normalize_module1_session(raw_session: Mapping[str, Any]) -> Module1Session:
    """
    Menormalisasi payload `Session` + `Image[]` dari Modul 1.4 menjadi `Module1Session` immutable.
    """
    if not isinstance(raw_session, Mapping):
        raise TypeError("Data session dari Modul 1 harus berupa dictionary/mapping")

    session_id = _pick_first_present(raw_session, ("session_id", "id", "sessionId"))
    if not isinstance(session_id, str) or not session_id.strip():
        raise ValueError("Data session dari Modul 1 wajib memiliki 'session_id' / 'id'")

    metadata = dict(raw_session.get("metadata") or {})
    raw_session_date = _pick_first_present(
        raw_session,
        ("acquisition_date", "date", "acquisitionDate", "dateStart", "date_start"),
    ) or metadata.get("acquisition_date")

    if "images" in raw_session and raw_session["images"] is not None:
        raw_images = raw_session["images"]
        if isinstance(raw_images, (str, bytes)) or not isinstance(raw_images, Iterable):
            raise TypeError("session['images'] harus berupa list/tuple")
        raw_list = tuple(raw_images)
    else:
        single_path = _pick_first_present(
            raw_session, ("filePath", "file_path", "image_path", "path", "imagePath")
        )
        if single_path is None:
            raise ValueError(
                "Payload session Modul 1 harus memiliki 'images' atau 'filePath'/'image_path'"
            )
        raw_list = (
            {
                "id": raw_session.get("imageId") or raw_session.get("image_id") or f"{session_id}-img-1",
                "filePath": single_path,
                "capturedAt": raw_session_date,
                "analysisReady": raw_session.get("analysisReady", True),
                "metadata": metadata,
            },
        )

    classified = tuple(
        _classify_module1_image(item, raw_session_date, metadata, idx)
        for idx, item in enumerate(raw_list)
    )
    usable = tuple(
        sorted(
            (img for img, _ in classified if img is not None),
            key=lambda img: (img.captured_at, img.image_id, img.image_path),
        )
    )
    skipped = tuple(
        sorted(
            (sk for _, sk in classified if sk is not None),
            key=lambda sk: sk.file_path,
        )
    )

    if not usable:
        raise ValueError(
            f"Session '{session_id}' dari Modul 1 tidak memiliki citra bertanggal yang siap dianalisis"
        )

    resolved_date = (
        _extract_iso_date_only(raw_session_date)
        if raw_session_date
        else usable[-1].acquisition_date
    )

    return Module1Session(
        session_id=session_id.strip(),
        project_id=_pick_first_present(raw_session, ("projectId", "project_id")),
        name=_pick_first_present(raw_session, ("name", "sessionName")),
        acquisition_date=resolved_date or usable[-1].acquisition_date,
        images=usable,
        skipped=skipped,
        metadata=freeze_mapping(metadata),
    )


def request_sessions_from_module1(
    session_ids: Sequence[str],
    session_provider: Callable[[str], Mapping[str, Any]],
) -> Tuple[Module1Session, ...]:
    """Higher-order function untuk meminta & mengurutkan data session dari Modul 1.4."""
    if not callable(session_provider):
        raise TypeError("session_provider (Modul 1) harus berupa callable/fungsi")
    if isinstance(session_ids, (str, bytes)) or not isinstance(session_ids, Sequence):
        raise TypeError("session_ids harus berupa list/tuple berisi ID sesi")
    if len(session_ids) < 2:
        raise ValueError("Analisis temporal memerlukan minimal 2 session_id")

    normalized_sessions = tuple(
        map(
            lambda sid: normalize_module1_session(session_provider(sid)),
            session_ids,
        )
    )
    return tuple(
        sorted(
            normalized_sessions,
            key=lambda s: (parse_iso_date(s.acquisition_date), s.session_id),
        )
    )


# ==============================================================================
# 2. ADAPTER INPUT ASLI DARI MODUL 2 (`plugin_image_result` / `StandardJobResultDto`)
# ==============================================================================


def _extract_from_plugin_runs(
    runs: Sequence[Mapping[str, Any]],
) -> Dict[str, Any]:
    """
    Menggabungkan daftar `ImagePluginResult` (persis tabel `plugin_image_result` Modul 2)
    menjadi satu dictionary terpadu tanpa mutasi, mengikuti urutan prioritas key
    di `module_10/commands.rs`:
      1. `coverage_percentage` (Plugin M5)
      2. `vegetation_coverage_pct` (Plugin M6)
      3. `land_cover` / `land_cover_classes` (Plugin M8)
      4. `tree_count` / `tree_counts` (Plugin M7)
    """
    initial: Dict[str, Any] = {
        "vegetation_coverage": None,
        "coverage_source": None,
        "land_cover": None,
        "tree_count": None,
        "artifacts": {},
    }

    def fold_run(acc: Dict[str, Any], run: Mapping[str, Any]) -> Dict[str, Any]:
        plugin_id = str(run.get("pluginId") or run.get("plugin_id") or "unknown")
        metrics = dict(run.get("metrics") or {})
        artifacts = dict(run.get("artifacts") or {})

        veg_val = _pick_first_present(
            metrics,
            (
                "vegetation_coverage_by_location",
                "vegetation_coverage",
                "coverage_percentage",
                "vegetation_coverage_pct",
            ),
        )
        lc_val = _pick_first_present(
            metrics, ("land_cover", "land_cover_classes", "land_cover_classification")
        )
        tree_val = _pick_first_present(
            metrics, ("tree_count", "tree_counts", "detected_trees")
        )

        next_veg = acc["vegetation_coverage"] if acc["vegetation_coverage"] is not None else veg_val
        next_src = (
            acc["coverage_source"]
            if acc["coverage_source"] is not None
            else (f"plugin:{plugin_id}" if veg_val is not None else None)
        )
        next_lc = acc["land_cover"] if acc["land_cover"] is not None else lc_val
        next_tree = acc["tree_count"] if acc["tree_count"] is not None else tree_val

        return {
            "vegetation_coverage": next_veg,
            "coverage_source": next_src,
            "land_cover": next_lc,
            "tree_count": next_tree,
            "artifacts": {**acc["artifacts"], **artifacts},
        }

    return reduce(fold_run, runs, initial)


def normalize_module2_session_result(
    raw_result: Mapping[str, Any],
    session: Module1Session,
) -> PluginSessionResult:
    """
    Menormalisasi hasil Modul 2 menjadi `PluginSessionResult` immutable.
    Mendukung 3 format kontrak:
    1. Format asli `plugin_image_result` (`plugin_results` / `pluginRuns`: list of `ImagePluginResult`)
    2. Format nested `plugins` / `results` (`{ M5/vegetation_coverage, M8/land_cover, M7/tree_count }`)
    3. Format flat langsung (`{ vegetation_coverage, land_cover, tree_count }`)
    """
    if not isinstance(raw_result, Mapping):
        raise TypeError("Hasil plugin dari Modul 2 harus berupa dictionary/mapping")

    plugin_runs = _pick_first_present(raw_result, ("pluginRuns", "plugin_runs"))
    if isinstance(plugin_runs, Sequence) and not isinstance(plugin_runs, (str, bytes)):
        extracted_runs = _extract_from_plugin_runs(plugin_runs)
        raw_veg = extracted_runs["vegetation_coverage"]
        raw_lc = extracted_runs["land_cover"]
        raw_trees = extracted_runs["tree_count"]
        raw_obs = raw_result.get("observation_values")
        coverage_source = extracted_runs["coverage_source"] or "plugin:module_02"
        artifacts_dict = extracted_runs["artifacts"]
        extra_dict: Dict[str, Any] = {}
    else:
        plugin_container = (
            raw_result.get("plugins") or raw_result.get("results") or raw_result
        )
        if not isinstance(plugin_container, Mapping):
            raise TypeError(
                "Container hasil plugin Modul 2 harus berupa dictionary/mapping"
            )

        raw_veg = _pick_first_present(
            plugin_container,
            (
                "vegetation_coverage",
                "vegetation",
                "vegetation_coverage_analytics",
                "coverage_percentage",
                "vegetation_coverage_pct",
                "module_5",
                "M5",
                "m5",
            ),
        )
        raw_lc = _pick_first_present(
            plugin_container,
            (
                "land_cover",
                "land_cover_classification",
                "land_cover_classes",
                "module_8",
                "M8",
                "m8",
            ),
        )
        raw_trees = _pick_first_present(
            plugin_container,
            ("tree_count", "tree_counts", "tree_detection", "module_7", "M7", "m7"),
        )
        raw_obs = _pick_first_present(
            plugin_container,
            ("observation_values", "magnitude_metric", "metric_values"),
        )
        coverage_source = str(
            raw_result.get("coverage_source")
            or ("plugin:vegetation-coverage-analytics" if raw_veg is not None else "none")
        )
        artifacts_dict = dict(raw_result.get("artifacts") or {})
        extra_dict = {}

    veg_tuple = _normalize_numeric_map(
        raw_veg, "vegetation_coverage", integer_only=False
    )
    lc_tuple = _normalize_string_map(raw_lc, "land_cover")
    tree_tuple = _normalize_numeric_map(raw_trees, "tree_count", integer_only=True)

    obs_tuple = (
        _normalize_numeric_map(raw_obs, "observation_values", integer_only=False)
        if raw_obs is not None
        else (
            veg_tuple
            if veg_tuple
            else tuple((k, float(v)) for k, v in tree_tuple)
        )
    )

    base_spatial = dict(raw_result.get("spatial_metadata") or {})
    spatial = {
        **base_spatial,
        **(
            {"geometries": raw_result["geometries"]}
            if "geometries" in raw_result
            else {}
        ),
        **({"bounds": raw_result["bounds"]} if "bounds" in raw_result else {}),
    }

    return PluginSessionResult(
        session_id=session.session_id,
        acquisition_date=session.acquisition_date,
        vegetation_coverage=veg_tuple,
        land_cover=lc_tuple,
        tree_count=tree_tuple,
        observation_values=obs_tuple,
        coverage_source=coverage_source,
        artifacts=freeze_mapping(artifacts_dict),
        spatial_metadata=freeze_mapping(spatial),
        extra_plugins=freeze_mapping(extra_dict),
    )


def execute_plugins_per_session(
    sessions: Iterable[Module1Session],
    plugin_executor: Callable[[Dict[str, Any], Tuple[str, ...]], Mapping[str, Any]],
    available_plugins: Sequence[str] = DEFAULT_PLUGINS,
) -> Tuple[PluginSessionResult, ...]:
    """Loop fungsional (`map`) per sesi ke Modul 2 sesuai blok EXECUTE PLUGIN."""
    if not callable(plugin_executor):
        raise TypeError("plugin_executor (Modul 2) harus berupa callable/fungsi")

    plugins_tuple = tuple(available_plugins)
    return tuple(
        map(
            lambda session: normalize_module2_session_result(
                plugin_executor(session.to_dict(), plugins_tuple),
                session,
            ),
            sessions,
        )
    )


# ==============================================================================
# 3. PEMBENTUK OUTPUT ASLI KE MODUL 3.4 (`SpatialResultPayload`) & MODUL 11.5
# ==============================================================================


def build_module3_layer_payload(
    before_after_info: Mapping[str, Any],
    vegetation_by_location: Sequence[Mapping[str, Any]],
    land_cover_results: Sequence[Mapping[str, Any]],
    tree_count_results: Sequence[Mapping[str, Any]],
    significant_area_results: Sequence[Mapping[str, Any]],
    before_spatial: Optional[Mapping[str, Any]] = None,
    after_spatial: Optional[Mapping[str, Any]] = None,
    before_session_id: str = "before",
    after_session_id: str = "after",
) -> Dict[str, Any]:
    """
    Membentuk payload `SpatialResultPayload` untuk **Module 10.7 → Module 3.4**
    (selaras dengan `get_change_area_result` di `src-tauri/src/modules/module_10/functions.rs`).
    """
    veg_map = {item["location_id"]: item for item in vegetation_by_location}
    lc_map = {item["location_id"]: item for item in land_cover_results}
    tree_map = {item["location_id"]: item for item in tree_count_results}
    sig_map = {item["location_id"]: item for item in significant_area_results}

    all_locations = sorted(
        set(veg_map) | set(lc_map) | set(tree_map) | set(sig_map)
    )
    geometries = {
        **dict((before_spatial or {}).get("geometries") or {}),
        **dict((after_spatial or {}).get("geometries") or {}),
    }

    layer_id = f"temporal_{before_session_id}_{after_session_id}"
    layer_name = (
        f"Perubahan {before_after_info['before']['acquisition_date']} "
        f"→ {before_after_info['after']['acquisition_date']}"
    )

    spatial_results: List[Dict[str, Any]] = [
        {
            "source": layer_id,
            "location_id": loc_id,
            "geometry": geometries.get(loc_id),
            "properties": {
                "location_id": loc_id,
                "change_type": (
                    "gain"
                    if ((sig_map.get(loc_id) or {}).get("change") or 0) > 0
                    else "loss"
                    if ((sig_map.get(loc_id) or {}).get("change") or 0) < 0
                    else "unchanged"
                ),
                "vegetation_change": veg_map.get(loc_id),
                "land_cover_change": lc_map.get(loc_id),
                "tree_count_change": tree_map.get(loc_id),
                "magnitude_and_significance": sig_map.get(loc_id),
                "is_significant": bool(
                    (sig_map.get(loc_id) or {}).get("significant", False)
                ),
            },
        }
        for loc_id in all_locations
    ]

    return {
        # Field kontrak resmi Module 10.7 -> Module 3.4 (`SpatialResultPayload`)
        "layer_id": layer_id,
        "layer_name": layer_name,
        "display_preference": {
            "type": "polygon",
            "color": "#FF0000",
            "icon": None,
        },
        "spatial_results": spatial_results,
        # Field pendukung visualisasi & kompatibilitas UI
        "layer_type": "temporal_change_diff",
        "period_label": before_after_info["period_label"],
        "days_between": before_after_info["days_between"],
        "is_empty": len(spatial_results) == 0,
        "before_layer": {
            "image_path": before_after_info["before"]["image_path"],
            "acquisition_date": before_after_info["before"]["acquisition_date"],
            "spatial_metadata": dict(before_spatial or {}),
        },
        "after_layer": {
            "image_path": before_after_info["after"]["image_path"],
            "acquisition_date": before_after_info["after"]["acquisition_date"],
            "spatial_metadata": dict(after_spatial or {}),
        },
        "diff_features": spatial_results,
        "significant_location_ids": [
            f["location_id"] for f in spatial_results if f["properties"]["is_significant"]
        ],
    }


def build_module11_summary_payload(
    before_after_info: Mapping[str, Any],
    vegetation_summary: Mapping[str, Any],
    land_cover_summary: Mapping[str, Any],
    tree_count_summary: Mapping[str, Any],
    magnitude_summary: Mapping[str, Any],
    significant_areas: Sequence[Mapping[str, Any]],
    before_session: Optional[Module1Session] = None,
    after_session: Optional[Module1Session] = None,
    before_coverage_source: str = "plugin:vegetation-coverage-analytics",
    after_coverage_source: str = "plugin:vegetation-coverage-analytics",
) -> Dict[str, Any]:
    """
    Membentuk payload untuk **Module 10.8 → Module 11.5** yang menyertakan:
    1. `temporal_change_result` (kontrak resmi `get_temporal_change_result` di `functions.rs`)
    2. `comparison_record` (kontrak resmi `ComparisonRecord` di `module_11/dashboard.rs`)
    3. Ringkasan lengkap M10.3–M10.7.
    """
    lc_transitions_snake = {
        key.replace(" -> ", "_to_"): count
        for key, count in dict(land_cover_summary.get("transitions") or {}).items()
    }
    avg_before = float(vegetation_summary.get("avg_before", 0.0))
    avg_after = float(vegetation_summary.get("avg_after", 0.0))
    avg_delta = float(vegetation_summary.get("avg_change", 0.0))
    avg_mag = round(abs(avg_delta), 2)
    mag_level = (
        "tinggi" if avg_mag >= 15.0 else "sedang" if avg_mag >= 5.0 else "rendah"
    )

    # Kontrak resmi Module 10.8 -> Module 11.5 (`TemporalChangeResult`)
    temporal_change_result = {
        "vegetation_coverage_change": {
            "before": avg_before,
            "after": avg_after,
            "delta": avg_delta,
        },
        "land_cover_transition": lc_transitions_snake,
        "tree_count_delta": int(tree_count_summary.get("net_change", 0)),
    }

    # Kontrak resmi `ComparisonRecord` (camelCase) dibaca oleh `module_11/dashboard.rs`
    comparison_record = {
        "projectId": before_session.project_id if before_session else None,
        "beforeSessionId": before_session.session_id if before_session else None,
        "afterSessionId": after_session.session_id if after_session else None,
        "beforeImageId": before_session.primary_image_id if before_session else None,
        "afterImageId": after_session.primary_image_id if after_session else None,
        "beforeDate": before_after_info["before"]["acquisition_date"],
        "afterDate": before_after_info["after"]["acquisition_date"],
        "intervalDays": before_after_info["days_between"],
        "metric": "vegetation_coverage_percent",
        "beforeValue": avg_before,
        "afterValue": avg_after,
        "delta": avg_delta,
        "magnitude": avg_mag,
        "magnitudeLevel": mag_level,
        "beforeCoverageSource": before_coverage_source,
        "afterCoverageSource": after_coverage_source,
    }

    return {
        "module": "Module 10: Simple Temporal Change Analysis",
        "temporal_change_result": temporal_change_result,
        "comparison_record": comparison_record,
        "period": {
            "before_date": before_after_info["before"]["acquisition_date"],
            "after_date": before_after_info["after"]["acquisition_date"],
            "days_between": before_after_info["days_between"],
            "period_label": before_after_info["period_label"],
        },
        "vegetation_summary": dict(vegetation_summary),
        "land_cover_summary": dict(land_cover_summary),
        "tree_count_summary": dict(tree_count_summary),
        "magnitude_summary": dict(magnitude_summary),
        "significant_change_summary": {
            "significant_count": len(significant_areas),
            "significant_locations": [
                item["location_id"] for item in significant_areas
            ],
        },
    }
