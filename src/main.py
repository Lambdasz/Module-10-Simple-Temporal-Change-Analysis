"""
Entry Point CLI & UI Launcher untuk Module 10 (Simple Temporal Change Analysis).

Otomatis membaca data nyata secara READ-ONLY dari `Aerial-Analytics-Platform-main/map_storage/`
(7 citra orthomosaic Balikpapan + spatial_results nyata dari modul lain).

Cara pakai:
1. Jalankan Web UI interaktif (terintegrasi langsung dengan data nyata platform):
   python src/main.py --serve

2. Jalankan analisis CLI langsung pada data ortho nyata platform:
   python src/main.py

3. Sambungkan langsung ke database SQLite aplikasi Tauri (mode read-only):
   python src/main.py --serve --db path/ke/app.db

4. Mode JSON bridge (siap dipanggil dari Rust/Tauri):
   python src/main.py --input payload.json --output hasil.json
"""

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.io.json_loader import (  # noqa: E402
    DEFAULT_MODULE1_PATH,
    DEFAULT_MODULE2_PATH,
    create_json_plugin_executor,
    create_json_session_provider,
    load_json_file,
    save_json_file,
)
from src.io.platform_connector import (  # noqa: E402
    create_platform_plugin_executor,
    create_platform_session_provider,
    create_sqlite_plugin_executor,
    create_sqlite_session_provider,
    detect_platform_root,
    discover_platform_sessions,
)
from src.io.ui_server import serve_ui  # noqa: E402
from src.pure.temporal_pipeline import (  # noqa: E402
    analyze_temporal_from_raw_payloads,
    safe_run_temporal_analysis,
)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Module 10: Simple Temporal Change Analysis (Live Integrated)"
    )
    parser.add_argument(
        "--serve",
        action="store_true",
        help="Jalankan Web UI interaktif Module 10 di http://127.0.0.1:8010",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8010,
        help="Port server Web UI (default: 8010)",
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=None,
        help="Path opsional ke file SQLite DB asli aplikasi Tauri (dibuka mode read-only).",
    )
    parser.add_argument(
        "--local-json",
        action="store_true",
        help="Paksa memakai kontrak JSON lokal di folder data/.",
    )
    parser.add_argument(
        "--sessions",
        nargs="+",
        default=None,
        help="Daftar session_id untuk dibandingkan (minimal 2 sesi).",
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=10.0,
        help="Threshold signifikansi M10.7 (default: 10.0).",
    )
    parser.add_argument(
        "--metric",
        choices=["vegetation_coverage", "tree_count", "observation_values"],
        default="vegetation_coverage",
        help="Metrik sumber untuk M10.6 & M10.7.",
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=None,
        help="Path file JSON berisi before/after session & hasil plugin.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Path opsional untuk menyimpan hasil JSON.",
    )
    args = parser.parse_args()

    if args.serve:
        serve_ui(
            host="127.0.0.1",
            port=args.port,
            db_path=args.db,
            use_live_platform=not args.local_json,
        )
        return

    if args.input:
        payload = load_json_file(args.input)
        result_data = analyze_temporal_from_raw_payloads(
            before_raw_session=payload["before_session"],
            after_raw_session=payload["after_session"],
            before_raw_plugin_result=payload["before_plugin_result"],
            after_raw_plugin_result=payload["after_plugin_result"],
            threshold=float(payload.get("threshold", args.threshold)),
            magnitude_source=payload.get("magnitude_source", args.metric),
        )
        source_label = f"JSON File ({args.input})"
    elif args.db:
        if not args.sessions or len(args.sessions) < 2:
            print("[ERROR] Mode --db memerlukan minimal 2 --sessions <id1> <id2>")
            sys.exit(1)
        provider = create_sqlite_session_provider(args.db)
        executor = create_sqlite_plugin_executor(args.db)
        res = safe_run_temporal_analysis(
            selected_session_ids=args.sessions,
            session_provider=provider,
            plugin_executor=executor,
            threshold=args.threshold,
            magnitude_source=args.metric,
        )
        if not res.is_ok:
            print(f"[ERROR] {res.error_code}: {res.error}")
            sys.exit(1)
        result_data = res.value
        source_label = f"SQLite DB Read-Only ({args.db})"
    else:
        platform_root = None if args.local_json else detect_platform_root()
        if platform_root is not None:
            sessions_map = discover_platform_sessions(platform_root)
            real_ids = [sid for sid in sessions_map if sid != "session-empty"]
            selected = args.sessions or [real_ids[0], real_ids[1]]
            provider = create_platform_session_provider(platform_root)
            executor = create_platform_plugin_executor(platform_root)
            source_label = f"LIVE Aerial-Analytics-Platform/map_storage ({platform_root})"
        else:
            selected = args.sessions or ["session-2026-01", "session-2026-02"]
            provider = create_json_session_provider(DEFAULT_MODULE1_PATH)
            executor = create_json_plugin_executor(DEFAULT_MODULE2_PATH)
            source_label = "Local JSON Contracts (data/)"

        res = safe_run_temporal_analysis(
            selected_session_ids=selected,
            session_provider=provider,
            plugin_executor=executor,
            threshold=args.threshold,
            magnitude_source=args.metric,
        )
        if not res.is_ok:
            print(f"[ERROR] {res.error_code}: {res.error}")
            sys.exit(1)
        result_data = res.value

    if args.output:
        saved = save_json_file(args.output, result_data)
        print(f"Hasil tersimpan ke: {saved}")
        return

    print(f"[Sumber Data Aktif]: {source_label}\n")
    if result_data.get("multi_session"):
        print(
            f"=== Multi-Session Temporal Analysis: {' -> '.join(result_data['session_order'])} ==="
        )
        print(result_data["overall"]["user_diff"]["text_report"])
    else:
        print(result_data["user_diff"]["text_report"])
        print("\n=== Kontrak Modul 11.5 (TemporalChangeResult & ComparisonRecord) ===")
        print(
            json.dumps(
                {
                    "temporal_change_result": result_data["module_11_summary"][
                        "temporal_change_result"
                    ],
                    "comparison_record": result_data["module_11_summary"][
                        "comparison_record"
                    ],
                },
                indent=2,
                ensure_ascii=False,
            )
        )
        print("\n=== Kontrak Modul 3.4 (SpatialResultPayload) ===")
        print(
            json.dumps(
                {
                    "layer_id": result_data["module_3_layer_data"]["layer_id"],
                    "layer_name": result_data["module_3_layer_data"]["layer_name"],
                    "display_preference": result_data["module_3_layer_data"][
                        "display_preference"
                    ],
                    "significant_location_ids": result_data["module_3_layer_data"][
                        "significant_location_ids"
                    ],
                    "spatial_result_count": len(
                        result_data["module_3_layer_data"]["spatial_results"]
                    ),
                },
                indent=2,
                ensure_ascii=False,
            )
        )


if __name__ == "__main__":
    main()
