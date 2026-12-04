use std::path::PathBuf;

use module_10_temporal_change::analysis::{ObservationSkipReason, SpatialComparability};
use module_10_temporal_change::pipeline::{
    compare_bundle_timeline, compare_loaded_sessions, detect_bundle_change_areas,
};
use module_10_temporal_change::upstream::load_project_bundle;

fn repo_root() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
}

#[test]
fn end_to_end_pipeline_integrates_module1_module2_module7_module3_and_module11_contracts() {
    let root = repo_root();
    let bundle = load_project_bundle(
        &root,
        &root.join("data/module1_sessions.json"),
        &root.join("data/module2_plugin_results.json"),
    )
    .expect("fixtures load");

    // 2026-01 (250 trees, 10,000 m2) -> 2026-02 (225 trees, 10,000 m2) => -25 pohon
    let report = compare_loaded_sessions(&bundle, "session-2026-01", "session-2026-02", Some(15.0))
        .expect("comparison succeeds");

    assert_eq!(report.interval_days, 31);
    assert!(matches!(
        report.spatial_comparability,
        SpatialComparability::Comparable { .. }
    ));
    assert_eq!(report.skipped_images.len(), 1);
    assert_eq!(
        report.skipped_images[0].reason,
        ObservationSkipReason::NotAnalysisReady
    );

    assert!(report.land_cover_available);
    assert_eq!(report.land_cover_summary.changed_count, 2);
    assert!(report.tree_count_available);
    assert_eq!(report.tree_count_changes[0].unit, "pohon");
    assert_eq!(report.tree_count_summary.net_change, -25);

    let density = report
        .tree_density_comparison
        .as_ref()
        .expect("density present");
    assert!(!density.area_differs);

    // Module 11 typed payload & legacy contract checks
    assert_eq!(report.temporal_change_result.tree_count_delta, -25);
    assert_eq!(
        report.module11_payload.integration_status,
        "pending_external_confirmation"
    );
    assert_eq!(
        report.module11_payload.vegetation_coverage.unit,
        "percentage_points"
    );
    assert_eq!(
        report
            .module11_payload
            .tree_count
            .as_ref()
            .expect("tree delta")
            .unit,
        "pohon"
    );

    // Different analysis_area_m2 case (session-02: 10,000 m2 -> session-03: 14,000 m2)
    let area_shift =
        compare_loaded_sessions(&bundle, "session-2026-02", "session-2026-03", Some(15.0))
            .expect("02->03 succeeds");
    assert!(
        area_shift
            .tree_density_comparison
            .as_ref()
            .expect("density")
            .area_differs
    );

    // Module 3.4 spatial change payload check
    let (spatial_report, spatial_contract) =
        detect_bundle_change_areas(&bundle, "session-2026-01", "session-2026-02", 5.0)
            .expect("spatial detection succeeds");
    assert_eq!(spatial_contract.display_preference.display_type, "polygon");
    assert_eq!(
        spatial_contract.spatial_results.len(),
        spatial_report.features.len()
    );

    // Multi-date sequential trajectory check
    let timeline = compare_bundle_timeline(&bundle, Some(15.0)).expect("timeline succeeds");
    assert_eq!(timeline.len(), 3);
}

#[test]
fn missing_upstream_plugins_never_fabricate_land_cover_or_tree_counts() {
    let root = repo_root();
    let bundle = load_project_bundle(
        &root,
        &root.join("data/module1_sessions.json"),
        &root.join("data/module2_plugin_results.json"),
    )
    .expect("fixtures load");

    let report = compare_loaded_sessions(&bundle, "session-2026-01", "session-empty", Some(15.0))
        .expect("comparison with unanalyzed session succeeds via ExG fallback");

    assert!(!report.land_cover_available);
    assert!(report.land_cover_changes.is_empty());
    assert!(!report.tree_count_available);
    assert!(report.tree_count_unavailable_reason.is_some());
    assert!(report.tree_count_changes.is_empty());
    assert!(report.module11_payload.tree_count.is_none());
    assert_eq!(report.after_coverage_source, "builtin:exg");
}
