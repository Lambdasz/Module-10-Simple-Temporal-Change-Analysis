#![allow(dead_code)]

//! High-level functional pipeline combining observations, upstream plugin runs,
//! strict Module 7 tree-count validation, spatial polygon detection, and Module 3.4 / 11 contracts.

use std::collections::BTreeMap;
use std::path::Path;

use serde_json::json;
use thiserror::Error;
use uuid::Uuid;

use crate::analysis::{
    assess_spatial_comparability, bounds_for_observation, build_change_visualization, build_report,
    calculate_vegetation_change, classify_change_magnitude, compare_before_after,
    consecutive_windows, describe_analytical_results, detect_significant_change_areas,
    group_by_acquisition_date, identify_land_cover_changes, mask_from_image,
    observations_from_images, summarize_land_cover_transitions, summarize_magnitudes,
    ChangeMagnitudeEntry, ImageObservation, MagnitudeLevel, SkippedImage, SpatialChangeReport,
    TreeCountSummary, DEFAULT_SIGNIFICANCE_THRESHOLD,
};
use crate::errors::{CoverageError, SpatialChangeError, TemporalChangeError};
use crate::functions::{
    get_change_area_result, get_temporal_change_result, SpatialResultItem, SpatialResultPayload,
};
use crate::models::{
    Module11TemporalPayload, SessionComparisonReport, TimelineStepSummary, TypedMetricDelta,
};
use crate::services::land_cover_service::extract_session_land_cover_map;
use crate::services::tree_count_service::{
    evaluate_session_pair_trees, TreeEvaluationOutcome, TREE_DETECTION_PLUGIN_ID,
};
use crate::services::vegetation_service::{
    extract_session_vegetation_map, load_zonation_from_artifacts,
    resolve_coverage_with_plugin_fallback,
};
use crate::upstream::{LoadedProjectBundle, SessionRecord};

const MAX_COMPARABLE_SITE_DISTANCE_M: f64 = 5_000.0;

#[derive(Debug, Error)]
pub enum PipelineError {
    #[error("session '{0}' not found in project")]
    SessionNotFound(String),
    #[error("session '{0}' does not contain any timestamped analysis-ready images")]
    EmptySession(String),
    #[error("sessions belong to different projects")]
    CrossProjectMismatch,
    #[error(transparent)]
    Temporal(#[from] TemporalChangeError),
    #[error(transparent)]
    Coverage(#[from] CoverageError),
    #[error(transparent)]
    Spatial(#[from] SpatialChangeError),
}

/// Retains only shared keys between `before` and `after` maps, collecting unmatched labels. Pure.
pub fn intersect_location_maps<T: Clone>(
    before: &BTreeMap<String, T>,
    after: &BTreeMap<String, T>,
) -> (BTreeMap<String, T>, BTreeMap<String, T>, Vec<String>) {
    let shared_before: BTreeMap<String, T> = before
        .iter()
        .filter(|(k, _)| after.contains_key(*k))
        .map(|(k, v)| (k.clone(), v.clone()))
        .collect();
    let shared_after: BTreeMap<String, T> = after
        .iter()
        .filter(|(k, _)| before.contains_key(*k))
        .map(|(k, v)| (k.clone(), v.clone()))
        .collect();
    let unmatched: Vec<String> = before
        .keys()
        .filter(|k| !after.contains_key(*k))
        .chain(after.keys().filter(|k| !before.contains_key(*k)))
        .cloned()
        .collect();

    (shared_before, shared_after, unmatched)
}

fn validate_threshold(value: f64) -> Result<f64, PipelineError> {
    if !value.is_finite() {
        return Err(PipelineError::Temporal(
            TemporalChangeError::NonFiniteValue { value },
        ));
    }
    if value < 0.0 {
        return Err(PipelineError::Temporal(
            TemporalChangeError::NegativeThreshold { value },
        ));
    }
    Ok(value)
}

fn select_latest_observation(
    session: &SessionRecord,
) -> Result<(ImageObservation, Vec<SkippedImage>), PipelineError> {
    let collection = observations_from_images(&session.images);
    if collection.observations.is_empty() {
        return Err(PipelineError::EmptySession(session.id.clone()));
    }
    let periods = group_by_acquisition_date(&collection.observations);
    let latest = periods
        .into_iter()
        .next_back()
        .and_then(|mut p| p.observations.pop())
        .ok_or_else(|| PipelineError::EmptySession(session.id.clone()))?;
    Ok((latest, collection.skipped))
}

/// Compares two sessions from a loaded project bundle using modular Functional Rust pipelines.
pub fn compare_loaded_sessions(
    bundle: &LoadedProjectBundle,
    before_session_id: &str,
    after_session_id: &str,
    threshold: Option<f64>,
) -> Result<SessionComparisonReport, PipelineError> {
    let significance_threshold =
        validate_threshold(threshold.unwrap_or(DEFAULT_SIGNIFICANCE_THRESHOLD))?;

    let before_session = bundle
        .sessions
        .get(before_session_id)
        .ok_or_else(|| PipelineError::SessionNotFound(before_session_id.to_string()))?;
    let after_session = bundle
        .sessions
        .get(after_session_id)
        .ok_or_else(|| PipelineError::SessionNotFound(after_session_id.to_string()))?;

    if before_session.project_id != after_session.project_id {
        return Err(PipelineError::CrossProjectMismatch);
    }

    let (before_obs, mut skipped_images) = select_latest_observation(before_session)?;
    let (after_obs, mut after_skipped) = select_latest_observation(after_session)?;
    skipped_images.append(&mut after_skipped);

    let comparison = compare_before_after(before_obs, after_obs)?;
    let spatial_comparability = assess_spatial_comparability(
        &comparison.before,
        &comparison.after,
        MAX_COMPARABLE_SITE_DISTANCE_M,
    );

    let before_id_str = comparison.before.image_id.to_string();
    let after_id_str = comparison.after.image_id.to_string();

    let before_runs = bundle
        .plugin_runs_by_session
        .get(before_session_id)
        .map(Vec::as_slice)
        .unwrap_or(&[]);
    let after_runs = bundle
        .plugin_runs_by_session
        .get(after_session_id)
        .map(Vec::as_slice)
        .unwrap_or(&[]);

    let (before_coverage, before_coverage_source) =
        resolve_coverage_with_plugin_fallback(&comparison.before, before_runs)?;
    let (after_coverage, after_coverage_source) =
        resolve_coverage_with_plugin_fallback(&comparison.after, after_runs)?;

    let change = calculate_vegetation_change(
        before_coverage.coverage_percent,
        after_coverage.coverage_percent,
    )?;
    let magnitude = (change.change.abs() * 100.0).round() / 100.0;
    let magnitude_level = classify_change_magnitude(magnitude)?;

    // M10.5 Strict single-image representative Module 7 evaluation.
    let (
        tree_count_available,
        tree_count_unavailable_reason,
        tree_count_changes,
        tree_count_summary,
        tree_density_comparison,
        tree_metric_delta,
    ) = match evaluate_session_pair_trees(
        "Representative AOI",
        &before_id_str,
        before_runs,
        &after_id_str,
        after_runs,
    ) {
        TreeEvaluationOutcome::Available(bundle) => (
            true,
            None,
            bundle.changes,
            bundle.summary,
            bundle.density,
            Some(bundle.metric_delta),
        ),
        TreeEvaluationOutcome::Unavailable { reason } => (
            false,
            Some(reason),
            Vec::new(),
            TreeCountSummary::default(),
            None,
            None,
        ),
    };

    // M10.4 Land-Cover Change.
    let before_lc = extract_session_land_cover_map(before_session_id, before_runs, &[], &[]);
    let after_lc = extract_session_land_cover_map(after_session_id, after_runs, &[], &[]);
    let (shared_lc_before, shared_lc_after, lc_unmatched) =
        intersect_location_maps(&before_lc, &after_lc);
    let land_cover_available = !shared_lc_before.is_empty();
    let land_cover_changes = if land_cover_available {
        identify_land_cover_changes(&shared_lc_before, &shared_lc_after)?
    } else {
        Vec::new()
    };
    let land_cover_summary = summarize_land_cover_transitions(&land_cover_changes);

    // M10.6 & M10.7 Vegetation coverage per zone / plot.
    let before_veg = extract_session_vegetation_map(
        before_session_id,
        before_runs,
        &[],
        &[],
        load_zonation_from_artifacts(before_runs),
    );
    let after_veg = extract_session_vegetation_map(
        after_session_id,
        after_runs,
        &[],
        &[],
        load_zonation_from_artifacts(after_runs),
    );
    let (mut veg_before, mut veg_after, veg_unmatched) =
        intersect_location_maps(&before_veg, &after_veg);
    if veg_before.is_empty() {
        veg_before =
            BTreeMap::from([("Session Area".to_string(), before_coverage.coverage_percent)]);
        veg_after = BTreeMap::from([("Session Area".to_string(), after_coverage.coverage_percent)]);
    }

    let location_magnitudes =
        detect_significant_change_areas(&veg_before, &veg_after, significance_threshold)?;
    let raw_magnitudes: Vec<ChangeMagnitudeEntry> = location_magnitudes
        .iter()
        .map(|entry| entry.change.clone())
        .collect();
    let magnitude_summary = summarize_magnitudes(&raw_magnitudes);

    let contributing_plugins: Vec<String> = before_runs
        .iter()
        .chain(after_runs.iter())
        .filter(|r| r.plugin_id != TREE_DETECTION_PLUGIN_ID || tree_count_available)
        .map(|r| r.plugin_id.clone())
        .collect::<std::collections::BTreeSet<_>>()
        .into_iter()
        .collect();

    let unmatched_locations: Vec<String> = lc_unmatched
        .into_iter()
        .chain(veg_unmatched)
        .collect::<std::collections::BTreeSet<_>>()
        .into_iter()
        .collect();

    let summary =
        describe_analytical_results(&land_cover_changes, &tree_count_changes, Some(change));
    let visualization = build_change_visualization(
        comparison.before.file_path.clone(),
        comparison.after.file_path.clone(),
        land_cover_changes.clone(),
        tree_count_changes.clone(),
        Some(change),
    );

    let tree_delta_i32 = if tree_count_available {
        i32::try_from(tree_count_summary.net_change).unwrap_or(0)
    } else {
        0
    };
    let temporal_change_result = get_temporal_change_result(
        change.to_contract_json(),
        serde_json::to_value(&land_cover_summary.transitions).unwrap_or_else(|_| json!({})),
        tree_delta_i32,
    );

    let veg_direction = if change.change > 0.0 {
        "meningkat"
    } else if change.change < 0.0 {
        "menurun"
    } else {
        "tetap"
    };
    let module11_payload = Module11TemporalPayload {
        integration_status: "pending_external_confirmation".to_string(),
        vegetation_coverage: TypedMetricDelta {
            metric: "vegetation_coverage_percent".to_string(),
            unit: "percentage_points".to_string(),
            before: change.before,
            after: change.after,
            delta: change.change,
            direction: veg_direction.to_string(),
        },
        tree_count: tree_metric_delta,
        tree_density: tree_density_comparison.clone(),
        land_cover_transitions: land_cover_summary.transitions.clone(),
    };

    Ok(SessionComparisonReport {
        comparison_id: Uuid::new_v4().to_string(),
        before: comparison.before,
        after: comparison.after,
        interval_days: comparison.interval_days,
        spatial_comparability,
        before_coverage,
        after_coverage,
        change,
        magnitude,
        magnitude_level,
        significance_threshold,
        before_coverage_source,
        after_coverage_source,
        contributing_plugins,
        land_cover_available,
        land_cover_changes,
        land_cover_summary,
        tree_count_available,
        tree_count_unavailable_reason,
        tree_count_changes,
        tree_count_summary,
        tree_density_comparison,
        location_magnitudes,
        magnitude_summary,
        unmatched_locations,
        skipped_images,
        visualization,
        temporal_change_result,
        module11_payload,
        summary,
    })
}

/// Evaluates sequential changes across all active dated sessions using `consecutive_windows`.
pub fn compare_bundle_timeline(
    bundle: &LoadedProjectBundle,
    threshold: Option<f64>,
) -> Result<Vec<TimelineStepSummary>, PipelineError> {
    let significance_threshold =
        validate_threshold(threshold.unwrap_or(DEFAULT_SIGNIFICANCE_THRESHOLD))?;

    let mut dated_sessions = Vec::new();
    for session in bundle
        .sessions
        .values()
        .filter(|s| s.status == "active" && !s.images.is_empty())
    {
        if let Ok((obs, _)) = select_latest_observation(session) {
            let runs = bundle
                .plugin_runs_by_session
                .get(&session.id)
                .map(Vec::as_slice)
                .unwrap_or(&[]);
            if let Ok((cov, source)) = resolve_coverage_with_plugin_fallback(&obs, runs) {
                dated_sessions.push((session.clone(), obs, cov.coverage_percent, source));
            }
        }
    }

    dated_sessions.sort_by_key(|(_, obs, _, _)| obs.acquisition_date());
    dated_sessions.dedup_by_key(|(_, obs, _, _)| obs.acquisition_date());

    if dated_sessions.len() < 2 {
        return Ok(Vec::new());
    }

    consecutive_windows(&dated_sessions)
        .map(|(left, right)| {
            let (before_s, before_obs, before_pct, before_src) = left;
            let (after_s, after_obs, after_pct, after_src) = right;
            let veg = calculate_vegetation_change(*before_pct, *after_pct)?;
            let mag = (veg.change.abs() * 100.0).round() / 100.0;
            let level = classify_change_magnitude(mag)?;
            Ok(TimelineStepSummary {
                before_session_id: before_s.id.clone(),
                before_session_name: before_s.name.clone(),
                after_session_id: after_s.id.clone(),
                after_session_name: after_s.name.clone(),
                before_date: before_obs.acquisition_date().to_string(),
                after_date: after_obs.acquisition_date().to_string(),
                interval_days: (after_obs.acquisition_date() - before_obs.acquisition_date())
                    .num_days(),
                before_coverage_percent: *before_pct,
                after_coverage_percent: *after_pct,
                delta: veg.change,
                magnitude: mag,
                magnitude_level: level,
                significant: mag >= significance_threshold,
                before_source: before_src.clone(),
                after_source: after_src.clone(),
            })
        })
        .collect()
}

/// Detects georeferenced change areas and builds the Module 3.4 `SpatialResultPayload` contract.
pub fn detect_bundle_change_areas(
    bundle: &LoadedProjectBundle,
    before_session_id: &str,
    after_session_id: &str,
    min_area_m2: f64,
) -> Result<(SpatialChangeReport, SpatialResultPayload), PipelineError> {
    let before_session = bundle
        .sessions
        .get(before_session_id)
        .ok_or_else(|| PipelineError::SessionNotFound(before_session_id.to_string()))?;
    let after_session = bundle
        .sessions
        .get(after_session_id)
        .ok_or_else(|| PipelineError::SessionNotFound(after_session_id.to_string()))?;

    let (before_obs, _) = select_latest_observation(before_session)?;
    let (after_obs, _) = select_latest_observation(after_session)?;

    let before_bounds =
        bounds_for_observation(&before_obs).ok_or(SpatialChangeError::MissingGeoreference)?;
    let after_bounds =
        bounds_for_observation(&after_obs).ok_or(SpatialChangeError::MissingGeoreference)?;

    let before_mask = mask_from_image(Path::new(&before_obs.file_path), before_bounds)?;
    let after_mask = mask_from_image(Path::new(&after_obs.file_path), after_bounds)?;

    let layer_id = Uuid::new_v4().to_string();
    let layer_name = format!(
        "Vegetation Change {} -> {}",
        before_obs.acquisition_date(),
        after_obs.acquisition_date()
    );

    let level_label = |lvl: MagnitudeLevel| match lvl {
        MagnitudeLevel::Low => "rendah",
        MagnitudeLevel::Medium => "sedang",
        MagnitudeLevel::High => "tinggi",
    };

    let mut report = build_report(
        &before_mask,
        &after_mask,
        min_area_m2.max(0.0),
        level_label(MagnitudeLevel::Medium).to_string(),
        layer_id.clone(),
        layer_name.clone(),
    )?;
    let computed_level = classify_change_magnitude(report.changed_fraction_percent)?;
    report.magnitude_level = level_label(computed_level).to_string();
    report.before_mask_source = "builtin:exg".to_string();
    report.after_mask_source = "builtin:exg".to_string();

    let items: Vec<SpatialResultItem> = report
        .geojson
        .get("features")
        .and_then(serde_json::Value::as_array)
        .map(|arr| {
            arr.iter()
                .map(|feat| SpatialResultItem {
                    source: "temporal-change-analysis".to_string(),
                    geometry: feat.get("geometry").cloned().unwrap_or_else(|| json!({})),
                    properties: feat.get("properties").cloned().unwrap_or_else(|| json!({})),
                })
                .collect()
        })
        .unwrap_or_default();

    let contract_payload = get_change_area_result(layer_id, layer_name, items);

    Ok((report, contract_payload))
}
