"""Automated unit & integration tests for Module 10 (Simple Temporal Change Analysis)."""

import copy
import json
import unittest

from src import (
    analyze_temporal_from_raw_payloads,
    build_visualization_data,
    calculate_change_magnitude,
    calculate_tree_count_change,
    calculate_vegetation_change,
    calculate_vegetation_coverage_by_location,
    classify_change_magnitude,
    compare_before_after,
    create_magnitude_classifier,
    detect_significant_change_areas,
    extract_session_images,
    filter_areas_by_predicate,
    format_analytical_report,
    get_changed_areas,
    get_significant_areas,
    identify_land_cover_changes,
    manage_multi_date_images,
    normalize_module1_session,
    normalize_module2_session_result,
    pipe,
    run_temporal_analysis,
    select_before_after_sessions,
    summarize_land_cover_transitions,
    summarize_magnitude_levels,
    summarize_tree_count_changes,
    summarize_vegetation_changes,
)


class TestSubModules(unittest.TestCase):
    def test_m10_1_multi_date_chronological_and_immutable(self):
        raw_images = [
            {"image_path": "data/img_02.tif", "acquisition_date": "2026-02-10"},
            {"image_path": "data/img_01.tif", "acquisition_date": "2026-01-10"},
            {"image_path": "data/img_03.tif", "acquisition_date": "2026-02-10"},
        ]
        snapshot = copy.deepcopy(raw_images)

        grouped = manage_multi_date_images(raw_images)

        self.assertEqual(raw_images, snapshot)
        self.assertEqual(list(grouped.keys()), ["2026-01-10", "2026-02-10"])
        self.assertEqual(grouped["2026-01-10"], ["data/img_01.tif"])
        self.assertEqual(grouped["2026-02-10"], ["data/img_02.tif", "data/img_03.tif"])

    def test_m10_1_invalid_date_rejected(self):
        with self.assertRaises(ValueError):
            manage_multi_date_images(
                [{"image_path": "a.tif", "acquisition_date": "10-01-2026"}]
            )

    def test_m10_1_extract_session_images_from_module1(self):
        session = {
            "session_id": "S1",
            "acquisition_date": "2026-01-10",
            "images": ["data/a.tif", {"image_path": "data/b.tif"}],
            "metadata": {"crs": "EPSG:4326"},
        }
        extracted = extract_session_images(session)
        self.assertEqual(len(extracted), 2)
        self.assertEqual(extracted[0]["metadata"]["crs"], "EPSG:4326")

    def test_m10_2_before_after_and_days_between(self):
        before = {"image_path": "data/01.tif", "acquisition_date": "2026-01-10"}
        after = {"image_path": "data/02.tif", "acquisition_date": "2026-02-10"}
        res = compare_before_after(before, after)
        self.assertEqual(res["before"]["image_path"], "data/01.tif")
        self.assertEqual(res["after"]["image_path"], "data/02.tif")
        self.assertEqual(res["days_between"], 31)
        self.assertEqual(res["period_label"], "2026-01-10 -> 2026-02-10")

    def test_m10_2_rejects_reversed_dates(self):
        with self.assertRaises(ValueError):
            compare_before_after(
                {"image_path": "a.tif", "acquisition_date": "2026-03-01"},
                {"image_path": "b.tif", "acquisition_date": "2026-02-01"},
            )

    def test_m10_2_select_before_after_sessions_orders_chronologically(self):
        s_before, s_after = select_before_after_sessions(
            [
                {"session_id": "S2", "acquisition_date": "2026-02-10"},
                {"session_id": "S1", "acquisition_date": "2026-01-10"},
            ]
        )
        self.assertEqual(s_before["session_id"], "S1")
        self.assertEqual(s_after["session_id"], "S2")

    def test_m10_3_vegetation_scalar_and_per_location(self):
        scalar = calculate_vegetation_change(60.0, 72.0)
        self.assertEqual(scalar["before"], 60.0)
        self.assertEqual(scalar["after"], 72.0)
        self.assertEqual(scalar["change"], 12.0)
        self.assertEqual(scalar["direction"], "meningkat")
        self.assertEqual(scalar["relative_change_pct"], 20.0)

        with self.assertRaises(ValueError):
            calculate_vegetation_change(-5.0, 50.0)

        by_loc = calculate_vegetation_coverage_by_location(
            {"area-A": 60.0, "area-B": 50.0},
            {"area-A": 72.0, "area-B": 40.0},
        )
        summary = summarize_vegetation_changes(by_loc)
        self.assertEqual(summary["total_locations"], 2)
        self.assertEqual(summary["avg_change"], 1.0)
        self.assertEqual(summary["increased_count"], 1)
        self.assertEqual(summary["decreased_count"], 1)

    def test_m10_4_land_cover_change_and_summary(self):
        before = {"area-A": "vegetation", "area-B": "water"}
        after = {"area-A": "built_up", "area-B": "water"}
        results = identify_land_cover_changes(before, after)
        changed = get_changed_areas(results)
        summary = summarize_land_cover_transitions(results)

        self.assertEqual(len(changed), 1)
        self.assertEqual(changed[0]["location_id"], "area-A")
        self.assertEqual(summary["transitions"], {"vegetation -> built_up": 1})

    def test_m10_5_tree_count_change_and_summary(self):
        results = calculate_tree_count_change(
            {"area-A": 120, "area-B": 80},
            {"area-A": 105, "area-B": 95},
        )
        summary = summarize_tree_count_changes(results)
        self.assertEqual(summary["total_before"], 200)
        self.assertEqual(summary["total_after"], 200)
        self.assertEqual(summary["net_change"], 0)
        self.assertEqual(summary["increased_areas"], 1)
        self.assertEqual(summary["decreased_areas"], 1)

        with self.assertRaises(TypeError):
            calculate_tree_count_change({"area-A": True}, {"area-A": 10})

    def test_m10_6_magnitude_and_custom_classifier(self):
        self.assertEqual(classify_change_magnitude(2.0), "rendah")
        self.assertEqual(classify_change_magnitude(10.0), "sedang")
        self.assertEqual(classify_change_magnitude(20.0), "tinggi")

        strict_classifier = create_magnitude_classifier(
            medium_threshold=2.0, high_threshold=8.0
        )
        results = calculate_change_magnitude(
            {"area-A": 60.0, "area-B": 50.0},
            {"area-A": 70.0, "area-B": 51.0},
            classifier=strict_classifier,
        )
        self.assertEqual(results[0]["level"], "tinggi")
        self.assertEqual(results[1]["level"], "rendah")
        summary = summarize_magnitude_levels(results)
        self.assertEqual(summary["tinggi"], 1)
        self.assertEqual(summary["rendah"], 1)

    def test_m10_7_change_area_detection_and_higher_order_filter(self):
        results = detect_significant_change_areas(
            {"area-A": 60.0, "area-B": 50.0, "area-C": 75.0},
            {"area-A": 72.0, "area-B": 52.0, "area-C": 55.0},
            threshold=10.0,
        )
        sig = get_significant_areas(results)
        self.assertEqual([item["location_id"] for item in sig], ["area-A", "area-C"])

        decreases_only = filter_areas_by_predicate(
            results, lambda item: item["direction"] == "menurun"
        )
        self.assertEqual([item["location_id"] for item in decreases_only], ["area-C"])

    def test_m10_8_pure_report_and_viz_data(self):
        sig = detect_significant_change_areas(
            {"area-A": 60.0}, {"area-A": 75.0}, threshold=10.0
        )
        report = format_analytical_report(
            significant_results=sig,
            magnitude_results=sig,
            period_label="2026-01-10 -> 2026-02-10",
        )
        self.assertIn("2026-01-10 -> 2026-02-10", report)
        self.assertIn("SIGNIFIKAN", report)

        viz = build_visualization_data("before.tif", "after.tif", sig)
        self.assertEqual(len(viz["chart_series"]), 1)
        self.assertTrue(viz["chart_series"][0]["significant"])


class TestModuleIntegration(unittest.TestCase):
    def setUp(self):
        self.sessions = {
            "S1": {
                "id": "S1",
                "date": "2026-01-10",
                "image_path": "data/s1.tif",
                "metadata": {"crs": "EPSG:4326"},
            },
            "S2": {
                "session_id": "S2",
                "acquisition_date": "2026-02-10",
                "images": [{"image_path": "data/s2.tif"}],
                "metadata": {"crs": "EPSG:4326"},
            },
            "S3": {
                "session_id": "S3",
                "acquisition_date": "2026-03-10",
                "images": [{"image_path": "data/s3.tif"}],
                "metadata": {"crs": "EPSG:4326"},
            },
        }
        self.plugin_outputs = {
            "S1": {
                "results": {
                    "M5": {"area-A": 60.0, "area-B": 50.0, "area-C": 75.0},
                    "M8": {
                        "area-A": "vegetation",
                        "area-B": "water",
                        "area-C": "bare_soil",
                    },
                    "M7": {"area-A": 120, "area-B": 80, "area-C": 50},
                }
            },
            "S2": {
                "plugins": {
                    "vegetation_coverage": {
                        "area-A": 72.0,
                        "area-B": 52.0,
                        "area-C": 55.0,
                    },
                    "land_cover": {
                        "area-A": "built_up",
                        "area-B": "water",
                        "area-C": "vegetation",
                    },
                    "tree_count": {"area-A": 105, "area-B": 95, "area-C": 50},
                }
            },
            "S3": {
                "vegetation_coverage": {"area-A": 70.0, "area-B": 55.0, "area-C": 68.0},
                "land_cover": {
                    "area-A": "built_up",
                    "area-B": "water",
                    "area-C": "vegetation",
                },
                "tree_count": {"area-A": 100, "area-B": 100, "area-C": 62},
            },
        }

    def test_module1_and_module2_contract_normalization(self):
        sess = normalize_module1_session(self.sessions["S1"])
        self.assertEqual(sess.session_id, "S1")
        self.assertEqual(sess.primary_image_path, "data/s1.tif")

        plugin_res = normalize_module2_session_result(self.plugin_outputs["S1"], sess)
        self.assertEqual(plugin_res.vegetation_dict()["area-A"], 60.0)
        self.assertEqual(plugin_res.land_cover_dict()["area-C"], "bare_soil")
        self.assertEqual(plugin_res.tree_count_dict()["area-B"], 80)

    def test_end_to_end_temporal_analysis_two_sessions(self):
        called_sessions = []

        def provider(sid):
            return self.sessions[sid]

        def executor(session_dict, plugins):
            called_sessions.append((session_dict["session_id"], plugins))
            return self.plugin_outputs[session_dict["session_id"]]

        # Sengaja kirim urutan terbalik (S2 dulu, S1 kedua) untuk menguji auto-sorting kronologis
        output = run_temporal_analysis(
            selected_session_ids=["S2", "S1"],
            session_provider=provider,
            plugin_executor=executor,
            threshold=10.0,
        )

        # Pastikan Modul 2 dipanggil untuk tiap sesi secara berurutan (S1 lalu S2)
        self.assertEqual([c[0] for c in called_sessions], ["S1", "S2"])

        # Verifikasi output Modul 3 (kebutuhan layer)
        m3 = output["module_3_layer_data"]
        self.assertEqual(m3["layer_type"], "temporal_change_diff")
        self.assertEqual(m3["days_between"], 31)
        self.assertEqual(m3["significant_location_ids"], ["area-A", "area-C"])
        self.assertEqual(len(m3["diff_features"]), 3)

        # Verifikasi output Modul 11 (ringkasan hasil)
        m11 = output["module_11_summary"]
        self.assertEqual(m11["land_cover_summary"]["changed_count"], 2)
        self.assertEqual(m11["tree_count_summary"]["net_change"], 0)
        self.assertEqual(m11["significant_change_summary"]["significant_count"], 2)

        # Pastikan seluruh output JSON-serializable (siap untuk Tauri/Rust/Frontend)
        serialized = json.dumps(output)
        self.assertIsInstance(serialized, str)

    def test_end_to_end_multi_session_three_periods(self):
        output = run_temporal_analysis(
            selected_session_ids=["S1", "S2", "S3"],
            session_provider=lambda sid: self.sessions[sid],
            plugin_executor=lambda sess, plugins: self.plugin_outputs[sess["session_id"]],
            threshold=10.0,
        )
        self.assertTrue(output["multi_session"])
        self.assertEqual(output["session_order"], ["S1", "S2", "S3"])
        self.assertEqual(len(output["consecutive_comparisons"]), 2)
        self.assertEqual(
            output["overall"]["module_3_layer_data"]["period_label"],
            "2026-01-10 -> 2026-03-10",
        )

    def test_analyze_temporal_from_raw_payloads_pure(self):
        output = analyze_temporal_from_raw_payloads(
            before_raw_session=self.sessions["S2"],
            after_raw_session=self.sessions["S1"],
            before_raw_plugin_result=self.plugin_outputs["S2"],
            after_raw_plugin_result=self.plugin_outputs["S1"],
            threshold=15.0,
        )
        sig_ids = output["module_3_layer_data"]["significant_location_ids"]
        self.assertEqual(sig_ids, ["area-C"])

    def test_pipe_helper(self):
        result = pipe(5, lambda x: x * 2, lambda x: x + 3)
        self.assertEqual(result, 13)


if __name__ == "__main__":
    unittest.main()
