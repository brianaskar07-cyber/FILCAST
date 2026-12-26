# FILCAST Desktop

**FILCAST Desktop** (*Filtration Capacity & Lifetime Forecasting*) adalah aplikasi instrumentasi desktop berbasis **PySide6** untuk memantau parameter hidraulik penyaringan air secara *real-time* (`P1`, `P2`, beda tekanan `ΔP`, dan debit `Q`), menerima aliran data dari mikrokontroler USB maupun Wi-Fi HTTP, menghitung baseline adaptif per cartridge, serta memprediksi **Remaining Useful Volume (RUV)** menggunakan model **Random Forest Regressor**.

![Tampilan Pemantauan Mode Gelap](docs/screenshots/pemantauan_dark.png)

## Fitur Utama

- **Akuisisi Sensor Real-Time Ganda:**
  - **Auto-Detect USB Serial (`AutoSerialManager`):** mendeteksi otomatis ESP32, STM32, Arduino, CP210x, CH340, FTDI, maupun RP2040/Teensy saat kabel USB ditancapkan (mengabaikan port virtual Bluetooth SPP non-USB secara otomatis), mendukung format baris JSON, `key=value`, serta CSV numerik (`p1,p2,q[,pump]`).
  - **Wi-Fi HTTP LAN Receiver:** server `POST /api/v1/records` terautentikasi token per perangkat (`X-FILCAST-Device-ID` + `Bearer <token>`), mendukung nilai sensor *raw* terkalibrasi ataupun nilai kanonik (`kPa` dan `L/min`).
- **Analitik Hidraulik & Machine Learning Konservatif:**
  - Integrasi volume trapezoid hanya saat pompa `ON` dalam sesi dan jeda valid (`<= gap_s`).
  - Baseline adaptif (`Q₀`, `ΔP₀`, `Rₕ₀`) per cartridge dengan durasi minimum, perataan median bergerak, dan konfirmasi setpoint berturut-turut agar satu lonjakan sensor tidak mengakhiri siklus.
  - Validasi silang per cartridge, pembanding tren linear, pemisahan ketat data `SIMULASI` dan `PENGGUNA`, serta pembagian data latih/uji menurut ID cartridge (syarat minimal `>= 3` siklus tertutup layak).
  - Lapisan validasi keamanan prediksi (memblokir estimasi RUV jika terjadi *fault* sensor/jeda dan memberi peringatan apabila pembacaan sensor keluar dari rentang data latih).
- **Antarmuka Dua Tema (`Gelap` & `Terang`):**
  - Desain `v6-atelier` dengan *AmbientCanvas*, tab navigasi garis bawah teranimasi, gauge *tick-ring* radial `210°`, grafik spline dengan inspeksi *hover*, tabel editorial tanpa garis grid kaku, dan form pengaturan terbuka.

| Mode Gelap (*Atelier Dusk*) | Mode Terang (*Frosted Daylight*) |
|---|---|
| ![Mode Gelap](docs/screenshots/pemantauan_dark.png) | ![Mode Terang](docs/screenshots/pemantauan_light.png) |

## Struktur Folder

```text
FILCAST_Desktop/
├── FILCAST.exe                 # Launcher Windows portabel (berikon FILCAST)
├── README.md                   # Ringkasan proyek & panduan cepat
├── MANUAL_BOOK.md              # Buku panduan lengkap operator & peneliti
├── DESIGN.md                   # Spesifikasi visual sistem v6-atelier
├── requirements.txt            # Dependensi Python (untuk mode source / GitHub)
├── .gitignore                  # Menyaring runtime/, cache, log, dan database lokal dari Git
├── app/                        # Kode inti aplikasi PySide6 & engine prediksi
│   ├── assets/                 # Ikon aplikasi (.ico, .png) & aset panah dual-tema
│   ├── desktop.py              # Antarmuka utama & orkestrasi telemetri real-time
│   ├── device_io.py            # Auto-detect USB mikrokontroler & parser multi-format serial
│   ├── filcast_core.py         # Perhitungan hidraulik, SQLite Store, & Random Forest
│   ├── receiver.py             # Server HTTP LAN untuk ESP32 Wi-Fi
│   ├── send_demo.py            # Skrip uji paket demo HTTP lokal
│   └── ui_kit.py               # Token tema, AmbientCanvas, SemiGauge, & TrendChart
├── firmware/                   # Contoh sketch Arduino/ESP32 (lapangan & uji transport)
│   ├── esp32_filcast_field/
│   └── esp32_transport_demo/
├── source/                     # Kode sumber launcher Windows (.cs dan .go)
├── tools/evaluasi_model.py     # Evaluasi model pada cartridge simulasi terpisah
├── tests/                      # Unit test terautomasi (Core, Device USB/HTTP, Receiver)
├── docs/screenshots/           # Dokumentasi tangkapan layar v6-atelier
├── data/                       # Folder database SQLite lokal (diisi otomatis saat aplikasi jalan)
└── runtime/                    # Runtime Python portabel Windows x64 (paket ZIP, di-ignore Git)
```

## Cara Menjalankan

### 1. Dari Paket Portabel Windows (ZIP)
Klik ganda **`FILCAST.exe`** di folder utama. Runtime Python dan seluruh pustaka pada folder `runtime/` sudah siap pakai tanpa instalasi tambahan.

### 2. Dari Source Code (GitHub Clone)
Pastikan Python 3.12+ terpasang, lalu jalankan:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app\desktop.py
```

Di Linux/macOS:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python app/desktop.py
```

## Pengujian Terautomasi

Jalankan seluruh pengujian unit (`CoreTests`, `DeviceTests`, `ReceiverTests`):

```powershell
python -m unittest discover -s tests -t . -v
```

## Evaluasi Model

```powershell
python tools\evaluasi_model.py
```

Skrip melatih model pada 60 cartridge simulasi dan mengujinya pada 60 cartridge lain untuk empat skenario. Hasilnya bukan bukti akurasi lapangan.

Untuk dokumentasi lengkap langkah penggunaan, koneksi ESP32/Arduino/STM32, kalibrasi, hingga pemecahan masalah, baca **[MANUAL_BOOK.md](MANUAL_BOOK.md)**.
