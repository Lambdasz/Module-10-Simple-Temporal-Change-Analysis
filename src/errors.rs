#![allow(dead_code)]

//! Unified domain error types for standalone Module 10.

use chrono::NaiveDateTime;
use thiserror::Error;

/// Errors produced by pure temporal change calculations.
#[derive(Debug, Error, PartialEq)]
pub enum TemporalChangeError {
    #[error("tidak ada citra yang dapat dianalisis")]
    EmptyObservations,

    #[error("jumlah periode pengamatan kurang dari dua (ditemukan {found})")]
    InsufficientPeriods { found: usize },

    #[error("waktu 'after' ({after}) harus lebih akhir daripada 'before' ({before})")]
    NonChronologicalPeriods {
        before: NaiveDateTime,
        after: NaiveDateTime,
    },

    #[error("nilai {value} bukan angka yang valid")]
    NonFiniteValue { value: f64 },

    #[error("nilai tutupan vegetasi {value}% di luar rentang 0-100%")]
    CoverageOutOfRange { value: f64 },

    #[error(
        "lokasi pada kedua periode harus sama (hanya di before: {only_before:?}, hanya di after: {only_after:?})"
    )]
    MismatchedLocations {
        only_before: Vec<String>,
        only_after: Vec<String>,
    },

    #[error(
        "nilai pengamatan untuk lokasi '{location_id}' tidak boleh negatif (ditemukan {value})"
    )]
    NegativeObservationValue { location_id: String, value: f64 },

    #[error("magnitude tidak boleh negatif (ditemukan {value})")]
    NegativeMagnitude { value: f64 },

    #[error("threshold tidak boleh negatif (ditemukan {value})")]
    NegativeThreshold { value: f64 },

    #[error(
        "batas klasifikasi magnitude tidak valid (medium {medium} harus >= 0 dan <= high {high})"
    )]
    InvalidMagnitudeThresholds { medium: f64, high: f64 },
}

/// Errors produced while validating and comparing Module 7 (`tree-detection-counting`) runs.
#[derive(Debug, Clone, Error, PartialEq)]
pub enum TreeComparisonError {
    #[error(
        "no '{plugin_id}' result recorded for {side} image '{image_id}'",
        plugin_id = "tree-detection-counting"
    )]
    MissingResult {
        side: &'static str,
        image_id: String,
    },

    #[error("{side} tree detection run has non-success execution_status '{status}' (ignored)")]
    NonSuccessStatus { side: &'static str, status: String },

    #[error(
        "{side} tree detection run used '{detector}' placeholder detector (ignored)",
        detector = "stub"
    )]
    StubDetectorRejected { side: &'static str },

    #[error("{side} tree detection metric '{field}' is missing or invalid")]
    InvalidMetric {
        side: &'static str,
        field: &'static str,
    },

    #[error("tree detection model mismatch between Before ('{before}') and After ('{after}')")]
    ModelMismatch { before: String, after: String },

    #[error(
        "tree detection confidence_threshold mismatch between Before ({before:.2}) and After ({after:.2})"
    )]
    ConfidenceThresholdMismatch { before: f64, after: f64 },

    #[error("unsupported tree_density_unit '{unit}' (expected 'per_ha' or 'per_m2')")]
    UnsupportedDensityUnit { unit: String },
}

/// Errors produced while measuring pixel-based vegetation coverage.
#[derive(Debug, Error)]
pub enum CoverageError {
    #[error("gagal membaca citra '{path}': {source}")]
    ReadImage {
        path: String,
        #[source]
        source: image::ImageError,
    },

    #[error("citra tidak memiliki piksel RGB")]
    EmptyImage,
}

/// Errors produced during spatial change detection.
#[derive(Debug, Error)]
pub enum SpatialChangeError {
    #[error("gagal membaca citra '{path}': {source}")]
    ReadImage {
        path: String,
        #[source]
        source: image::ImageError,
    },
    #[error("citra tidak memiliki piksel")]
    EmptyImage,
    #[error("observasi tidak memiliki GPS dan/atau altitude, tidak bisa dipetakan")]
    MissingGeoreference,
    #[error("kedua citra tidak saling bertampalan (bounds tidak beririsan)")]
    NoOverlap,
}

/// Combined error for single-session vegetation change analysis.
#[derive(Debug, Error)]
pub enum VegetationAnalysisError {
    #[error(transparent)]
    Temporal(#[from] TemporalChangeError),

    #[error(transparent)]
    Coverage(#[from] CoverageError),
}
