#![allow(dead_code)]

//! Vegetation coverage resolution (Module 5.1 / 4.x plugins with ExG fallback).

use std::collections::BTreeMap;
use std::path::Path;

use serde_json::Value;

use crate::analysis::{coverage_from_image_path, ImageObservation, VegetationCoverage};
use crate::errors::CoverageError;
use crate::upstream::{ImagePluginResult, IndicatorRecord, PlotRecord};

/// Allowed plugin sources for vegetation coverage percentage (excludes `mock_rust`).
const VEGETATION_PLUGIN_IDS: [&str; 3] = [
    "vegetation-coverage-analytics",
    "rgb-vegetation-detection",
    "rgb-landcover-classification",
];

/// Parses a Module 5.1 `coverage_zonation` or `plot_coverage` GeoJSON FeatureCollection. Pure.
pub fn parse_zonation_geojson(geojson: &Value) -> BTreeMap<String, f64> {
    let Some(features) = geojson.get("features").and_then(Value::as_array) else {
        return BTreeMap::new();
    };

    features
        .iter()
        .filter_map(|feature| {
            let props = feature.get("properties")?.as_object()?;
            let id = ["plot_name", "plot_id", "cell_id", "id"]
                .iter()
                .find_map(|k| props.get(*k).and_then(Value::as_str))?
                .trim();
            if id.is_empty() {
                return None;
            }
            let pct = ["coverage_percentage", "vegetation_coverage_pct", "coverage"]
                .iter()
                .find_map(|k| props.get(*k).and_then(Value::as_f64))?;
            (pct.is_finite() && (0.0..=100.0).contains(&pct))
                .then(|| (id.to_string(), pct.clamp(0.0, 100.0)))
        })
        .collect()
}

/// Reads a zonation GeoJSON artifact referenced by Module 5.1 runs. I/O helper.
pub fn load_zonation_from_artifacts(runs: &[ImagePluginResult]) -> BTreeMap<String, f64> {
    for run in runs {
        let Some(artifacts) = run.artifacts.as_object() else {
            continue;
        };
        for key in ["plot_coverage", "coverage_zonation"] {
            let Some(path_str) = artifacts
                .get(key)
                .and_then(|a| a.get("file_path"))
                .and_then(Value::as_str)
            else {
                continue;
            };
            if let Ok(text) = std::fs::read_to_string(Path::new(path_str)) {
                if let Ok(json_val) = serde_json::from_str::<Value>(&text) {
                    let parsed = parse_zonation_geojson(&json_val);
                    if !parsed.is_empty() {
                        return parsed;
                    }
                }
            }
        }
    }
    BTreeMap::new()
}

/// Extracts per-location vegetation percentages for one session. Pure.
pub fn extract_session_vegetation_map(
    session_id: &str,
    runs: &[ImagePluginResult],
    plots: &[PlotRecord],
    indicators: &[IndicatorRecord],
    zonation_cells: BTreeMap<String, f64>,
) -> BTreeMap<String, f64> {
    let session_plots: BTreeMap<String, String> = plots
        .iter()
        .filter(|plot| plot.session_id.as_deref() == Some(session_id))
        .map(|plot| (plot.id.clone(), plot.name.clone()))
        .collect();

    let mut veg_map: BTreeMap<String, f64> = indicators
        .iter()
        .filter_map(|ind| {
            let label = session_plots.get(&ind.plot_id)?;
            matches!(
                ind.indicator.as_str(),
                "coverage_percentage" | "vegetation_coverage_pct"
            )
            .then_some(())?;
            let val = ind
                .value
                .filter(|v| v.is_finite() && (0.0..=100.0).contains(v))?;
            Some((label.clone(), val))
        })
        .collect();

    if veg_map.is_empty() && !zonation_cells.is_empty() {
        veg_map = zonation_cells;
    }

    if veg_map.is_empty() {
        for run in runs {
            if !VEGETATION_PLUGIN_IDS.contains(&run.plugin_id.as_str()) {
                continue;
            }
            if let Some(by_loc) = run
                .metrics
                .get("vegetation_coverage_by_location")
                .and_then(Value::as_object)
            {
                for (loc, val) in by_loc {
                    if let Some(pct) = val
                        .as_f64()
                        .filter(|v| v.is_finite() && (0.0..=100.0).contains(v))
                    {
                        veg_map.entry(loc.clone()).or_insert(pct);
                    }
                }
            }
        }
    }

    veg_map
}

/// Resolves whole-image vegetation coverage from allowed plugin runs matching `obs.image_id`
/// or falls back to direct Excess Green (ExG) pixel classification.
pub fn resolve_coverage_with_plugin_fallback(
    obs: &ImageObservation,
    runs: &[ImagePluginResult],
) -> Result<(VegetationCoverage, String), CoverageError> {
    let expected_id = obs.image_id.to_string();
    if let Some((plugin_id, pct)) = runs.iter().find_map(|run| {
        if run.image_id != expected_id || !VEGETATION_PLUGIN_IDS.contains(&run.plugin_id.as_str()) {
            return None;
        }
        [
            "coverage_percentage",
            "vegetation_coverage_pct",
            "vegetation_pct",
        ]
        .iter()
        .find_map(|k| run.metrics.get(*k).and_then(Value::as_f64))
        .filter(|v| v.is_finite() && (0.0..=100.0).contains(v))
        .map(|pct| (run.plugin_id.clone(), pct))
    }) {
        return Ok((
            VegetationCoverage {
                sampled_pixels: 0,
                vegetation_pixels: 0,
                coverage_percent: pct,
            },
            format!("plugin:{plugin_id}"),
        ));
    }

    let measured = coverage_from_image_path(Path::new(&obs.file_path))?;
    Ok((measured, "builtin:exg".to_string()))
}
