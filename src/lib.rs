//! # Module 10: Simple Temporal Change Analysis (Functional Programming in Rust)
//!
//! Pure functional core + thin modular service shell for comparing multi-date aerial imagery
//! across observation periods in the **Aerial Analytics Platform**.
//!
//! ## Functional Programming Concepts Applied
//! - **Pure Functions & Immutability**: All analytical transforms in [`analysis`] and
//!   [`functions`] operate on immutable borrows (`&[T]`, `&BTreeMap<K, V>`) without side effects.
//! - **Algebraic Data Types & Pattern Matching**: Domain states and failure modes
//!   are modeled explicitly with `enum` (`SpatialComparability`, `MagnitudeLevel`,
//!   `TreeCountDirection`, `ObservationSkipReason`, `TemporalChangeError`, `TreeComparisonError`)
//!   and `Result`/`Option`.
//! - **Higher-Order Functions & Closures**: [`analysis::make_magnitude_classifier`]
//!   returns a parameterized closure (`impl Fn(f64) -> Result<MagnitudeLevel, _>`),
//!   and [`analysis::filter_areas_by`] accepts caller-supplied predicates.
//! - **Recursion & Custom Lifetimed Iterators**: [`analysis::consecutive_pairs`]
//!   demonstrates structural slice recursion, while [`analysis::ConsecutiveWindowIter`]
//!   implements zero-copy `Iterator` over borrowed slices `&'a [T]`.

pub mod analysis;
pub mod errors;
pub mod functions;
pub mod models;
pub mod services;
pub mod upstream;

pub use services::land_cover_service;
pub use services::pipeline_service as pipeline;
pub use services::tree_count_service;
pub use services::vegetation_service;
