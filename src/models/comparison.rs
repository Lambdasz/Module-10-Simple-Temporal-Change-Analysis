#![allow(dead_code)]

//! Domain models for observations and comparison reports in standalone Module 10.

use serde::Serialize;
use uuid::Uuid;

use crate::analysis::{
    AnalysisSummary, ChangeVisualization, ImageObservation, LandCoverChange, LandCoverSummary,
    MagnitudeLevel, MagnitudeSummary, ObservationPeriod, SignificantChangeArea, SkippedImage,
    SpatialComparability, TreeCountChange, TreeCountSummary, VegetationCoverage,
    VegetationCoverageChange,
};
use crate::functions::TemporalChangeResult;
use crate::models::change_result::{Module11TemporalPayload, TreeDensityComparison};

/// 10.1 Multi-Date Image Management: a session's images grouped per date.
#[derive(Debug, Clone, PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct SessionObservationPeriods {
    pub session_id: Uuid,
    pub periods: Vec<ObservationPeriod>,
    pub skipped: Vec<SkippedImage>,
}

/// 10.3 Vegetation coverage change within a single multi-date session.
#[derive(Debug, Clone, PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct VegetationChangeReport {
    pub before: ImageObservation,
    pub after: ImageObservation,
    pub interval_days: i64,
    pub spatial_comparability: SpatialComparability,
    pub before_coverage: VegetationCoverage,
    pub after_coverage: VegetationCoverage,
    pub change: VegetationCoverageChange,
}

/// Complete cross-session comparison result (M10.1–M10.8 + Module 7 & Module 11 contracts).
#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct SessionComparisonReport {
    pub comparison_id: String,
    pub before: ImageObservation,
    pub after: ImageObservation,
    pub interval_days: i64,
    pub spatial_comparability: SpatialComparability,
    pub before_coverage: VegetationCoverage,
    pub after_coverage: VegetationCoverage,
    pub change: VegetationCoverageChange,
    pub magnitude: f64,
    pub magnitude_level: MagnitudeLevel,
    pub significance_threshold: f64,
    pub before_coverage_source: String,
    pub after_coverage_source: String,
    pub contributing_plugins: Vec<String>,
    pub land_cover_available: bool,
    pub land_cover_changes: Vec<LandCoverChange>,
    pub land_cover_summary: LandCoverSummary,
    pub tree_count_available: bool,
    pub tree_count_unavailable_reason: Option<String>,
    pub tree_count_changes: Vec<TreeCountChange>,
    pub tree_count_summary: TreeCountSummary,
    pub tree_density_comparison: Option<TreeDensityComparison>,
    pub location_magnitudes: Vec<SignificantChangeArea>,
    pub magnitude_summary: MagnitudeSummary,
    pub unmatched_locations: Vec<String>,
    pub skipped_images: Vec<SkippedImage>,
    pub visualization: ChangeVisualization,
    pub temporal_change_result: TemporalChangeResult,
    pub module11_payload: Module11TemporalPayload,
    pub summary: AnalysisSummary,
}

/// One consecutive step in a multi-session project timeline.
#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct TimelineStepSummary {
    pub before_session_id: String,
    pub before_session_name: String,
    pub after_session_id: String,
    pub after_session_name: String,
    pub before_date: String,
    pub after_date: String,
    pub interval_days: i64,
    pub before_coverage_percent: f64,
    pub after_coverage_percent: f64,
    pub delta: f64,
    pub magnitude: f64,
    pub magnitude_level: MagnitudeLevel,
    pub significant: bool,
    pub before_source: String,
    pub after_source: String,
}
