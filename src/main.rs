//! CLI runner for Module 10: Simple Temporal Change Analysis (Rust).
//!
//! Executes the end-to-end Functional Rust pipeline against the sample imagery
//! and upstream Module 1.4 / Module 2 fixtures in `data/`.
//!
//! Usage:
//!   cargo run
//!   cargo run -- --json
//!   cargo run -- --before session-2026-01 --after session-2026-03 --threshold 15

use std::env;
use std::path::PathBuf;
use std::process::ExitCode;

use module_10_temporal_change::analysis::MagnitudeLevel;
use module_10_temporal_change::pipeline::{
    compare_bundle_timeline, compare_loaded_sessions, detect_bundle_change_areas,
};
use module_10_temporal_change::upstream::load_project_bundle;

fn level_en(level: MagnitudeLevel) -> &'static str {
    match level {
        MagnitudeLevel::Low => "Low",
        MagnitudeLevel::Medium => "Medium",
        MagnitudeLevel::High => "High",
    }
}

fn main() -> ExitCode {
    let args: Vec<String> = env::args().skip(1).collect();
    let emit_json = args.iter().any(|a| a == "--json");

    let before_id = args
        .windows(2)
        .find(|w| w[0] == "--before")
        .map(|w| w[1].clone())
        .unwrap_or_else(|| "session-2026-01".to_string());

    let after_id = args
        .windows(2)
        .find(|w| w[0] == "--after")
        .map(|w| w[1].clone())
        .unwrap_or_else(|| "session-2026-02".to_string());

    let threshold = args
        .windows(2)
        .find(|w| w[0] == "--threshold")
        .and_then(|w| w[1].parse::<f64>().ok())
        .unwrap_or(15.0);

    let base_dir = PathBuf::from(env!("CARGO_MANIFEST_DIR"));
    let sessions_path = base_dir.join("data/module1_sessions.json");
    let plugins_path = base_dir.join("data/module2_plugin_results.json");

    let bundle = match load_project_bundle(&base_dir, &sessions_path, &plugins_path) {
        Ok(loaded) => loaded,
        Err(err) => {
            eprintln!("Error loading project fixtures: {err}");
            return ExitCode::FAILURE;
        }
    };

    let report = match compare_loaded_sessions(&bundle, &before_id, &after_id, Some(threshold)) {
        Ok(res) => res,
        Err(err) => {
            eprintln!("Temporal comparison error: {err}");
            return ExitCode::FAILURE;
        }
    };

    let spatial = detect_bundle_change_areas(&bundle, &before_id, &after_id, 5.0).ok();
    let timeline = compare_bundle_timeline(&bundle, Some(threshold)).unwrap_or_default();

    if emit_json {
        let out = serde_json::json!({
            "project": bundle.project_name,
            "comparison": report,
            "module11Payload": report.module11_payload,
            "spatialChange": spatial.as_ref().map(|(rep, _)| rep),
            "timeline": timeline,
        });
        println!(
            "{}",
            serde_json::to_string_pretty(&out).unwrap_or_else(|_| "{}".to_string())
        );
        return ExitCode::SUCCESS;
    }

    println!("========================================================================");
    println!("  AERIAL ANALYTICS PLATFORM — TEMPORAL CHANGE ANALYSIS (RUST ENGINE)");
    println!("========================================================================");
    println!("Project          : {}", bundle.project_name);
    println!(
        "Session Pair     : {} ({}) -> {} ({})",
        before_id,
        report.before.acquisition_date(),
        after_id,
        report.after.acquisition_date()
    );
    println!("Interval         : {} days", report.interval_days);
    println!(
        "Vegetation Shift : {:.2}% -> {:.2}% ({:+.2} pp)",
        report.before_coverage.coverage_percent,
        report.after_coverage.coverage_percent,
        report.change.change
    );
    println!(
        "Overall Severity : {:.2} pp ({})",
        report.magnitude,
        level_en(report.magnitude_level)
    );
    println!(
        "Skipped Frames   : {} (filtered missing EXIF / non-ready)",
        report.skipped_images.len()
    );

    println!(
        "\n--- Zone Change Breakdown (Threshold: {:.1} pp) ---",
        report.significance_threshold
    );
    for entry in &report.location_magnitudes {
        println!(
            "  • {:<12} {:>5.1}% -> {:>5.1}% ({:+6.2} pp) | {:<6} | {}",
            entry.change.location_id,
            entry.change.before,
            entry.change.after,
            entry.change.change,
            level_en(entry.change.level),
            if entry.significant {
                "Significant"
            } else {
                "Minor"
            }
        );
    }

    if report.land_cover_available {
        println!(
            "\n--- Land Cover Transitions ({} / {} changed) ---",
            report.land_cover_summary.changed_count, report.land_cover_summary.total_locations
        );
        for lc in &report.land_cover_changes {
            println!(
                "  • {:<12} {} -> {}{}",
                lc.location_id,
                lc.before,
                lc.after,
                if lc.changed { " [CHANGED]" } else { "" }
            );
        }
    }

    if report.tree_count_available {
        println!(
            "\n--- Tree Crown Count Changes (Net: {:+} pohon) ---",
            report.tree_count_summary.net_change
        );
        for tc in &report.tree_count_changes {
            println!(
                "  • {:<18} {:>4} -> {:>4} ({:+4} {})",
                tc.location_id, tc.before, tc.after, tc.change, tc.unit
            );
        }
        if let Some(density) = &report.tree_density_comparison {
            println!(
                "  • Density          {:.2} -> {:.2} ({:+.2} {}) [area_differs: {}]",
                density.before_density,
                density.after_density,
                density.density_delta,
                density.unit,
                density.area_differs
            );
        }
    } else if let Some(reason) = &report.tree_count_unavailable_reason {
        println!("\n--- Tree Crown Count Changes (Unavailable) ---");
        println!("  • {reason}");
    }

    if let Some((sp, _)) = spatial {
        println!("\n--- Affected Spatial Footprint ---");
        println!(
            "  Gain Area: {:.1} m² | Loss Area: {:.1} m² | Affected: {:.1}% ({} polygons)",
            sp.gain_area_m2,
            sp.loss_area_m2,
            sp.changed_fraction_percent,
            sp.features.len()
        );
    }

    if !timeline.is_empty() {
        println!(
            "\n--- Multi-Date Project Trajectory ({} sequential steps) ---",
            timeline.len()
        );
        for step in &timeline {
            println!(
                "  • {} -> {} ({}d): {:.2}% -> {:.2}% ({:+.2} pp, {})",
                step.before_date,
                step.after_date,
                step.interval_days,
                step.before_coverage_percent,
                step.after_coverage_percent,
                step.delta,
                level_en(step.magnitude_level)
            );
        }
    }
    println!("========================================================================");

    ExitCode::SUCCESS
}
