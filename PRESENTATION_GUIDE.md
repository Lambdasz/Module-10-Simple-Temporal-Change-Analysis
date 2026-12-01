# Panduan Presentasi & Pemetaan Bukti Rubrik — Module 10

Dokumen ini disusun khusus untuk **Module Lead & Tim Module 10 (Simple Temporal Change Analysis)** agar presentasi ringkas, terstruktur, berbasis bukti, dan menyasar **Skor 100** pada kelima komponen rubrik penilaian.

---

## 1. Peta Bukti Kode vs 5 Komponen Rubrik (Total 100%)

| Komponen Rubrik (Bobot) | Bukti Konkret yang Ditunjukkan Saat Presentasi |
| :--- | :--- |
| **1. Kelengkapan fungsi modul (25%)** | Seluruh **M10.1–M10.8** + kontrak integrasi (`module_contracts.py`) + pipeline (`temporal_pipeline.py`) berjalan penuh; **100% dipisah** antara `src/pure/` (logika murni) dan `src/io/` (side-effect: file JSON, CLI print, HTTP UI, matplotlib). Kasus normal & tepi (data kosong, tanggal terbalik, nol pembagian, batas threshold) tertangani. |
| **2. Visualisasi atau UI (25%)** | Jalankan `python src/main.py --serve` → buka `http://127.0.0.1:8010`. Tunjukkan: **(a)** Swipe slider & Side-by-Side citra Before/After nyata (`data/*.png`), **(b)** Peta layer spasial Leaflet.js (preview output Modul 3), **(c)** Grafik magnitude & garis threshold yang bergerak real-time saat slider digeser, **(d)** KPI Dashboard (preview Modul 11), **(e)** Tombol **Uji Kondisi Kosong** & **Uji Galat** yang ditangani rapi tanpa crash. |
| **3. Penerapan pemrograman fungsional (20%)** | Tunjukkan `src/pure/fp_utils.py` (`Result` monad `Ok/Err`, `pipe`, `compose`, rekursi `consecutive_pairs`), `@dataclass(frozen=True)` di `src/pure/module_contracts.py`, HOF `map`/`filter`/`reduce`, closure factory `create_magnitude_classifier`, dan jalankan **`tests/test_functional_properties.py`** yang membuktikan via **AST static check** bahwa `src/pure/` punya **0 `print`/`open` dan 0 mutasi `.append`/`.update`**. |
| **4. Demonstrasi dan integrasi (20%)** | Tunjukkan alur sesuai sequence diagram **`TEMPORAL ANALYSIS`** di Miro: User pilih sesi → Modul 1 (`data/module1_sessions.json`) → loop Modul 2 (`data/module2_plugin_results.json` untuk M5, M7, M8) → Module 10 → Tab JSON **Output Modul 3** & **Output Modul 11** di UI, plus jalankan seluruh 31 test otomatis (`python -m unittest discover -s tests -v`). |
| **5. Presentasi & pemahaman Module Lead (10%)** | Gunakan alur demo 5 menit dan persiapan Q&A di bawah ini. |

---

## 2. Skrip Demo 5 Menit (Berbasis Bukti)

1. **Menit 0–1 (Arsitektur & Posisi Module 10):**
   - Jelaskan Module 10 adalah *support module* yang menerima data session (`path gambar + metadata`) dari **Modul 1**, mengeksekusi plugin **M5/M7/M8** per sesi lewat **Modul 2**, lalu menghasilkan layer perbedaan untuk **Modul 3**, ringkasan KPI untuk **Modul 11**, dan selisih hasil untuk **User**.
2. **Menit 1–2 (Bukti Pemrograman Fungsional & Pemisahan Pure vs I/O):**
   - Tunjukkan struktur folder `src/pure/` vs `src/io/`.
   - Jalankan di terminal:
     ```bash
     python -m unittest discover -s tests -v
     ```
   - Sorot `TestFunctionalPurityAST`: seluruh file di `src/pure/` terverifikasi otomatis memiliki **0 side-effect** dan **0 mutasi koleksi**.
3. **Menit 2–4 (Live Demo UI Interaktif Module 10):**
   - Buka `http://127.0.0.1:8010`:
     - **Skenario Normal (Jan → Feb):** geser **Swipe Slider** Before/After, klik poligon di peta Leaflet (output Modul 3), geser **Threshold Slider** dari `10` ke `15` untuk menunjukkan status `area-A` berubah secara real-time, lalu ganti metrik ke `Tree Count (Plugin M7)`.
     - **Skenario Multi-Sesi (Jan → Feb → Mar):** tunjukkan perbandingan berurutan menggunakan fungsi rekursif `consecutive_pairs`.
     - **Skenario Kondisi Kosong & Galat:** klik `4. Uji Kondisi Kosong` → tunjukkan *Empty State*; klik `5. Uji Galat: Tanggal Terbalik` & `6. Uji Galat: Lokasi Tidak Cocok` → tunjukkan `Result::Err` tertangani bersih di UI.
4. **Menit 4–5 (Kontrak Integrasi & Rencana PR ke Repo Utama):**
   - Buka tab **Inspektor Kontrak Integrasi (JSON Live)** di bagian bawah UI untuk memperlihatkan format JSON input Modul 1/2 dan output Modul 3/11.
   - Jelaskan rencana integrasi final ke branch fitur / Pull Request pada repo utama `Aerial-Analytics-Platform` sesuai persetujuan Project Lead.

---

## 3. Simulasi Q&A Dosen (Pemrograman Fungsional)

- **Q: Di mana letak pemisahan pure functions dan side-effect functions di modul kalian?**
  - **A:** Seluruh logika analitik (M10.1–M10.7, normalisasi kontrak, pipeline, dan formatter laporan M10.8) berada di `src/pure/` tanpa `print`, `open`, atau mutasi. Semua I/O (baca/tulis JSON, cetak terminal, matplotlib, dan server UI) diisolasi di `src/io/`. Kami juga membuktikannya otomatis dengan AST check di `tests/test_functional_properties.py`.
- **Q: Kenapa memakai higher-order function `session_provider` dan `plugin_executor`?**
  - **A:** Agar pure pipeline di `src/pure/temporal_pipeline.py` tidak terikat langsung pada cara Modul 1 atau Modul 2 mengambil data (file JSON, Tauri IPC, atau database). Dengan dependency injection berbasis fungsi, logika inti tetap murni, mudah diuji dengan mock, dan langsung siap disambungkan ke Modul 1 & Modul 2 yang asli.
- **Q: Mengapa memakai `Result` (`Ok`/`Err`) selain validasi exception?**
  - **A:** Dalam pemrograman fungsional, error adalah nilai (*errors as values*). `safe_run_temporal_analysis` membungkus hasil ke `Result` sehingga lapisan UI maupun Modul 3/11 dapat menangani kondisi galat secara deklaratif dan aman tanpa crash.
- **Q: Di mana konsep immutability, komposisi, dan rekursi diterapkan?**
  - **A:** *Immutability* diterapkan lewat `@dataclass(frozen=True)` (`Module1Session`, `PluginSessionResult`), `tuple`, dan comprehension tanpa `.append`/`.update`. *Komposisi* diterapkan lewat `pipe` & `compose` serta komposisi M10.6 → M10.7 → pipeline. *Rekursi* diterapkan pada `consecutive_pairs` di `src/pure/fp_utils.py` untuk membentuk pasangan periode berurutan pada analisis multi-sesi.
- **Q: Apa risiko integrasi ke repo utama dan mitigasinya?**
  - **A:** Risiko utamanya adalah perbedaan nama field JSON antara Modul 1/2 dengan Module 10. Mitigasinya sudah kami siapkan lewat adapter fleksibel di `src/pure/module_contracts.py` (mendukung alias key dan format flat/nested), serta CLI bridge JSON (`python src/main.py --input ... --output ...`) sehingga bisa dipanggil langsung dari backend Rust/Tauri maupun Python.
