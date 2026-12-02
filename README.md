# Module 10: Simple Temporal Change Analysis (LAMBDAZ)

Implementasi **Module 10** untuk proyek mata kuliah **Pemrograman Fungsional** (*Aerial Analytics Platform / LAMBDAZ*), dengan pemisahan total antara **Pure Functional Core (`src/pure/`)** dan **I/O Side-Effects Boundary (`src/io/`)**, terintegrasi secara *read-only* ke data nyata platform (`Aerial-Analytics-Platform/map_storage`) dan selaras dengan kontrak UI & backend repo utama.

## Struktur Folder

```text
├── data/                               # Kontrak JSON & citra fallback sesuai schema repo utama
│   ├── session_2026_01_before.png
│   ├── session_2026_02_after.png
│   ├── session_2026_03_latest.png
│   ├── module1_sessions.json
│   └── module2_plugin_results.json
├── src/
│   ├── pure/                           # 100% Pure Functions (0 side-effect, 0 mutasi)
│   │   ├── fp_utils.py                 # Result (Ok/Err), pipe, compose, consecutive_pairs
│   │   ├── image_analysis.py           # Analisis piksel ExG (2G-R-B > 20) & sektor GPS
│   │   ├── multi_date.py               # M10.1
│   │   ├── before_after.py             # M10.2
│   │   ├── vegetation_coverage.py      # M10.3
│   │   ├── land_cover_change.py        # M10.4
│   │   ├── tree_count_change.py        # M10.5
│   │   ├── change_magnitude.py         # M10.6
│   │   ├── change_area_detection.py    # M10.7
│   │   ├── visualization_prep.py       # M10.8 (pure formatter & payload visualisasi)
│   │   ├── module_contracts.py         # Kontrak Modul 1.4, Modul 2, Modul 3.4, Modul 11.5
│   │   └── temporal_pipeline.py        # Pipeline end-to-end + safe_run_temporal_analysis
│   ├── io/                             # Lapisan I/O & Side-Effects terpisah
│   │   ├── json_loader.py              # Baca/tulis JSON & provider Modul 1/2
│   │   ├── platform_connector.py       # Konektor read-only ke map_storage & SQLite DB Tauri
│   │   └── cli_renderer.py             # Print terminal & rendering matplotlib (M10.8)
│   ├── main.py                         # Entry point CLI & JSON bridge
│   └── *.py                            # Backward-compatible shims untuk modul lain
├── tests/
│   ├── test_module10.py                # Unit tests M10.1–M10.8 & kontrak dasar
│   ├── test_functional_properties.py   # AST purity check (0 print/open/.append) & properti PF
│   └── test_integration_and_edges.py   # Integrasi live map_storage, SQLite read-only, & kasus tepi
└── requirements.txt
```

## Cara Menjalankan & Mengecek (Python 3.12)

Masuk ke folder repo:

```powershell
cd "Module-10-Simple-Temporal-Change-Analysis"
```

### 1. Jalankan Semua Unit, AST Purity, & Integration Test
```powershell
python -m unittest discover -s tests -v
```

### 2. Jalankan Analisis End-to-End (Otomatis Membaca Data Real `map_storage` secara Read-Only)
```powershell
# Default: membandingkan citra ortho nyata dari Aerial-Analytics-Platform/map_storage
python src/main.py

# Multi-sesi dengan threshold custom
python src/main.py --sessions ortho_1792991095943 ortho_1792991238248 ortho_1792991777684 --threshold 10

# Membaca langsung database SQLite asli aplikasi Tauri (mode read-only)
python src/main.py --db path/ke/app.db --sessions <id_before> <id_after>

# Mode JSON bridge (siap dipanggil dari backend/UI repo utama)
python src/main.py --input payload.json --output hasil.json
```

> **Catatan UI:** Tampilan antarmuka grafis menggunakan UI resmi yang sudah disediakan pada repo utama `Aerial-Analytics-Platform` (`Module10Page.tsx`, `TemporalComparePanel.tsx`, dan `AppShell` Modul 11). Repo ini menyediakan logika analitik, kontrak data, dan visualisasi M10.8 (`change_visualization.py`) yang selaras dengan UI repo utama.
