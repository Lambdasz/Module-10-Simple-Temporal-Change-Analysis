"""
I/O Boundary: HTTP Server lokal (Python 3.12 stdlib) untuk Page Khusus Module 10.

Otomatis terhubung secara READ-ONLY ke data nyata di `Aerial-Analytics-Platform-main/map_storage/`
(7 citra drone orthomosaic Balikpapan + spatial_results nyata dari Modul 1/2/3),
dan mendukung fallback ke `data/` atau koneksi langsung ke SQLite DB aplikasi Tauri (`--db`).
"""

import json
import mimetypes
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional, Tuple
from urllib.parse import urlparse

from ..pure.fp_utils import safe_call
from ..pure.temporal_pipeline import (
    analyze_temporal_from_raw_payloads,
    safe_run_temporal_analysis,
)
from .json_loader import (
    DEFAULT_MODULE1_PATH,
    DEFAULT_MODULE2_PATH,
    PROJECT_ROOT,
    create_json_plugin_executor,
    create_json_session_provider,
    load_json_file,
)
from .platform_connector import (
    create_platform_plugin_executor,
    create_platform_session_provider,
    create_sqlite_plugin_executor,
    create_sqlite_session_provider,
    detect_platform_root,
    discover_platform_sessions,
    load_platform_spatial_results,
)

UI_DIR = PROJECT_ROOT / "src" / "ui"
DATA_DIR = PROJECT_ROOT / "data"


def _resolve_providers(
    platform_root: Optional[Path] = None,
    db_path: Optional[Path] = None,
    module1_path: Path = DEFAULT_MODULE1_PATH,
    module2_path: Path = DEFAULT_MODULE2_PATH,
    use_live_platform: bool = True,
):
    if db_path is not None:
        return (
            "live_sqlite_db",
            create_sqlite_session_provider(db_path),
            create_sqlite_plugin_executor(db_path),
        )
    resolved_root = platform_root or (detect_platform_root() if use_live_platform else None)
    if resolved_root is not None:
        return (
            "live_platform_map_storage",
            create_platform_session_provider(resolved_root),
            create_platform_plugin_executor(resolved_root),
        )
    return (
        "local_json_contracts",
        create_json_session_provider(module1_path),
        create_json_plugin_executor(module2_path),
    )


def handle_analyze_request(
    body: Dict[str, Any],
    module1_path: Path = DEFAULT_MODULE1_PATH,
    module2_path: Path = DEFAULT_MODULE2_PATH,
    platform_root: Optional[Path] = None,
    db_path: Optional[Path] = None,
    use_live_platform: bool = True,
) -> Tuple[int, Dict[str, Any]]:
    """Memproses request analisis dari UI menggunakan pure functions & Result monad."""
    try:
        threshold = float(body.get("threshold", 10.0))
    except (TypeError, ValueError):
        return (
            HTTPStatus.BAD_REQUEST,
            {
                "ok": False,
                "data": None,
                "error": {
                    "code": "INVALID_THRESHOLD",
                    "message": "threshold harus berupa angka valid",
                },
            },
        )

    magnitude_source = body.get("magnitude_source", "vegetation_coverage")
    preserve_order = bool(body.get("preserve_order", False))

    if "custom_payload" in body and body["custom_payload"] is not None:
        cp = body["custom_payload"]
        res = safe_call(
            analyze_temporal_from_raw_payloads,
            cp.get("before_session"),
            cp.get("after_session"),
            cp.get("before_plugin_result"),
            cp.get("after_plugin_result"),
            threshold=threshold,
            magnitude_source=magnitude_source,
            auto_order=not preserve_order,
            error_code="CUSTOM_PAYLOAD_ERROR",
        )
        status = HTTPStatus.OK if res.is_ok else HTTPStatus.UNPROCESSABLE_ENTITY
        return status, res.to_dict()

    session_ids = body.get("session_ids")
    if not isinstance(session_ids, list):
        return (
            HTTPStatus.BAD_REQUEST,
            {
                "ok": False,
                "data": None,
                "error": {
                    "code": "INVALID_SESSION_IDS",
                    "message": "session_ids wajib berupa array berisi minimal 2 ID sesi",
                },
            },
        )

    data_source, provider, executor = _resolve_providers(
        platform_root=platform_root,
        db_path=db_path,
        module1_path=module1_path,
        module2_path=module2_path,
        use_live_platform=use_live_platform,
    )

    result = safe_run_temporal_analysis(
        selected_session_ids=session_ids,
        session_provider=provider,
        plugin_executor=executor,
        threshold=threshold,
        magnitude_source=magnitude_source,
        preserve_order=preserve_order,
    )
    status = HTTPStatus.OK if result.is_ok else HTTPStatus.UNPROCESSABLE_ENTITY
    payload = result.to_dict()
    payload["data_source"] = data_source
    return status, payload


def create_server(
    host: str = "127.0.0.1",
    port: int = 8010,
    module1_path: Path = DEFAULT_MODULE1_PATH,
    module2_path: Path = DEFAULT_MODULE2_PATH,
    platform_root: Optional[Path] = None,
    db_path: Optional[Path] = None,
    use_live_platform: bool = True,
) -> ThreadingHTTPServer:
    """Membentuk instance ThreadingHTTPServer untuk UI & API Module 10."""
    resolved_platform = platform_root or (detect_platform_root() if use_live_platform else None)
    platform_media_root = (
        (resolved_platform / "map_storage").resolve()
        if resolved_platform is not None
        else None
    )

    class Module10Handler(BaseHTTPRequestHandler):
        def _send_json(self, status: int, payload: Dict[str, Any]) -> None:
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def _send_file(self, file_path: Path, allowed_roots: Tuple[Path, ...]) -> None:
            resolved = file_path.resolve()
            if not any(
                str(resolved).startswith(str(root)) for root in allowed_roots
            ) or not resolved.is_file():
                self._send_json(
                    HTTPStatus.NOT_FOUND,
                    {"ok": False, "error": {"code": "NOT_FOUND", "message": "File tidak ditemukan"}},
                )
                return

            content = resolved.read_bytes()
            mime, _ = mimetypes.guess_type(str(resolved))
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", mime or "application/octet-stream")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)

        def do_GET(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            path = parsed.path

            if path in ("/", "/index.html"):
                self._send_file(UI_DIR / "index.html", (UI_DIR.resolve(),))
                return

            if path.startswith("/data/"):
                rel = path[len("/data/") :]
                self._send_file(DATA_DIR / rel, (DATA_DIR.resolve(),))
                return

            if path.startswith("/platform-media/") and platform_media_root is not None:
                rel = path[len("/platform-media/") :]
                self._send_file(platform_media_root / rel, (platform_media_root,))
                return

            if path == "/api/sessions":
                if resolved_platform is not None and db_path is None:
                    sessions_db = discover_platform_sessions(resolved_platform)
                    spatial_layers = load_platform_spatial_results(resolved_platform)
                    sessions = [
                        {
                            "session_id": sid,
                            "name": s.get("name", sid),
                            "acquisition_date": s.get("acquisition_date"),
                            "captured_at": s.get("dateStart"),
                            "image_path": s["images"][0]["filePath"],
                            "metadata": s.get("metadata", {}),
                        }
                        for sid, s in sessions_db.items()
                    ]
                    self._send_json(
                        HTTPStatus.OK,
                        {
                            "ok": True,
                            "data_source": "live_platform_map_storage",
                            "platform_connected": True,
                            "project_name": "Aerial Analytics Platform — Balikpapan (Live Read-Only)",
                            "sessions": sessions,
                            "platform_spatial_layers": [
                                {
                                    "layer_id": lid,
                                    "layer_name": doc.get("layer_name"),
                                    "type": (doc.get("display_preference") or {}).get("type"),
                                    "feature_count": len(doc.get("spatial_results", [])),
                                    "updated_at": doc.get("updated_at"),
                                }
                                for lid, doc in spatial_layers.items()
                            ],
                        },
                    )
                    return

                m1 = load_json_file(module1_path)
                sessions = [
                    {
                        "session_id": sid,
                        "name": s.get("name", sid),
                        "acquisition_date": s.get("acquisition_date")
                        or str(s.get("dateStart", ""))[:10],
                        "captured_at": s.get("dateStart"),
                        "image_path": (
                            s["images"][0].get("filePath")
                            or s["images"][0].get("image_path")
                        )
                        if s.get("images")
                        else (s.get("filePath") or s.get("image_path")),
                        "metadata": s.get("metadata", {}),
                    }
                    for sid, s in m1.get("sessions", {}).items()
                ]
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "ok": True,
                        "data_source": "local_json_contracts",
                        "platform_connected": False,
                        "project_name": m1.get("project_name", "LAMBDAZ"),
                        "sessions": sessions,
                        "platform_spatial_layers": [],
                    },
                )
                return

            if path == "/api/raw-contracts":
                if resolved_platform is not None and db_path is None:
                    self._send_json(
                        HTTPStatus.OK,
                        {
                            "ok": True,
                            "data_source": "live_platform_map_storage (READ-ONLY)",
                            "module_1_map_storage_sessions": discover_platform_sessions(
                                resolved_platform
                            ),
                            "module_3_plugin_spatial_results": load_platform_spatial_results(
                                resolved_platform
                            ),
                        },
                    )
                    return

                self._send_json(
                    HTTPStatus.OK,
                    {
                        "ok": True,
                        "data_source": "local_json_contracts",
                        "module_1": load_json_file(module1_path),
                        "module_2": load_json_file(module2_path),
                    },
                )
                return

            self._send_json(
                HTTPStatus.NOT_FOUND,
                {"ok": False, "error": {"code": "NOT_FOUND", "message": f"Endpoint {path} tidak tersedia"}},
            )

        def do_POST(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            if parsed.path != "/api/analyze":
                self._send_json(
                    HTTPStatus.NOT_FOUND,
                    {"ok": False, "error": {"code": "NOT_FOUND", "message": "Endpoint tidak ditemukan"}},
                )
                return

            try:
                content_length = int(self.headers.get("Content-Length", "0"))
                raw_body = self.rfile.read(content_length).decode("utf-8")
                body = json.loads(raw_body) if raw_body.strip() else {}
            except (ValueError, json.JSONDecodeError) as exc:
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    {
                        "ok": False,
                        "data": None,
                        "error": {
                            "code": "INVALID_JSON",
                            "message": f"Payload JSON tidak valid: {exc}",
                        },
                    },
                )
                return

            status, response = handle_analyze_request(
                body,
                module1_path=module1_path,
                module2_path=module2_path,
                platform_root=resolved_platform,
                db_path=db_path,
                use_live_platform=use_live_platform,
            )
            self._send_json(status, response)

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

    return ThreadingHTTPServer((host, port), Module10Handler)


def serve_ui(
    host: str = "127.0.0.1",
    port: int = 8010,
    db_path: Optional[Path] = None,
    use_live_platform: bool = True,
) -> None:
    """Menjalankan server UI interaktif Module 10."""
    platform_root = detect_platform_root() if (use_live_platform and db_path is None) else None
    server = create_server(
        host=host,
        port=port,
        platform_root=platform_root,
        db_path=db_path,
        use_live_platform=use_live_platform,
    )
    url = f"http://{host}:{port}"
    mode_label = (
        f"SQLite DB Read-Only ({db_path})"
        if db_path
        else (
            f"LIVE Aerial-Analytics-Platform/map_storage Read-Only ({platform_root})"
            if platform_root
            else "Local JSON Contracts (data/)"
        )
    )
    print(f"=== Module 10 Interactive UI berjalan di {url} ===")
    print(f"Sumber data aktif: {mode_label}")
    print("Tekan Ctrl+C untuk menghentikan server.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer dihentikan.")
    finally:
        server.server_close()


if __name__ == "__main__":
    serve_ui()
