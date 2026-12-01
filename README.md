# Module 10: Simple Temporal Change Analysis (LAMBDAZ)

Implementasi **Module 10** untuk proyek mata kuliah **Pemrograman Fungsional** (*Aerial Analytics Platform / LAMBDAZ*), dengan pemisahan total antara **Pure Functional Core (`src/pure/`)** dan **I/O Side-Effects Boundary (`src/io/`)**, dilengkapi **Web UI Interaktif** dan **Automated Tests**.

## Struktur Folder

```text
├── data/                               # Sampel citra udara nyata & kontrak JSON Modul 1 & Modul 2
│   ├── session_2026_01_before.png
│   ├── session_2026_02_after.png
│   ├── session_2026_03_latest.png
│   ├── module1_sessions.json
│   └── module2_plugin_results.json
├── src/
│   ├── pure/                           # 100% Pure Functions (0 side-effect, 0 mutasi)
│   │   ├── fp_utils.py                 # Result (Ok/Err), pipe, compose, consecutive_pairs
│   │   ├── multi_date.py               # M10.1
│   │   ├── before_after.py             # M10.2
│   │   ├── vegetation_coverage.py      # M10.3
│   │   ├── land_cover_change.py        # M10.4
│   │   ├── tree_count_change.py        # M10.5
│   │   ├── change_magnitude.py         # M10.6
│   │   ├── change_area_detection.py    # M10.7
│   │   ├── visualization_prep.py       # M10.8 (pure formatter & viz payload)
│   │   ├── module_contracts.py         # Kontrak Modul 1, Modul 2, Modul 3, Modul 11
│   │   └── temporal_pipeline.py        # Pipeline end-to-end + safe_run_temporal_analysis
│   ├── io/                             # Lapisan I/O & Side-Effects terpisah
│   │   ├── json_loader.py              # Baca/tulis JSON & provider Modul 1/2
│   │   ├── cli_renderer.py             # Print terminal & rendering matplotlib
│   │   └── ui_server.py                # HTTP server lokal untuk Page Khusus Module 10
│   ├── ui/
│   │   └── index.html                  # Dashboard interaktif (Swipe Slider, Leaflet, SVG Chart)
│   ├── main.py                         # Entry point CLI, JSON bridge, & UI server
│   └── *.py                            # Backward-compatible shims untuk modul lain
├── tests/
│   ├── test_module10.py                # Unit tests M10.1–M10.8 & kontrak dasar
│   ├── test_functional_properties.py   # AST purity check (0 print/open/.append) & properti PF
│   └── test_integration_and_edges.py   # Integrasi Modul 1/2/3/11, kasus tepi, & Live HTTP API
├── PRESENTATION_GUIDE.md               # Skrip demo 5 menit & Q&A sesuai rubrik penilaian
└── requirements.txt
```

## Cara Menjalankan & Mengecek (Python 3.12, Tanpa Install Library Wajib)

Pastikan terminal berada di folder repo:

```powershell
cd "Module-10-Simple-Temporal-Change-Analysis"
```

### 1. Jalankan Semua Unit, AST Purity, & Integration Test
```powershell
python -m unittest discover -s tests -v
```

### 2. Jalankan Web UI Interaktif Module 10 (Rekomendasi untuk Presentasi)
```powershell
python src/main.py --serve
```
Lalu buka browser ke: **http://127.0.0.1:8010**

### 3. Jalankan Demo CLI End-to-End (Terminal)
```powershell
# Default: session-2026-01 vs session-2026-02
python src/main.py

# Multi-sesi (3 periode) dengan threshold custom
python src/main.py --sessions session-2026-01 session-2026-02 session-2026-03 --threshold 12

# Mode JSON bridge (siap dipanggil dari Rust/Tauri)
python src/main.py --input payload.json --output hasil.json
```
