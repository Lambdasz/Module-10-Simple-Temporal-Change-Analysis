"""
Pengujian Integrasi Antar-Modul, Kasus Tepi (Edge Cases), dan Live HTTP UI Server.
"""

import json
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from src.io import (
    DEFAULT_MODULE1_PATH,
    DEFAULT_MODULE2_PATH,
    create_json_plugin_executor,
    create_json_session_provider,
    create_platform_plugin_executor,
    create_platform_session_provider,
    create_server,
    create_sqlite_plugin_executor,
    create_sqlite_session_provider,
    detect_platform_root,
    discover_platform_sessions,
    handle_analyze_request,
)
from src.pure import (
    calculate_vegetation_change,
    compare_before_after,
    detect_significant_change_areas,
    safe_run_temporal_analysis,
)


class TestIntegrationAndEdgeCases(unittest.TestCase):
    def setUp(self):
        self.provider = create_json_session_provider(DEFAULT_MODULE1_PATH)
        self.executor = create_json_plugin_executor(DEFAULT_MODULE2_PATH)

    def test_integration_with_real_json_contracts_two_sessions(self):
        res = safe_run_temporal_analysis(
            selected_session_ids=["session-2026-01", "session-2026-02"],
            session_provider=self.provider,
            plugin_executor=self.executor,
            threshold=10.0,
            magnitude_source="vegetation_coverage",
        )
        self.assertTrue(res.is_ok)
        data = res.value
        self.assertFalse(data["is_empty"])
        self.assertEqual(
            data["module_3_layer_data"]["significant_location_ids"],
            ["area-A", "area-C"],
        )
        self.assertEqual(
            data["module_11_summary"]["land_cover_summary"]["changed_count"], 2
        )

        # Verifikasi kontrak asli Modul 1.4: citra DNG analysisReady=false dilaporkan di skipped
        skipped = data["user_diff"]["skipped_images"]
        self.assertEqual(len(skipped), 1)
        self.assertEqual(skipped[0]["reason"], "not_analysis_ready")

        # Verifikasi kontrak asli Modul 2: sumber metrik dari plugin M5
        self.assertEqual(
            data["user_diff"]["coverage_sources"]["before"],
            "plugin:vegetation-coverage-analytics",
        )

        # Verifikasi kontrak asli Modul 3.4 (`SpatialResultPayload` di functions.rs)
        m3 = data["module_3_layer_data"]
        self.assertEqual(m3["layer_id"], "temporal_session-2026-01_session-2026-02")
        self.assertEqual(m3["display_preference"]["type"], "polygon")
        self.assertEqual(m3["display_preference"]["color"], "#FF0000")
        self.assertEqual(len(m3["spatial_results"]), 3)
        self.assertEqual(m3["spatial_results"][0]["source"], m3["layer_id"])

        # Verifikasi kontrak asli Modul 11.5 (`TemporalChangeResult` + `ComparisonRecord`)
        m11 = data["module_11_summary"]
        tcr = m11["temporal_change_result"]
        self.assertIn("delta", tcr["vegetation_coverage_change"])
        self.assertEqual(
            tcr["land_cover_transition"]["vegetation_to_built_up"], 1
        )
        self.assertEqual(tcr["tree_count_delta"], 0)
        rec = m11["comparison_record"]
        self.assertEqual(rec["projectId"], "proj-lambdaz-001")
        self.assertEqual(rec["beforeSessionId"], "session-2026-01")
        self.assertEqual(rec["afterSessionId"], "session-2026-02")
        self.assertEqual(rec["intervalDays"], 31)

    def test_integration_multi_session_three_periods(self):
        res = safe_run_temporal_analysis(
            selected_session_ids=[
                "session-2026-01",
                "session-2026-02",
                "session-2026-03",
            ],
            session_provider=self.provider,
            plugin_executor=self.executor,
            threshold=10.0,
        )
        self.assertTrue(res.is_ok)
        self.assertTrue(res.value["multi_session"])
        self.assertEqual(len(res.value["consecutive_comparisons"]), 2)

    def test_edge_empty_session_handled_gracefully(self):
        res = safe_run_temporal_analysis(
            selected_session_ids=["session-empty", "session-empty"],
            session_provider=self.provider,
            plugin_executor=self.executor,
            threshold=10.0,
        )
        self.assertTrue(res.is_ok)
        self.assertTrue(res.value["is_empty"])
        self.assertTrue(res.value["module_3_layer_data"]["is_empty"])
        self.assertIsNotNone(res.value["user_diff"]["empty_reason"])

    def test_edge_reversed_dates_returns_result_err(self):
        res = safe_run_temporal_analysis(
            selected_session_ids=["session-2026-02", "session-2026-01"],
            session_provider=self.provider,
            plugin_executor=self.executor,
            preserve_order=True,
        )
        self.assertFalse(res.is_ok)
        self.assertIn("lebih awal", res.error)

    def test_edge_missing_session_id_returns_result_err(self):
        res = safe_run_temporal_analysis(
            selected_session_ids=["session-2026-01", "session-tidak-ada"],
            session_provider=self.provider,
            plugin_executor=self.executor,
        )
        self.assertFalse(res.is_ok)
        self.assertIn("tidak ditemukan", res.error)

    def test_edge_zero_before_vegetation_no_zero_division(self):
        out = calculate_vegetation_change(0.0, 25.0)
        self.assertEqual(out["change"], 25.0)
        self.assertIsNone(out["relative_change_pct"])

    def test_edge_same_date_days_between_zero(self):
        out = compare_before_after(
            {"image_path": "data/a.png", "acquisition_date": "2026-01-10"},
            {"image_path": "data/b.png", "acquisition_date": "2026-01-10"},
        )
        self.assertEqual(out["days_between"], 0)

    def test_edge_exact_threshold_boundary_is_significant(self):
        out = detect_significant_change_areas(
            {"area-A": 50.0}, {"area-A": 60.0}, threshold=10.0
        )
        self.assertTrue(out[0]["significant"])

    def test_http_ui_server_end_to_end(self):
        server = create_server(host="127.0.0.1", port=0, use_live_platform=False)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            base = f"http://127.0.0.1:{port}"

            # 1. Halaman utama UI HTML
            with urlopen(f"{base}/") as r:
                self.assertEqual(r.status, 200)
                html = r.read().decode("utf-8")
                self.assertIn("Simple Temporal Change Analysis", html)

            # 2. Sample citra PNG nyata tersaji
            with urlopen(f"{base}/data/session_2026_01_before.png") as r:
                self.assertEqual(r.status, 200)
                self.assertTrue(r.read().startswith(b"\x89PNG"))

            # 3. API sessions
            with urlopen(f"{base}/api/sessions") as r:
                sessions_doc = json.loads(r.read().decode("utf-8"))
                self.assertTrue(sessions_doc["ok"])
                self.assertGreaterEqual(len(sessions_doc["sessions"]), 3)

            # 4. POST /api/analyze normal
            req = Request(
                f"{base}/api/analyze",
                data=json.dumps(
                    {
                        "session_ids": ["session-2026-01", "session-2026-02"],
                        "threshold": 10.0,
                        "magnitude_source": "vegetation_coverage",
                    }
                ).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urlopen(req) as r:
                payload = json.loads(r.read().decode("utf-8"))
                self.assertTrue(payload["ok"])
                self.assertEqual(
                    payload["data"]["module_3_layer_data"]["significant_location_ids"],
                    ["area-A", "area-C"],
                )

            # 5. POST /api/analyze error state -> HTTP 422 dengan Result::Err JSON
            bad_req = Request(
                f"{base}/api/analyze",
                data=json.dumps(
                    {
                        "session_ids": ["session-2026-02", "session-2026-01"],
                        "preserve_order": True,
                    }
                ).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with self.assertRaises(HTTPError) as ctx:
                urlopen(bad_req)
            self.assertEqual(ctx.exception.code, 422)
            err_body = json.loads(ctx.exception.read().decode("utf-8"))
            self.assertFalse(err_body["ok"])
        finally:
            server.shutdown()
            server.server_close()

    def test_handle_analyze_invalid_threshold_returns_400(self):
        status, body = handle_analyze_request({"threshold": "bukan_angka"})
        self.assertEqual(status, 400)
        self.assertFalse(body["ok"])

    def test_live_platform_map_storage_integration_readonly(self):
        platform_root = detect_platform_root()
        if platform_root is None:
            self.skipTest("Aerial-Analytics-Platform-main tidak ditemukan di workspace")

        sessions = discover_platform_sessions(platform_root)
        real_ids = [sid for sid in sessions if sid != "session-empty"]
        self.assertGreaterEqual(len(real_ids), 2)

        provider = create_platform_session_provider(platform_root)
        executor = create_platform_plugin_executor(platform_root)
        res = safe_run_temporal_analysis(
            selected_session_ids=[real_ids[0], real_ids[1]],
            session_provider=provider,
            plugin_executor=executor,
            threshold=10.0,
            magnitude_source="vegetation_coverage",
        )
        self.assertTrue(res.is_ok)
        data = res.value
        self.assertFalse(data["is_empty"])
        self.assertEqual(
            len(data["module_3_layer_data"]["spatial_results"]), 3
        )
        self.assertIn(
            "ExG live", data["user_diff"]["coverage_sources"]["before"]
        )

        # Uji HTTP server mode live serving /platform-media PNG asli
        server = create_server(
            host="127.0.0.1", port=0, platform_root=platform_root, use_live_platform=True
        )
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            base = f"http://127.0.0.1:{port}"
            with urlopen(f"{base}/api/sessions") as r:
                sdoc = json.loads(r.read().decode("utf-8"))
                self.assertTrue(sdoc["platform_connected"])
                self.assertGreaterEqual(len(sdoc["platform_spatial_layers"]), 1)
            with urlopen(f"{base}/platform-media/images/{real_ids[0]}/display.png") as r:
                self.assertEqual(r.status, 200)
                self.assertTrue(r.read(8).startswith(b"\x89PNG"))
        finally:
            server.shutdown()
            server.server_close()

    def test_sqlite_readonly_connector_matches_tauri_schema(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_file = Path(tmpdir) / "app.db"
            conn = sqlite3.connect(db_file)
            conn.executescript(
                """
                CREATE TABLE session (
                    id TEXT PRIMARY KEY, project_id TEXT, name TEXT,
                    date_start TEXT, date_end TEXT, status TEXT
                );
                CREATE TABLE image (
                    id TEXT PRIMARY KEY, session_id TEXT, file_path TEXT,
                    location_lat REAL, location_lon REAL, captured_at TEXT,
                    gps_altitude_m REAL, width INTEGER, height INTEGER,
                    format TEXT, make TEXT, camera_model TEXT, analysis_ready INTEGER
                );
                CREATE TABLE plugin_image_result (
                    id TEXT PRIMARY KEY, image_id TEXT, session_id TEXT,
                    plugin_id TEXT, execution_id TEXT, metrics TEXT,
                    artifacts TEXT, created_at TEXT
                );
                INSERT INTO session VALUES ('s1','p1','Jan','2026-01-10T07:00:00','2026-01-10T08:00:00','active');
                INSERT INTO session VALUES ('s2','p1','Feb','2026-02-10T07:00:00','2026-02-10T08:00:00','active');
                INSERT INTO image VALUES ('i1','s1','data/a.png',-1.2,116.8,'2026-01-10T07:00:00',120.0,600,360,'jpeg','DJI','Mavic',1);
                INSERT INTO image VALUES ('i2','s2','data/b.png',-1.2,116.8,'2026-02-10T07:00:00',120.0,600,360,'jpeg','DJI','Mavic',1);
                INSERT INTO plugin_image_result VALUES ('r1','i1','s1','vegetation-coverage-analytics','e1','{"coverage_percentage": 60.0}','{}','2026-01-10T09:00:00Z');
                INSERT INTO plugin_image_result VALUES ('r2','i2','s2','vegetation-coverage-analytics','e2','{"coverage_percentage": 75.0}','{}','2026-02-10T09:00:00Z');
                """
            )
            conn.commit()
            conn.close()

            res = safe_run_temporal_analysis(
                selected_session_ids=["s1", "s2"],
                session_provider=create_sqlite_session_provider(db_file),
                plugin_executor=create_sqlite_plugin_executor(db_file),
                threshold=10.0,
                magnitude_source="vegetation_coverage",
            )
            self.assertTrue(res.is_ok)
            self.assertEqual(
                res.value["module_11_summary"]["temporal_change_result"][
                    "vegetation_coverage_change"
                ]["delta"],
                15.0,
            )


if __name__ == "__main__":
    unittest.main()
