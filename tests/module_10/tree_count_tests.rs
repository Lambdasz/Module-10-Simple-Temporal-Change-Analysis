use serde_json::json;

use module_10_temporal_change::services::tree_count_service::{
    evaluate_session_pair_trees, parse_and_validate_tree_run, TreeEvaluationOutcome,
    TREE_DETECTION_PLUGIN_ID,
};
use module_10_temporal_change::upstream::ImagePluginResult;

#[allow(clippy::too_many_arguments)]
fn make_tree_run(
    image_id: &str,
    plugin_id: &str,
    execution_status: &str,
    model_name: &str,
    confidence_threshold: f64,
    tree_count: u32,
    area_m2: f64,
    density: f64,
    density_unit: &str,
) -> ImagePluginResult {
    ImagePluginResult {
        id: "run-test".into(),
        image_id: image_id.into(),
        session_id: Some("sess-1".into()),
        plugin_id: plugin_id.into(),
        execution_id: Some("exec-test".into()),
        metrics: json!({
            "tree_count": tree_count,
            "execution_status": execution_status,
            "model_name": model_name,
            "confidence_threshold": confidence_threshold,
            "analysis_area_m2": area_m2,
            "tree_density": density,
            "tree_density_unit": density_unit,
        }),
        artifacts: json!({}),
        created_at: "2026-03-01T00:00:00Z".into(),
    }
}

#[test]
fn valid_module7_success_computes_tree_count_delta_and_pohon_unit() {
    let before = make_tree_run(
        "img-b",
        TREE_DETECTION_PLUGIN_ID,
        "success",
        "yolo11-tree",
        0.35,
        120,
        10_000.0,
        120.0,
        "per_ha",
    );
    let after = make_tree_run(
        "img-a",
        TREE_DETECTION_PLUGIN_ID,
        "success",
        "yolo11-tree",
        0.35,
        95,
        10_000.0,
        95.0,
        "per_ha",
    );

    match evaluate_session_pair_trees("Site A", "img-b", &[before], "img-a", &[after]) {
        TreeEvaluationOutcome::Available(bundle) => {
            assert_eq!(bundle.changes[0].unit, "pohon");
            assert_eq!(bundle.changes[0].change, -25);
            assert_eq!(bundle.metric_delta.unit, "pohon");
            assert_eq!(bundle.metric_delta.delta, -25.0);
        }
        TreeEvaluationOutcome::Unavailable { reason } => panic!("unexpected unavailable: {reason}"),
    }
}

#[test]
fn valid_zero_tree_count_with_success_is_preserved_not_unavailable() {
    let before = make_tree_run(
        "img-b",
        TREE_DETECTION_PLUGIN_ID,
        "success",
        "yolo11-tree",
        0.4,
        0,
        5_000.0,
        0.0,
        "per_ha",
    );
    let after = make_tree_run(
        "img-a",
        TREE_DETECTION_PLUGIN_ID,
        "success",
        "yolo11-tree",
        0.4,
        14,
        5_000.0,
        28.0,
        "per_ha",
    );

    match evaluate_session_pair_trees("Site Zero", "img-b", &[before], "img-a", &[after]) {
        TreeEvaluationOutcome::Available(bundle) => {
            assert_eq!(bundle.changes[0].before, 0);
            assert_eq!(bundle.changes[0].change, 14);
        }
        TreeEvaluationOutcome::Unavailable { reason } => panic!("zero should be valid: {reason}"),
    }
}

#[test]
fn rejects_wrong_plugin_id_such_as_mock_rust() {
    let wrong = make_tree_run(
        "img-b",
        "mock_rust",
        "success",
        "yolo11-tree",
        0.35,
        42,
        10_000.0,
        42.0,
        "per_ha",
    );
    let ok = make_tree_run(
        "img-a",
        TREE_DETECTION_PLUGIN_ID,
        "success",
        "yolo11-tree",
        0.35,
        40,
        10_000.0,
        40.0,
        "per_ha",
    );

    assert!(parse_and_validate_tree_run("Before", "img-b", &wrong).is_err());
    assert!(matches!(
        evaluate_session_pair_trees("Site A", "img-b", &[wrong], "img-a", &[ok]),
        TreeEvaluationOutcome::Unavailable { .. }
    ));
}

#[test]
fn rejects_warning_execution_status() {
    let warn = make_tree_run(
        "img-b",
        TREE_DETECTION_PLUGIN_ID,
        "warning",
        "yolo11-tree",
        0.35,
        50,
        10_000.0,
        50.0,
        "per_ha",
    );
    let ok = make_tree_run(
        "img-a",
        TREE_DETECTION_PLUGIN_ID,
        "success",
        "yolo11-tree",
        0.35,
        45,
        10_000.0,
        45.0,
        "per_ha",
    );

    match evaluate_session_pair_trees("Site A", "img-b", &[warn], "img-a", &[ok]) {
        TreeEvaluationOutcome::Unavailable { reason } => assert!(reason.contains("warning")),
        TreeEvaluationOutcome::Available(_) => panic!("warning status must be rejected"),
    }
}

#[test]
fn rejects_stub_detector_results() {
    let stub = make_tree_run(
        "img-b",
        TREE_DETECTION_PLUGIN_ID,
        "success",
        "stub",
        0.25,
        12,
        10_000.0,
        12.0,
        "per_ha",
    );
    let ok = make_tree_run(
        "img-a",
        TREE_DETECTION_PLUGIN_ID,
        "success",
        "yolo11-tree",
        0.25,
        18,
        10_000.0,
        18.0,
        "per_ha",
    );

    match evaluate_session_pair_trees("Site A", "img-b", &[stub], "img-a", &[ok]) {
        TreeEvaluationOutcome::Unavailable { reason } => {
            assert!(reason.to_lowercase().contains("stub"))
        }
        TreeEvaluationOutcome::Available(_) => panic!("stub detector must be rejected"),
    }
}

#[test]
fn handles_missing_before_or_after_plugin_data_without_fabricating_zero() {
    let after_only = make_tree_run(
        "img-a",
        TREE_DETECTION_PLUGIN_ID,
        "success",
        "yolo11-tree",
        0.3,
        64,
        10_000.0,
        64.0,
        "per_ha",
    );

    assert!(matches!(
        evaluate_session_pair_trees(
            "Site A",
            "img-b",
            &[],
            "img-a",
            std::slice::from_ref(&after_only)
        ),
        TreeEvaluationOutcome::Unavailable { .. }
    ));
    assert!(matches!(
        evaluate_session_pair_trees("Site A", "img-b", &[], "img-a", &[]),
        TreeEvaluationOutcome::Unavailable { .. }
    ));
}

#[test]
fn rejects_mismatched_model_name_and_confidence_threshold() {
    let b1 = make_tree_run(
        "img-b",
        TREE_DETECTION_PLUGIN_ID,
        "success",
        "yolo11s",
        0.35,
        80,
        10_000.0,
        80.0,
        "per_ha",
    );
    let a1 = make_tree_run(
        "img-a",
        TREE_DETECTION_PLUGIN_ID,
        "success",
        "yolov8m",
        0.35,
        85,
        10_000.0,
        85.0,
        "per_ha",
    );
    assert!(matches!(
        evaluate_session_pair_trees("Site A", "img-b", &[b1], "img-a", &[a1]),
        TreeEvaluationOutcome::Unavailable { .. }
    ));

    let b2 = make_tree_run(
        "img-b",
        TREE_DETECTION_PLUGIN_ID,
        "success",
        "yolo11s",
        0.25,
        80,
        10_000.0,
        80.0,
        "per_ha",
    );
    let a2 = make_tree_run(
        "img-a",
        TREE_DETECTION_PLUGIN_ID,
        "success",
        "yolo11s",
        0.55,
        65,
        10_000.0,
        65.0,
        "per_ha",
    );
    assert!(matches!(
        evaluate_session_pair_trees("Site A", "img-b", &[b2], "img-a", &[a2]),
        TreeEvaluationOutcome::Unavailable { .. }
    ));
}

#[test]
fn reports_density_comparison_when_area_differs_and_normalizes_units() {
    let before = make_tree_run(
        "img-b",
        TREE_DETECTION_PLUGIN_ID,
        "success",
        "yolo11-tree",
        0.35,
        100,
        10_000.0,
        100.0,
        "per_ha",
    );
    // 0.0075 trees/m2 == 75 trees/ha over 20,000 m2 (150 trees)
    let after = make_tree_run(
        "img-a",
        TREE_DETECTION_PLUGIN_ID,
        "success",
        "yolo11-tree",
        0.35,
        150,
        20_000.0,
        0.0075,
        "per_m2",
    );

    match evaluate_session_pair_trees("Site A", "img-b", &[before], "img-a", &[after]) {
        TreeEvaluationOutcome::Available(bundle) => {
            let density = bundle.density.expect("density comparison present");
            assert!(density.area_differs);
            assert_eq!(density.unit, "per_ha");
            assert!((density.before_density - 100.0).abs() < 1e-6);
            assert!((density.after_density - 75.0).abs() < 1e-6);
            assert!((density.density_delta - (-25.0)).abs() < 1e-6);
        }
        TreeEvaluationOutcome::Unavailable { reason } => panic!("unexpected unavailable: {reason}"),
    }
}

#[test]
fn multi_image_session_uses_only_representative_image_and_ignores_other_frames() {
    let rep_b = make_tree_run(
        "img-rep-b",
        TREE_DETECTION_PLUGIN_ID,
        "success",
        "yolo11-tree",
        0.35,
        40,
        10_000.0,
        40.0,
        "per_ha",
    );
    let extra_b = make_tree_run(
        "img-other-b",
        TREE_DETECTION_PLUGIN_ID,
        "success",
        "yolo11-tree",
        0.35,
        999,
        10_000.0,
        999.0,
        "per_ha",
    );
    let rep_a = make_tree_run(
        "img-rep-a",
        TREE_DETECTION_PLUGIN_ID,
        "success",
        "yolo11-tree",
        0.35,
        35,
        10_000.0,
        35.0,
        "per_ha",
    );
    let extra_a = make_tree_run(
        "img-other-a",
        TREE_DETECTION_PLUGIN_ID,
        "success",
        "yolo11-tree",
        0.35,
        888,
        10_000.0,
        888.0,
        "per_ha",
    );

    match evaluate_session_pair_trees(
        "Site A",
        "img-rep-b",
        &[extra_b, rep_b],
        "img-rep-a",
        &[extra_a, rep_a],
    ) {
        TreeEvaluationOutcome::Available(bundle) => {
            assert_eq!(bundle.changes[0].before, 40);
            assert_eq!(bundle.changes[0].after, 35);
            assert_eq!(bundle.changes[0].change, -5);
        }
        TreeEvaluationOutcome::Unavailable { reason } => panic!("unexpected unavailable: {reason}"),
    }
}
