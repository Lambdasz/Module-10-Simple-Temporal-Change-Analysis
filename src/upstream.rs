//! Upstream data record types mirroring Module 1.4 (`Session`, `Image`),
//! Module 2 (`ImagePluginResult`), and Module 9 (`PlotRecord`, `IndicatorRecord`)
//! schemas from `Aerial-Analytics-Platform`.

use std::collections::BTreeMap;
use std::path::Path;

use chrono::NaiveDateTime;
use serde::{Deserialize, Serialize};
use serde_json::Value;
use thiserror::Error;
use uuid::Uuid;

/// Deterministic helper converting arbitrary string IDs into `Uuid` when fixture
/// JSONs use human-readable IDs (e.g. `"img-20260110-001"`), while preserving
/// canonical UUID strings unchanged.
pub fn parse_or_hash_uuid(raw: &str) -> Uuid {
    if let Ok(parsed) = Uuid::parse_str(raw) {
        return parsed;
    }
    let mut h1: u64 = 0xcbf2_9ce4_8422_2325;
    let mut h2: u64 = 0x8422_2325_cbf2_9ce4;
    for (idx, byte) in raw.bytes().enumerate() {
        if idx % 2 == 0 {
            h1 ^= u64::from(byte);
            h1 = h1.wrapping_mul(0x0000_0100_0000_01b3);
        } else {
            h2 ^= u64::from(byte);
            h2 = h2.wrapping_mul(0x0000_0100_0000_01b3);
        }
    }
    Uuid::from_u64_pair(h1, h2)
}

/// Module 1.4 stored image row.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct Image {
    pub id: Uuid,
    pub session_id: Uuid,
    pub file_path: String,
    pub location_lat: Option<f64>,
    pub location_lon: Option<f64>,
    pub captured_at: Option<NaiveDateTime>,
    pub gps_altitude_m: Option<f64>,
    pub width: Option<u32>,
    pub height: Option<u32>,
    pub format: Option<String>,
    pub make: Option<String>,
    pub camera_model: Option<String>,
    pub analysis_ready: Option<bool>,
}

/// Module 1.4 flight session row.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct SessionRecord {
    pub id: String,
    pub project_id: String,
    pub name: String,
    pub date_start: String,
    pub date_end: Option<String>,
    pub status: String,
    pub images: Vec<Image>,
}

/// Module 2 stored per-image plugin execution result (`plugin_image_result`).
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ImagePluginResult {
    pub id: String,
    pub image_id: String,
    pub session_id: Option<String>,
    pub plugin_id: String,
    pub execution_id: Option<String>,
    pub metrics: Value,
    #[serde(default)]
    pub artifacts: Value,
    pub created_at: String,
}

/// Module 9 spatial plot record (`plot`).
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct PlotRecord {
    pub id: String,
    pub project_id: String,
    pub session_id: Option<String>,
    pub name: String,
    pub geometry_json: String,
    pub area_m2: f64,
}

/// Module 9 per-plot indicator record (`plot_indicator`).
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct IndicatorRecord {
    pub id: String,
    pub plot_id: String,
    pub plugin_id: String,
    pub indicator: String,
    pub value: Option<f64>,
    pub text_value: Option<String>,
    pub unit: Option<String>,
}

#[derive(Debug, Error)]
pub enum FixtureLoadError {
    #[error("failed to read fixture '{path}': {source}")]
    Io {
        path: String,
        #[source]
        source: std::io::Error,
    },
    #[error("failed to parse JSON fixture '{path}': {source}")]
    Json {
        path: String,
        #[source]
        source: serde_json::Error,
    },
}

#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase")]
struct RawImageDto {
    id: String,
    session_id: String,
    file_path: String,
    location_lat: Option<f64>,
    location_lon: Option<f64>,
    captured_at: Option<String>,
    gps_altitude_m: Option<f64>,
    width: Option<u32>,
    height: Option<u32>,
    format: Option<String>,
    make: Option<String>,
    camera_model: Option<String>,
    analysis_ready: Option<bool>,
}

#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase")]
struct RawSessionDto {
    id: String,
    project_id: String,
    name: String,
    date_start: String,
    date_end: Option<String>,
    status: String,
    images: Vec<RawImageDto>,
}

#[derive(Debug, Deserialize)]
struct RawSessionsFile {
    #[serde(rename = "projectId")]
    project_id: String,
    project_name: Option<String>,
    sessions: BTreeMap<String, RawSessionDto>,
}

#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase")]
struct RawSessionPluginsDto {
    #[serde(default)]
    plugin_runs: Vec<ImagePluginResult>,
}

#[derive(Debug, Deserialize)]
struct RawPluginsFile {
    plugin_results: BTreeMap<String, RawSessionPluginsDto>,
}

/// Loaded project bundle from `module1_sessions.json` and `module2_plugin_results.json`.
#[derive(Debug, Clone)]
pub struct LoadedProjectBundle {
    pub project_id: String,
    pub project_name: String,
    pub sessions: BTreeMap<String, SessionRecord>,
    pub plugin_runs_by_session: BTreeMap<String, Vec<ImagePluginResult>>,
}

fn parse_optional_datetime(raw: Option<&str>) -> Option<NaiveDateTime> {
    let text = raw?.trim();
    NaiveDateTime::parse_from_str(text, "%Y-%m-%dT%H:%M:%S")
        .or_else(|_| NaiveDateTime::parse_from_str(text, "%Y-%m-%d %H:%M:%S"))
        .ok()
}

/// Loads `module1_sessions.json` and `module2_plugin_results.json` from disk, resolving
/// relative image and artifact paths against `base_dir`.
pub fn load_project_bundle(
    base_dir: &Path,
    sessions_json_path: &Path,
    plugins_json_path: &Path,
) -> Result<LoadedProjectBundle, FixtureLoadError> {
    let sessions_raw =
        std::fs::read_to_string(sessions_json_path).map_err(|source| FixtureLoadError::Io {
            path: sessions_json_path.display().to_string(),
            source,
        })?;
    let parsed_sessions: RawSessionsFile =
        serde_json::from_str(&sessions_raw).map_err(|source| FixtureLoadError::Json {
            path: sessions_json_path.display().to_string(),
            source,
        })?;

    let plugins_raw =
        std::fs::read_to_string(plugins_json_path).map_err(|source| FixtureLoadError::Io {
            path: plugins_json_path.display().to_string(),
            source,
        })?;
    let parsed_plugins: RawPluginsFile =
        serde_json::from_str(&plugins_raw).map_err(|source| FixtureLoadError::Json {
            path: plugins_json_path.display().to_string(),
            source,
        })?;

    let sessions = parsed_sessions
        .sessions
        .into_iter()
        .map(|(session_key, dto)| {
            let session_uuid = parse_or_hash_uuid(&dto.id);
            let images = dto
                .images
                .into_iter()
                .map(|img| {
                    let resolved_path = base_dir.join(&img.file_path);
                    Image {
                        id: parse_or_hash_uuid(&img.id),
                        session_id: parse_or_hash_uuid(&img.session_id).max(session_uuid),
                        file_path: resolved_path.to_string_lossy().to_string(),
                        location_lat: img.location_lat,
                        location_lon: img.location_lon,
                        captured_at: parse_optional_datetime(img.captured_at.as_deref()),
                        gps_altitude_m: img.gps_altitude_m,
                        width: img.width,
                        height: img.height,
                        format: img.format,
                        make: img.make,
                        camera_model: img.camera_model,
                        analysis_ready: img.analysis_ready,
                    }
                })
                .collect();

            (
                session_key,
                SessionRecord {
                    id: dto.id,
                    project_id: dto.project_id,
                    name: dto.name,
                    date_start: dto.date_start,
                    date_end: dto.date_end,
                    status: dto.status,
                    images,
                },
            )
        })
        .collect();

    let plugin_runs_by_session = parsed_plugins
        .plugin_results
        .into_iter()
        .map(|(session_id, entry)| {
            let runs = entry
                .plugin_runs
                .into_iter()
                .map(|mut run| {
                    run.image_id = parse_or_hash_uuid(&run.image_id).to_string();
                    if let Some(artifacts) = run.artifacts.as_object_mut() {
                        for key in ["plot_coverage", "coverage_zonation", "vegetation_mask"] {
                            if let Some(file_val) =
                                artifacts.get_mut(key).and_then(|v| v.get_mut("file_path"))
                            {
                                if let Some(rel) = file_val.as_str() {
                                    let resolved = base_dir.join(rel);
                                    if resolved.exists() {
                                        *file_val =
                                            Value::String(resolved.to_string_lossy().into_owned());
                                    }
                                }
                            }
                        }
                    }
                    run
                })
                .collect();
            (session_id, runs)
        })
        .collect();

    Ok(LoadedProjectBundle {
        project_id: parsed_sessions.project_id,
        project_name: parsed_sessions
            .project_name
            .unwrap_or_else(|| "Aerial Monitoring Project".to_string()),
        sessions,
        plugin_runs_by_session,
    })
}
