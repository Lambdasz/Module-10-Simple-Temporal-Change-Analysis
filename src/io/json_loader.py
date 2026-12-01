"""I/O Boundary: Loader JSON untuk kontrak Modul 1 & Modul 2 serta ekspor hasil."""

import json
from pathlib import Path
from typing import Any, Callable, Dict, Mapping, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MODULE1_PATH = PROJECT_ROOT / "data" / "module1_sessions.json"
DEFAULT_MODULE2_PATH = PROJECT_ROOT / "data" / "module2_plugin_results.json"


def load_json_file(path: Path) -> Dict[str, Any]:
    """Side-effect I/O: membaca berkas JSON dari disk."""
    return json.loads(Path(path).read_text(encoding="utf-8"))


def save_json_file(path: Path, payload: Mapping[str, Any]) -> Path:
    """Side-effect I/O: menyimpan payload JSON terformat ke disk."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return target


def create_json_session_provider(
    module1_json_path: Path = DEFAULT_MODULE1_PATH,
) -> Callable[[str], Dict[str, Any]]:
    """
    Factory I/O: membentuk `session_provider` (Modul 1) dari berkas JSON
    untuk disuntikkan ke pure pipeline `run_temporal_analysis`.
    """
    raw_doc = load_json_file(module1_json_path)
    sessions_db = raw_doc.get("sessions", raw_doc)

    def provider(session_id: str) -> Dict[str, Any]:
        if session_id not in sessions_db:
            raise KeyError(
                f"Session '{session_id}' tidak ditemukan pada data Modul 1"
            )
        return sessions_db[session_id]

    return provider


def create_json_plugin_executor(
    module2_json_path: Path = DEFAULT_MODULE2_PATH,
) -> Callable[[Dict[str, Any], Tuple[str, ...]], Dict[str, Any]]:
    """
    Factory I/O: membentuk `plugin_executor` (Modul 2) dari berkas JSON
    untuk disuntikkan ke pure pipeline `run_temporal_analysis`.
    """
    raw_doc = load_json_file(module2_json_path)
    results_db = raw_doc.get("plugin_results", raw_doc)

    def executor(
        session_payload: Mapping[str, Any],
        plugins: Tuple[str, ...],
    ) -> Dict[str, Any]:
        sid = session_payload["session_id"]
        if sid not in results_db:
            raise KeyError(
                f"Hasil plugin Modul 2 untuk session '{sid}' tidak ditemukan"
            )
        return results_db[sid]

    return executor
