# Module 10 — Simple Temporal Change Analysis (Functional Programming in Rust)

Implementasi **Module 10: Simple Temporal Change Analysis** dalam bahasa **Rust** (dengan arsitektur *Pure Functional Core, Thin Modular Services & CLI/Tauri Shell*) untuk **Aerial Analytics Platform**, disesuaikan dengan silabus mata kuliah **Pemrograman Fungsional (Functional Programming in Rust — Gusti Ahmad Fanshuri Alfarisy, Week 1–12)**.

---

## 1. Tujuan & Cakupan Analisis Temporal

Module 10 mengelola dan menganalisis perubahan temporal suatu area dari citra udara multi-tanggal:
1. **Multi-Date Observation Management**: Mengelompokkan citra berdasarkan tanggal pengambilan EXIF (`captured_at`) secara kronologis dan melaporkan citra yang dilewati (`MissingCaptureTime` / `NotAnalysisReady`).
2. **Before & After Period Selection**: Memilih pasangan periode baseline (`Before`) dan pembanding (`After`) secara deterministik, memvalidasi urutan kronologis, serta memverifikasi keterbandingan spasial koordinat GPS (*Haversine distance*).
3. **Vegetation Coverage Change**: Menghitung selisih persentase tutupan vegetasi (*percentage points*) dari hasil plugin vegetasi (Module 5.1 / 4.x) dengan *fallback* indeks piksel *Excess Green* (`ExG = 2G - R - B`).
4. **Land Cover Transition Analysis**: Membandingkan perubahan kelas tutupan lahan antarperiode dari hasil klasifikasi Module 8.1 dan menyusun matriks transisi (`fold`).
5. **Tree Crown Count & Density Change (Integrasi Module 7)**:
   - Memfilter hasil strictly berdasarkan `plugin_id == "tree-detection-counting"` pada **satu citra representatif** `Before` dan `After` (mencegah *double counting* antar-frame overlap serta menolak plugin lain seperti `mock_rust`).
   - Hanya menerima hasil dengan `execution_status == "success"` (menolak `"warning"` dan detektor placeholder `model_name == "stub"`).
   - Memvalidasi kesamaan parameter `model_name` dan `confidence_threshold` antarperiode.
   - Memperlakukan `tree_count == 0` dengan status `"success"` sebagai `0 pohon` yang sah (bukan data kosong).
   - Menormalisasi `tree_density` (`per_ha` ↔ `per_m2`) apabila `analysis_area_m2` berbeda.
6. **Change Magnitude & Significance Classification**: Mengklasifikasikan tingkat perubahan (`Low`, `Medium`, `High`) serta menyaring zona yang melampaui ambang signifikansi.
7. **Spatial Affected Area Detection**: Mengekstrak poligon GeoJSON area *gain* dan *loss* vegetasi serta membungkusnya ke kontrak `SpatialResultPayload` untuk **Map Explorer (Module 3.4)**.
8. **Visualization & Module 11 Payload Preparation**: Menyusun payload visualisasi *Before/After*, `TemporalChangeResult` (`Module 10.8 -> Module 11.5`), serta `Module11TemporalPayload` (`integrationStatus: "pending_external_confirmation"`) dengan satuan eksplisit (`percentage_points` vs `pohon` vs `per_ha`/`per_m2`).

> **Kejujuran Data (Zero Fabricated Metrics)**: Apabila sesi belum memiliki hasil eksekusi yang valid dari Module 8.1 atau Module 7 (`execution_status != "success"`, `stub`, atau parameter tidak cocok), sistem menandai `landCoverAvailable: false` / `treeCountAvailable: false`, menyertakan `treeCountUnavailableReason`, dan **tidak pernah mengarang angka palsu**.

---

## 2. Pemetaan Materi Pemrograman Fungsional di Rust (Week 1–12)

| Minggu / Topik Perkuliahan | Penerapan Nyata di Kode Rust Module 10 |
| :--- | :--- |
| **Immutability & Pure Functions** | Seluruh fungsi kalkulasi di `src/analysis/*` (`observations.rs`, `coverage.rs`, `land_cover.rs`, `tree_count.rs`, `magnitude.rs`, `spatial_change.rs`, `visualization.rs`) serta `src/functions.rs` bersifat *pure* (tanpa mutasi global, tanpa akses DB/jaringan, deterministik). |
| **Recursion (Week 4)** | `analysis::consecutive_pairs<T: Clone>(&[T])` membentuk pasangan periode berurutan `(t_i, t_{i+1})` menggunakan *structural slice recursion* (`[first, second, ..]`). |
| **Ownership, Borrowing & Lifetimes (Week 10–11)** | `analysis::ConsecutiveWindowIter<'a, T>` mengimplementasikan `Iterator<Item = (&'a T, &'a T)>` secara *zero-copy* di atas *borrowed slice* `&'a [T]`. |
| **Algebraic Data Types & Pattern Matching** | Pemodelan domain ekspresif dengan `enum` (`SpatialComparability`, `MagnitudeLevel`, `MagnitudeDirection`, `TreeCountDirection`, `ObservationSkipReason`, `DensityUnit`, `TemporalChangeError`, `TreeComparisonError`) dan `Result<T, E>` / `Option<T>`. |
| **Higher-Order Functions & Closures (Week 9)** | `analysis::make_magnitude_classifier(medium, high)` mengembalikan *closure* `move \|mag\| ...` (`impl Fn(f64) -> Result<MagnitudeLevel, _>`), dan `analysis::filter_areas_by(areas, predicate)` menerima predikat generik `P: Fn(&SignificantChangeArea) -> bool`. |
| **Iterator Pipelines (`map`, `filter`, `fold`, `flat_map`, `zip`)** | Digunakan di `group_by_acquisition_date`, `summarize_land_cover_transitions` (`fold`), `summarize_tree_count_changes` (`fold`), `summarize_magnitudes` (`fold`), serta `spatial_change::resample_nearest` & `diff_masks` (`flat_map`, `zip`, `fold`). |
| **Async / Non-Blocking Execution (Week 12)** | Pada integrasi Tauri (`src-tauri/src/commands/temporal.rs`), seluruh operasi I/O citra & SQLite dijalankan via `tauri::async_runtime::spawn_blocking` agar *event loop* UI tidak pernah terblokir. |

---

## 3. Struktur Direktori Modular

```text
Module-10-Simple-Temporal-Change-Analysis/
├── Cargo.toml
├── src/
│   ├── lib.rs                           # Ekspor modul utama
│   ├── errors.rs                        # ADT error domain & validasi Module 7
│   ├── functions.rs                     # Kontrak lintas modul (M10.7 -> M3.4, M10.8 -> M11.5)
│   ├── upstream.rs                      # Schema Module 1.4 / Module 2 / Module 9 & loader fixture
│   ├── main.rs                          # CLI runner (--before, --after, --threshold, --json)
│   ├── models/
│   │   ├── mod.rs
│   │   ├── change_result.rs             # DensityUnit, ValidatedTreeRun, Module11TemporalPayload
│   │   └── comparison.rs                # SessionComparisonReport, TimelineStepSummary
│   ├── analysis/                        # Pure Functional Core (tanpa I/O & tanpa inline tests)
│   │   ├── mod.rs
│   │   ├── observations.rs              # Adapter EXIF ImageObservation, recursion & iterators
│   │   ├── coverage.rs                  # Excess Green (ExG) coverage & percentage points delta
│   │   ├── land_cover.rs                # Transisi tutupan lahan & ringkasan fold
│   │   ├── tree_count.rs                # Perbandingan jumlah pohon (unit "pohon") & ringkasan
│   │   ├── magnitude.rs                 # HOF magnitude classifier, filter & significance summary
│   │   ├── spatial_change.rs            # Resampling, mask diff & GeoJSON polygon change areas
│   │   └── visualization.rs             # Builder visualisasi & ringkasan panel analitik
│   └── services/                        # Modular service orchestration
│       ├── mod.rs
│       ├── tree_count_service.rs        # Validator ketat Module 7 + normalisasi densitas
│       ├── vegetation_service.rs        # Ekstraktor vegetasi & fallback ExG
│       ├── land_cover_service.rs        # Ekstraktor tutupan lahan Module 8.1 & 9
│       └── pipeline_service.rs          # Orkestrator compare_loaded_sessions, timeline & spatial
├── tests/
│   ├── module_10.rs                     # Entrypoint suite terpisah
│   └── module_10/
│       ├── analysis_unit_tests.rs       # Unit & properti FP core
│       ├── tree_count_tests.rs          # 11 skenario kontrak Module 7
│       └── integration_tests.rs         # E2E bundle fixture, spatial & timeline tests
├── ui/                                  # Sinkronisasi modular React/TypeScript (Module 10 UI)
│   ├── Module10Page.tsx
│   ├── TemporalComparePanel.tsx
│   ├── module10Commands.ts
│   ├── types/
│   ├── services/
│   ├── utils/
│   ├── hooks/
│   ├── components/
│   └── __tests__/
└── data/                                # Citra sampel (.png) & fixture kontrak upstream (.json)
```

---

## 4. Cara Menjalankan (Rust)

Pastikan toolchain Rust (`cargo`, `rustc`, `clippy`, `rustfmt`) sudah terpasang:

```powershell
# 1. Jalankan seluruh unit test, kontrak Module 7, dan integration test
cargo test --test module_10

# 2. Jalankan analisis perubahan temporal melalui CLI (output tabel rapi)
cargo run

# 3. Bandingkan pasangan sesi tertentu atau cetak JSON terstruktur
cargo run -- --before session-2026-01 --after session-2026-03 --threshold 15
cargo run -- --json

# 4. Verifikasi kualitas kode (linter & formatter)
cargo clippy --all-targets -- -D warnings
cargo fmt --check
```
