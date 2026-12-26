# Manual Book FILCAST Desktop

**Panduan Operasional, Akuisisi Sensor Real-Time, dan Pemodelan Prediksi Umur Cartridge Filter Air**

Dokumen ini merupakan panduan resmi penggunaan **FILCAST Desktop** bagi operator unit filtrasi UMKM maupun peneliti. Aplikasi dirancang berjalan secara lokal di komputer tanpa ketergantungan *cloud*, menyimpan seluruh data di SQLite lokal, dan menjaga integritas prediksi berbasis histori fisik cartridge.

> **Penting (Batasan Penelitian):** FILCAST Desktop adalah perangkat pemantau dan analisis prediktif lokal. Perangkat lunak ini **tidak mengendalikan pompa secara otomatis**, **tidak menjamin kelayakan air minum secara biologis/kimia**, dan **belum merupakan instrumen terkalibrasi standar industri** tanpa kalibrasi sensor fisik di lapangan.

---

## Daftar Isi

1. [Persyaratan & Cara Menjalankan](#1-persyaratan--cara-menjalankan)
2. [Pengenalan Antarmuka & Menu](#2-pengenalan-antarmuka--menu)
3. [Koneksi Mikrokontroler Real-Time via USB (Otomatis)](#3-koneksi-mikrokontroler-real-time-via-usb-otomatis)
4. [Koneksi Wi-Fi HTTP untuk ESP32](#4-koneksi-wi-fi-http-untuk-esp32)
5. [Kalibrasi Linear Sensor](#5-kalibrasi-linear-sensor)
6. [Alur Operasional Harian & Manajemen Siklus Cartridge](#6-alur-operasional-harian--manajemen-siklus-cartridge)
7. [Model Hidraulik & Validasi Random Forest](#7-model-hidraulik--validasi-random-forest)
8. [Dataset, Impor/Ekspor CSV, dan Simulator](#8-dataset-imporekspor-csv-dan-simulator)
9. [Pengaturan Setpoint, Tema, & Backup Database](#9-pengaturan-setpoint-tema--backup-database)
10. [Pemecahan Masalah (Troubleshooting)](#10-pemecahan-masalah-troubleshooting)

---

## 1. Persyaratan & Cara Menjalankan

### Opsi A: Paket Portabel Windows (`FILCAST.exe`)
1. Ekstrak seluruh arsip ZIP ke folder lokal yang memiliki hak tulis (contoh: `D:\FILCAST_Desktop`). Hindari folder sistem `Program Files` yang membatasi penulisan ke subfolder `data/`.
2. Klik ganda **`FILCAST.exe`**.
3. Pada pemakaian perdana, aplikasi membuat database awal `data/filcast_v2.sqlite3` berisi contoh histori sintetis `SIMULASI` (`25` cartridge, `7.168` rekaman: `SIM-HIST-01` s.d. `SIM-HIST-24` tertutup dan `SIM-AKTIF` terbuka) agar seluruh fitur analitik dapat dipelajari langsung.

### Opsi B: Menjalankan dari Source Code (GitHub Clone)
1. Pastikan **Python 3.12 atau lebih baru** terpasang.
2. Pasang dependensi di [`requirements.txt`](requirements.txt):
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```
3. Jalankan aplikasi:
   ```powershell
   .\.venv\Scripts\python.exe app\desktop.py
   ```

---

## 2. Pengenalan Antarmuka & Menu

Bilah atas menampilkan logo **FILCAST**, 7 tab navigasi horizontal, status koneksi real-time (`Menunggu USB` / `Live`), badge sumber data (`SIMULASI` vs `DATA PENGGUNA`), serta pengalih tema **`Gelap` | `Terang`**.

![Pengaturan Mode Gelap](docs/screenshots/pengaturan_dark.png)

1. **Pemantauan:** Kartu keputusan operasional (*Normal*, *Mendekati batas*, *Perlu diganti*, atau *Fault data*), estimasi RUV, skema hidraulik real-time (`Pompa -> P1 -> Cartridge -> P2 -> Debit Q`), 3 gauge *tick-ring* (`Debit filtrasi Q`, `Tekanan diferensial ΔP`, `Beban ke setpoint`), kurva spline RUV dan ΔP interaktif (*hover* untuk membaca titik), volume harian, serta 10 log paket terbaru.
2. **Perangkat:** Pendaftaran mikrokontroler manual, manajemen token autentikasi HTTP, pengaturan aktif/nonaktif perangkat, serta **kalibrasi linear (`Skala` dan `Offset`)** per sensor.
3. **Akuisisi:** Pendaftaran ID cartridge baru (`PENGGUNA` atau `SIMULASI`), penutupan/pembukaan ulang siklus, input rekaman manual, kontrol server penerima HTTP LAN, serta pengelola *Auto-USB* serial.
4. **Dataset:** Editor spreadsheet rekaman per cartridge (dilengkapi deteksi konflik optimistik saat receiver aktif menulis), impor/ekspor CSV, serta simulator sintetis.
5. **Model:** Evaluasi kelayakan siklus tertutup, pembagian *train/test* menurut ID cartridge, metrik kesalahan uji (`MAE`, `RMSE`, `R²`, jumlah sampel uji `n`), kurva validasi, dan kontribusi 8 fitur Random Forest.
6. **Metode:** Rangkuman rumus fisika-hidraulik, aturan integrasi konservatif, dan protokol receiver.
7. **Pengaturan:** Profil setpoint UMKM siap pakai, parameter baseline & jeda, pergantian sumber aktif (`SIMULASI` / `PENGGUNA`), dan backup/pemulihan database SQLite.

---

## 3. Koneksi Mikrokontroler Real-Time via USB (Otomatis)

Di menu **Akuisisi**, kotak **Receiver USB serial (otomatis dan manual)** mengaktifkan **`Deteksi dan baca USB mikrokontroler otomatis`** secara bawaan.

### Cara Kerja Plug-and-Play
1. Hubungkan board mikrokontroler (**ESP32 USB-JTAG/CDC**, **CP210x**, **CH340**, **FTDI**, **Arduino**, **STM32**, **RP2040/Pico**, atau **Teensy**) ke port USB komputer.
2. Sistem memindai port serial setiap ~2 detik dan **mengabaikan port virtual Bluetooth SPP (`BTHENUM`)** secara otomatis sehingga tidak mengganggu perangkat Bluetooth lain.
3. Saat baris data sensor valid pertama masuk:
   - Jika baud rate awal (`115200` atau pilihan pengguna) terbaca kacau, aplikasi mencoba bertukar baud otomatis ke `9600` (atau `115200`).
   - Perangkat otomatis didaftarkan ke tabel **Perangkat** dengan ID `USB-<PORT>` (misalnya `USB-COM4`) agar kalibrasi sensor bisa langsung Anda ubah kapan saja.
   - Jika sketsa mikrokontroler tidak mengirim field `cartridge_id`, aplikasi otomatis menyimpannya ke target fallback pilihan Anda atau membuat cartridge aktif `USB-LIVE` di sumber **`PENGGUNA`**.
4. Pesan *bootloader* non-sensor di baris awal serial dilewati otomatis tanpa menimbulkan error palsu.

### Format Baris Serial yang Didukung (1 Baris per Pembacaan, diakhiri `\n`)

**Format 1: JSON lengkap (disarankan)**
```json
{"cartridge_id":"UMKM-001","session_id":"SESI-01","pump_on":true,"p1_raw":540.0,"p2_raw":40.0,"q_raw":52.0}
```
Atau JSON ringkas menggunakan nilai terkalibrasi langsung (`p1`, `p2`, `q`, `pump` juga dikenali otomatis):
```json
{"p1": 37.5, "p2": 12.1, "q": 5.15, "pump": true}
```
*(Bila hanya punya sensor beda tekanan tunggal, kirim `{"dp": 25.4, "q": 5.15}`).*

**Format 2: Key-Value (`P1=... P2=... Q=...`)**
```text
P1=37.5, P2=12.1, Q=5.15, PUMP=1
```

**Format 3: CSV numerik polos (`p1,p2,q` atau `p1,p2,q,pump`)**
```text
37.5, 12.1, 5.15, 1
```
Jika kolom `pump` tidak dikirim pada format CSV, status pompa dianggap aktif apabila `Q > 0.01`.

### Catatan Bila Sumber Dashboard Sedang `SIMULASI`
Saat data USB/HTTP masuk ke cartridge `PENGGUNA` sementara tampilan masih membuka `SIMULASI`, akan muncul banner kuning di atas grafik **Pemantauan** dengan tombol **`Beralih sumber dan pantau`**. Klik tombol tersebut agar grafik langsung mengikuti telemetri live Anda.

---

## 4. Koneksi Wi-Fi HTTP untuk ESP32

Untuk akuisisi nirkabel pada jaringan Wi-Fi lokal yang sama:

1. Buka menu **Perangkat** (`Daftarkan perangkat`):
   - Isi ID (misal `ESP32-UNIT-01`), nama, MCU `ESP32`, Transport **`Wi-Fi HTTP`**, lalu klik **`Daftarkan perangkat`**.
   - Pilih perangkat di kolom tengah, lalu tekan **`Salin token`**.
2. Buka menu **Akuisisi**:
   - Daftarkan cartridge aktif pada sumber **`PENGGUNA`** (misalnya `UMKM-001`).
   - Pada panel **Receiver HTTP**, pilih Antarmuka **`LAN tepercaya (0.0.0.0)`** (atau `127.0.0.1` untuk uji lokal di laptop yang sama), biarkan Port `8766`, lalu klik **`Mulai HTTP`**.
3. Konfigurasikan firmware ESP32 (lihat contoh sketsa pada [`firmware/esp32_filcast_field/`](firmware/esp32_filcast_field/)):
   - **Endpoint:** `POST http://<IP_LAPTOP>:8766/api/v1/records`
   - **Headers:**
     - `Authorization: Bearer <TOKEN_PERANGKAT>`
     - `X-FILCAST-Device-ID: ESP32-UNIT-01`
     - `Content-Type: application/json`
   - **Body JSON:**
     ```json
     {
       "cartridge_id": "UMKM-001",
       "session_id": "SESI-2026-01",
       "timestamp": "2026-12-25T08:00:00+07:00",
       "pump_on": true,
       "p1_raw": 540.0,
       "p2_raw": 40.0,
       "q_raw": 52.0
     }
     ```
   - Field `timestamp` bersifat opsional untuk pengiriman langsung (*server* akan mengisi waktu UTC saat tiba), tetapi **wajib diisi waktu pengukuran asli** jika ESP32 menyimpan buffer dan melakukan *retry* agar pengiriman duplikat bersifat *idempotent* (`HTTP 200`).
   - Cek kesehatan server dapat diakses lewat `GET /health`.

> **Keamanan Jaringan:** Receiver HTTP LAN belum memakai enkripsi TLS/HTTPS. Gunakan hanya pada jaringan lokal pribadi yang Anda kontrol dan jangan melakukan *port-forwarding* port `8766` ke Internet publik.

---

## 5. Kalibrasi Linear Sensor

Setiap perangkat terdaftar di menu **Perangkat** memiliki koefisien kalibrasi independen di SQLite untuk mengonversi pembacaan mentah (`p1_raw`, `p2_raw`, `q_raw`) sebelum masuk ke tabel rekaman hidraulik:

```text
Nilai Kanonik = (Raw x Skala) + Offset
```

- **P1 & P2 (`kPa`):** contoh sketsa lapangan mengirim tegangan pin dalam mV. Sensor `0,5-4,5 V` untuk `0-500 kPa` dengan pembagi tegangan `2/3` memakai `Skala = 0.1875`, `Offset = -62.5`. **Jangan sambungkan keluaran 4,5 V langsung ke ESP32**, karena pin ADC hanya aman sampai 3,3 V. Samakan pembacaan P1 dan P2 saat pompa mati agar beda tekanan nol.
- **Debit `Q` (`L/min`):** sketsa lapangan mengirim frekuensi pulsa (Hz). Untuk YF-S201 (`F = 7,5 x Q`) gunakan `Skala = 0.1333`, lalu koreksi dengan menampung air pada wadah terukur.
- Setelah mengubah nilai di kotak kanan menu **Perangkat**, klik **`Simpan kalibrasi`**. Paket berikutnya (`raw`) akan otomatis tersimpan memakai koefisien baru. Jika mikrokontroler mengirimkan field `p1_kpa`, `p2_kpa`, `q_lpm`, angka tersebut langsung dipakai tanpa dikalikan kalibrasi.

---

## 6. Alur Operasional Harian & Manajemen Siklus Cartridge

1. **Pemasangan Cartridge Baru:** Daftarkan ID unik cartridge pada sumber **`PENGGUNA`** (contoh `UMKM-001`).
2. **Pergantian Sesi Harian Pompa:** Setiap kali pompa dimatikan dan dinyalakan kembali di sesi/hari berikutnya, ganti `session_id` (misalnya `UMKM-001-H02`). Ini mencegah lonjakan integrasi volume selama masa mati pompa atau antarhari.
3. **Merekam Status OFF:** Saat pompa berhenti, usahakan mengirim minimal satu paket `pump_on: false` dengan `q_lpm: 0` sehingga ujung interval operasi tertutup rapat.
4. **Penggantian Filter Fisik:** Bila filter sudah jenuh (*Perlu diganti*) atau diganti secara fisik, masuk ke **Akuisisi -> Kelola cartridge terpilih** lalu klik **`Tutup siklus`**. Setelah ditutup, cartridge tidak lagi menerima rekaman baru agar histori tetap konsisten.

---

## 7. Model Hidraulik & Validasi Random Forest

Di menu **Metode** dan **Model**, FILCAST menerapkan aturan konservatif:
- **Beda tekanan:** `ΔP = P1 - P2` (`kPa`).
- **Hambatan hidraulik spesifik:** `Rₕ = ΔP / Q` (`kPa·min/L`, dihitung saat pompa `ON`, `Q > 0`, dan `ΔP > 0`).
- **Integrasi volume:** metode trapezoid `ΔV = ((Qₜ₋₁ + Qₜ) / 2) × (dt / 60)` hanya jika kedua sampel berurutan dalam `session_id` yang sama berstatus `pump_on = true` dan selisih waktu `dt <= gap_s` (bawaan `120 detik`).
- **Baseline Adaptif:** median fase awal cartridge untuk menentukan `Q₀`, `ΔP₀`, dan `Rₕ₀`. Fase ini berisi minimal `baseline_n` sampel valid (bawaan `5`) **dan** minimal `baseline_min` menit pompa aktif (bawaan `4`), sehingga hasilnya sama untuk sensor 1 detik maupun 1 menit.
- **Perataan Sinyal:** rasio hidraulik memakai median bergerak `smooth_min` menit aktif (bawaan `5`).
- **Toleransi Data Rusak:** prediksi diblokir selama sampel ON terakhir rusak, porsi sampel rusak melebihi `5%`, atau volume tak terukur akibat jeda diperkirakan melebihi `5%`. Gangguan sesaat tidak memblokir prediksi selamanya.
- **Setpoint Endpoint:** tercapai saat rasio debit turun ke `Q/Q₀ <= batas debit minimum` (`80%`) **atau** beda tekanan naik ke `ΔP/ΔP₀ >= batas ΔP maksimum` (`200%`) selama `confirm_n` sampel valid berturut-turut (bawaan `3`). Pada pompa simulasi, debit `80%` setara dengan ΔP sekitar `208%`; batas ΔP `150%` sudah tercapai saat debit masih `91%`, sehingga batas debit tidak pernah berperan.
- **Pelatihan Model Random Forest (`150` pohon, `min_samples_leaf = 10`):**
  - Menggunakan 8 fitur hidraulik kausal (`dp_s`, `q_s`, `rh_s`, `dp_rel`, `q_rel`, `rh_rel`, `volume_l`, `drh_dv`). `drh_dv` adalah kemiringan regresi pada riwayat terbaru, bukan selisih dua sampel.
  - Akurasi dilaporkan dari cartridge yang tidak ikut dilatih, termasuk validasi silang lima lipatan. Model operasional dilatih ulang pada semua cartridge layak.
  - Membutuhkan **minimal 3 siklus cartridge tertutup yang layak** (*mencapai endpoint dengan data rusak dan volume tak terukur di bawah toleransi*) pada sumber aktif yang sama (`PENGGUNA` tidak pernah tercampur dengan `SIMULASI`).
  - Jika data latih belum cukup (`< 3` siklus tertutup layak pada `PENGGUNA`) atau terdeteksi `Fault data` / nilai di luar rentang data latih, sistem menampilkan status jujur tanpa mengada-ada angka prediksi RUV.

---

## 8. Dataset, Impor/Ekspor CSV, dan Simulator

Menu **Dataset** menyediakan pengelolaan langsung berbasis tabel:
- **Muat & Edit:** Pilih cartridge lalu klik **`Muat editor`**. Format angka editor memakai titik desimal kanonik (`5.21`, bukan koma). Tekan **`Simpan perubahan`** setelah selesai. Jika receiver live sempat menulis data baru saat Anda membuka editor, sistem menolak penimpaan tak sengaja (*optimistic locking*) dan meminta Anda memuat ulang terlebih dahulu.
- **Format Kolom Wajib Impor CSV:**
  ```csv
  cartridge_id,session_id,timestamp,pump_on,p1_kpa,p2_kpa,q_lpm,source
  UMKM-001,SESI-01,2026-12-25T08:00:00+07:00,true,37.2,12.0,5.20,PENGGUNA
  ```
- **Simulator:** Tombol **`Buat simulasi`** membuat data sintetis harian pada sumber `SIMULASI` sesuai konsentrasi partikel uji (`mg/L`) dan jumlah hari operasi. Konsentrasi bawaan sengaja tinggi (uji dipercepat), sehingga umur ratusan liter pada simulasi tidak mewakili umur cartridge depot sesungguhnya. Tombol **`Hapus semua simulasi`** membersihkan data sintetis saja tanpa menyentuh rekaman `PENGGUNA`.

---

## 9. Pengaturan Setpoint, Tema, & Backup Database

- **Profil UMKM Cepat:** Di halaman **Pengaturan**, Anda dapat memilih preset penelitian standar (`Q >= 80%, ΔP <= 200%`), proses debit ketat / laundry (`Q >= 85%, ΔP <= 180%`), atau beban partikel tinggi (`Q >= 75%, ΔP <= 230%`), lalu klik **`Terapkan konfigurasi`**.
- **Tema Gelap & Terang:** Klik **`Gelap`** atau **`Terang`** di pojok kanan atas bilah navigasi. Pilihan tema tersimpan otomatis di SQLite.
- **Backup & Pemulihan:** Gunakan **`Backup database`** secara berkala untuk menyalin database SQLite ke lokasi aman. Fitur **`Pulihkan database`** melakukan pemeriksaan integritas (`PRAGMA integrity_check`) dan mencadangkan database lama secara otomatis ke `data/before_restore_<waktu>.sqlite3` sebelum mengganti file aktif.

---

## 10. Pemecahan Masalah (Troubleshooting)

| Gejala | Kemungkinan Penyebab | Langkah Solusi |
|---|---|---|
| Port USB tidak terbaca otomatis | Driver CH340/CP210x belum terpasang, kabel USB hanya *charging*, atau port dikunci Serial Monitor Arduino IDE | Tutup Arduino IDE Serial Monitor agar port COM bebas, pastikan kabel mendukung transfer data, lalu klik **`Pindai port`** di menu Akuisisi. |
| Ada peringatan `port Bluetooth diabaikan` | Laptop memiliki port serial virtual Bluetooth (`COM3-COM8`) | Hal ini normal; FILCAST sengaja menyaring Bluetooth virtual agar hanya membaca mikrokontroler USB fisik. |
| Data masuk tetapi grafik Pemantauan tidak berubah | Sumber dashboard aktif masih `SIMULASI` sedangkan data masuk ke `PENGGUNA` | Klik **`Beralih sumber dan pantau`** pada banner kuning di bagian atas Pemantauan, atau ubah Sumber data ke `PENGGUNA` di Pengaturan. |
| ESP32 Wi-Fi mendapat respons `HTTP 401` atau `400` | Token / `X-FILCAST-Device-ID` salah, perangkat nonaktif, atau `cartridge_id` belum didaftarkan / sudah ditutup | Periksa header `Authorization: Bearer <token>`, aktifkan kembali perangkat di menu **Perangkat**, atau daftarkan cartridge aktif baru. |
| Pesan `Estimasi RUV: belum tersedia` | Jumlah siklus tertutup yang layak pada sumber aktif kurang dari 3 | Teruskan pemantauan kurva hidraulik nyata dan metrik beban pada gauge; model Random Forest akan terlatih otomatis begitu >= 3 siklus selesai dan ditutup. |
| Ikon `FILCAST.exe` di Windows Explorer terlihat lama/ter-cache | Cache thumbnail ikon Windows Explorer | Klik kanan folder -> Refresh atau tekan F5; file `FILCAST.exe` sudah tertanam resource ikon multi-resolusi `16x16` sampai `256x256`. |
