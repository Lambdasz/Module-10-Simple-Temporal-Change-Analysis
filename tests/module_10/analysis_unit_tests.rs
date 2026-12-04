use std::collections::BTreeMap;

use chrono::{NaiveDate, NaiveDateTime};
use image::{Rgb, RgbImage};
use serde_json::json;
use uuid::Uuid;

use module_10_temporal_change::analysis::{
    assess_spatial_comparability, bounds_for_observation, build_change_visualization, build_report,
    calculate_change_magnitudes, calculate_tree_count_changes, calculate_vegetation_change,
    changed_areas, classify_change_magnitude, compare_before_after, consecutive_pairs,
    consecutive_windows, coverage_from_image_path, coverage_from_rgb, describe_analytical_results,
    detect_significant_change_areas, diff_masks, filter_areas_by, group_by_acquisition_date,
    identify_land_cover_changes, intersect_bounds, make_magnitude_classifier,
    observations_from_images, resample_nearest, significant_areas,
    summarize_land_cover_transitions, summarize_magnitudes, summarize_tree_count_changes,
    ImageObservation, LandCoverChange, MagnitudeDirection, MagnitudeLevel, ObservationSkipReason,
    SpatialComparability, TreeCountChange, TreeCountDirection, VegetationMask,
    DEFAULT_SIGNIFICANCE_THRESHOLD,
};
use module_10_temporal_change::errors::TemporalChangeError;
use module_10_temporal_change::functions::{
    get_change_area_result, get_temporal_change_result, SpatialResultItem,
};
use module_10_temporal_change::models::change_result::DensityUnit;
use module_10_temporal_change::upstream::Image;

fn dt(year: i32, month: u32, day: u32, hour: u32) -> NaiveDateTime {
    NaiveDate::from_ymd_opt(year, month, day)
        .and_then(|d| d.and_hms_opt(hour, 0, 0))
        .expect("valid date")
}

fn obs(path: &str, day: u32, hour: u32) -> ImageObservation {
    ImageObservation::new(Uuid::new_v4(), path, dt(2026, 1, day, hour))
}

#[test]
fn referential_transparency_and_antisymmetry_hold_for_vegetation_change() {
    let forward = calculate_vegetation_change(42.5, 67.0).expect("valid percentages");
    let forward_repeat = calculate_vegetation_change(42.5, 67.0).expect("valid percentages");
    let reverse = calculate_vegetation_change(67.0, 42.5).expect("valid percentages");

    assert_eq!(forward, forward_repeat);
    assert!((forward.change + reverse.change).abs() < 1e-12);
    assert!(matches!(
        calculate_vegetation_change(125.0, 50.0),
        Err(TemporalChangeError::CoverageOutOfRange { .. })
    ));
}

#[test]
fn higher_order_closure_classifier_and_generic_filter_compose_cleanly() {
    let classifier = make_magnitude_classifier(8.0, 22.0).expect("valid thresholds");
    assert_eq!(classifier(5.0).unwrap(), MagnitudeLevel::Low);
    assert_eq!(classifier(15.0).unwrap(), MagnitudeLevel::Medium);
    assert_eq!(classifier(25.0).unwrap(), MagnitudeLevel::High);
    assert_eq!(
        classify_change_magnitude(20.0).unwrap(),
        MagnitudeLevel::High
    );

    let before = BTreeMap::from([
        ("plot-1".to_string(), 60.0),
        ("plot-2".to_string(), 50.0),
        ("plot-3".to_string(), 80.0),
    ]);
    let after = BTreeMap::from([
        ("plot-1".to_string(), 78.0),
        ("plot-2".to_string(), 52.0),
        ("plot-3".to_string(), 54.0),
    ]);

    let mags = calculate_change_magnitudes(&before, &after).expect("mags");
    assert_eq!(mags[2].direction, MagnitudeDirection::Decreased);
    let summary = summarize_magnitudes(&mags);
    assert_eq!(summary.high_count, 2);

    let areas = detect_significant_change_areas(&before, &after, DEFAULT_SIGNIFICANCE_THRESHOLD)
        .expect("matched maps");
    assert_eq!(significant_areas(&areas).len(), 2);
    let losses = filter_areas_by(&areas, |area| area.significant && area.change.change < 0.0);
    assert_eq!(losses.len(), 1);
    assert_eq!(losses[0].change.location_id, "plot-3");
}

#[test]
fn recursive_pairs_match_zero_copy_lifetime_window_iterator() {
    let dates = vec!["2026-01-10", "2026-02-10", "2026-03-15", "2026-04-01"];
    let from_recursion = consecutive_pairs(&dates);
    let from_iter: Vec<(&str, &str)> = consecutive_windows(&dates).map(|(a, b)| (*a, *b)).collect();

    assert_eq!(from_recursion, from_iter);
    assert_eq!(from_iter.len(), 3);
}

#[test]
fn groups_observations_filters_skipped_images_and_checks_comparability() {
    let raw_img = Image {
        id: Uuid::new_v4(),
        session_id: Uuid::nil(),
        file_path: "/raw.dng".into(),
        location_lat: Some(-1.15),
        location_lon: Some(116.86),
        captured_at: Some(dt(2026, 1, 10, 8)),
        gps_altitude_m: Some(120.0),
        width: Some(600),
        height: Some(400),
        format: Some("dng".into()),
        make: None,
        camera_model: None,
        analysis_ready: Some(false),
    };
    let undated_img = Image {
        id: Uuid::new_v4(),
        file_path: "/undated.jpg".into(),
        captured_at: None,
        analysis_ready: Some(true),
        ..raw_img.clone()
    };
    let ready_img = Image {
        id: Uuid::new_v4(),
        file_path: "/ready.jpg".into(),
        captured_at: Some(dt(2026, 1, 12, 9)),
        analysis_ready: Some(true),
        ..raw_img.clone()
    };

    let partitioned = observations_from_images(&[raw_img, undated_img, ready_img]);
    assert_eq!(partitioned.observations.len(), 1);
    assert_eq!(partitioned.skipped.len(), 2);
    assert_eq!(
        partitioned.skipped[0].reason,
        ObservationSkipReason::NotAnalysisReady
    );
    assert_eq!(
        partitioned.skipped[1].reason,
        ObservationSkipReason::MissingCaptureTime
    );

    let grouped = group_by_acquisition_date(&[obs("/b.jpg", 20, 9), obs("/a.jpg", 10, 8)]);
    assert_eq!(grouped.len(), 2);
    assert!(compare_before_after(obs("/a.jpg", 10, 8), obs("/b.jpg", 20, 9)).is_ok());
    assert!(matches!(
        compare_before_after(obs("/b.jpg", 20, 9), obs("/a.jpg", 10, 8)),
        Err(TemporalChangeError::NonChronologicalPeriods { .. })
    ));

    let g1 = obs("/g1.jpg", 1, 8).with_metadata(Some(-1.15), Some(116.86), Some(100.0), None, None);
    let g2 =
        obs("/g2.jpg", 2, 8).with_metadata(Some(-1.1501), Some(116.8601), Some(100.0), None, None);
    assert!(matches!(
        assess_spatial_comparability(&g1, &g2, 5000.0),
        SpatialComparability::Comparable { .. }
    ));
}

#[test]
fn measures_exg_coverage_land_cover_tree_pohon_unit_and_density_conversions() {
    let dir = tempfile::tempdir().expect("tempdir");
    let png_path = dir.path().join("sample.png");
    let mut img = RgbImage::new(4, 1);
    img.put_pixel(0, 0, Rgb([0, 210, 0]));
    img.put_pixel(1, 0, Rgb([0, 210, 0]));
    img.put_pixel(2, 0, Rgb([210, 0, 0]));
    img.put_pixel(3, 0, Rgb([210, 0, 0]));
    img.save(&png_path).expect("save png");

    let cov = coverage_from_image_path(&png_path).expect("exg");
    assert!((cov.coverage_percent - 50.0).abs() < 1e-6);
    assert!(coverage_from_rgb(&[]).is_err());

    let lc = identify_land_cover_changes(
        &BTreeMap::from([("p1".into(), "Hutan".into())]),
        &BTreeMap::from([("p1".into(), "Semak".into())]),
    )
    .expect("lc");
    assert_eq!(changed_areas(&lc).len(), 1);
    assert_eq!(
        summarize_land_cover_transitions(&lc)
            .transitions
            .get("Hutan_to_Semak"),
        Some(&1)
    );

    let tc = calculate_tree_count_changes(
        &BTreeMap::from([("p1".into(), 100)]),
        &BTreeMap::from([("p1".into(), 85)]),
    )
    .expect("tc");
    assert_eq!(tc[0].unit, "pohon");
    assert_eq!(tc[0].direction, TreeCountDirection::Decreased);
    assert_eq!(summarize_tree_count_changes(&tc).net_change, -15);

    let ha = DensityUnit::parse("per_ha").expect("per_ha");
    let m2 = DensityUnit::parse("per_m2").expect("per_m2");
    assert!((DensityUnit::convert(250.0, ha, m2) - 0.025).abs() < 1e-6);
}

#[test]
fn computes_spatial_masks_contracts_and_visualization() {
    let o = obs("/geo.jpg", 1, 9).with_metadata(
        Some(-1.15),
        Some(116.86),
        Some(100.0),
        Some(400),
        Some(300),
    );
    let bounds = bounds_for_observation(&o).expect("bounds");
    assert!(intersect_bounds(&bounds, &bounds).is_some());

    let before = VegetationMask {
        width: 2,
        height: 2,
        bounds: [0.0, 0.0, 0.002, 0.002],
        data: vec![1, 0, 0, 0],
    };
    let after = VegetationMask {
        width: 2,
        height: 2,
        bounds: [0.0, 0.0, 0.002, 0.002],
        data: vec![0, 1, 0, 0],
    };
    assert_eq!(resample_nearest(&before, before.bounds, 2, 2), before.data);
    let diff = diff_masks(&before, &after).expect("diff");
    assert_eq!(diff.gain_pixels, 1);
    assert_eq!(diff.loss_pixels, 1);

    let report = build_report(
        &before,
        &after,
        1.0,
        "tinggi".into(),
        "l1".into(),
        "Layer".into(),
    )
    .expect("report");
    assert!(!report.features.is_empty());

    let spatial_contract = get_change_area_result(
        "l1".into(),
        "Layer".into(),
        vec![SpatialResultItem {
            source: "l1".into(),
            geometry: json!({"type": "Polygon"}),
            properties: json!({"area_m2": 50}),
        }],
    );
    assert_eq!(spatial_contract.display_preference.display_type, "polygon");
    assert_eq!(
        get_temporal_change_result(json!({}), json!({}), -5).tree_count_delta,
        -5
    );

    let viz = build_change_visualization(
        "/b.jpg",
        "/a.jpg",
        vec![LandCoverChange {
            location_id: "loc".into(),
            before: "A".into(),
            after: "B".into(),
            changed: true,
        }],
        vec![TreeCountChange {
            location_id: "loc".into(),
            before: 10,
            after: 12,
            change: 2,
            direction: TreeCountDirection::Increased,
            unit: "pohon".into(),
        }],
        None,
    );
    let summary = describe_analytical_results(&viz.land_cover, &viz.tree_count, None);
    assert!(summary.tree_count_changes[0].contains("+2 pohon"));
}
