# Panduan Lengkap Simulasi Data Absensi, Deteksi Fraud, dan Audit Overtime

Dokumen ini menjelaskan rangkaian skrip Python untuk mensimulasikan data absensi karyawan, membersihkan data, mendeteksi indikasi kecurangan klaim lembur (overtime), dan menyiapkan laporan audit eksekutif. Seluruh proses dirancang untuk mendukung tim HR, Finance, dan Internal Audit dalam melakukan rekonsiliasi antara data mesin absensi dan sistem ERP Payroll.

---

## 📌 Tujuan Proyek

- **Mensimulasikan** data mentah multi‑sistem (mesin absensi + ERP) hingga ribuan baris.
- **Membersihkan** data dari anomali (fingerprint out hilang, data error, dll.) dan menstandarkan perhitungan jam kerja & lembur.
- **Mendeteksi** potensi kecurangan (fraud) dengan membandingkan klaim OT dari ERP dengan hasil kalkulasi mesin.
- **Menghitung** kebocoran biaya (leakage) akibat selisih klaim yang tidak wajar.
- **Menyiapkan** berkas audit manual dan laporan eksekutif untuk manajemen.

---

## 🧱 Arsitektur Skrip

Proyek terdiri dari dua skrip utama:

| File | Fungsi |
|------|--------|
| `data_cleansing_recon.py` | Menjalankan **Proses 1 s.d. 4** secara berurutan: generate data → cleansing → deteksi fraud → rekonsiliasi & agregasi. |
| `audit_report_generator.py` | **Proses 5 (opsional)** : membaca hasil rekonsiliasi, menambahkan kolom audit, dan menghasilkan laporan eksekutif & berkas siap audit. |

---

## 🔄 Alur Proses

### Proses 1 – Generate Raw Data
- Membuat master data 2.000 karyawan unik dengan atribut `Branch` dan `Role`.
- Menghasilkan data kehadiran untuk setiap hari kerja dalam periode **16 Mei – 15 Juni 2026** (Senin–Jumat).
- Setiap transaksi berisi:
  - `Date`, `Employee_ID`, `Branch`, `Role`
  - `Fingerprint_In` dan `Fingerprint_Out` (dalam jam desimal)
  - `Actual_OT_Hrs` (dihitung dari selisih dengan jam pulang normal 17.00, dibulatkan ke 0,5 jam)
  - `ERP_Claimed_OT_Hrs` (simulasi klaim manual, dengan 10% markup acak)
  - `Working_Hours` (selisih out – in, jika ada)
- Simulasi anomali: 4% data `Fingerprint_Out` hilang (NaN), dan 5% karyawan tidak masuk (absen).

**Output** → `data_mentah_absensi_YYYYMMDD_HHMMSS.csv`

---

### Proses 2 – Data Cleansing
- Mengimputasi `Fingerprint_In` yang hilang (jika ada) dengan median per `Role`.
- Mengimputasi `Fingerprint_Out` yang hilang dengan estimasi: `In + 9 jam` (8 kerja + 1 istirahat), minimal 17.00, dibulatkan ke 0,5 jam.
- Menambahkan flag `Is_Checkout_Imputed`.
- Menghitung jam kerja bersih (`Actual_Work_Hrs_Net = Out - In - 1`).
- Menghitung ulang OT dari mesin (`Calculated_Machine_OT_Hrs`), konsisten dengan definisi selisih dari 17.00.
- Validasi data: menandai `Data_Error` jika `Out < In` atau `OT > 8` jam.
- Menambahkan kolom `Data_Quality` (Valid / Imputed / Error).

**Output** → `data_bersih_absensi_YYYYMMDD_HHMMSS.csv`

---

### Proses 3 – Deteksi Kecurangan (Fraud)
- Menggunakan data **valid** (tidak error).
- Mengisi klaim ERP yang hilang dengan 0.
- Menghitung selisih `OT_Discrepancy = ERP_Claimed_OT_Hrs - Calculated_Machine_OT_Hrs`.
- Memberi flag `Fraud_Flag = True` jika selisih > 0,5 jam.
- Mengelompokkan severity: Normal (≤0,5), Ringan (0,5–1,5), Sedang (1,5–3), Berat (>3).
- Mengekspor data fraud saja (jika ada).

**Output** → `data_fraud_detected_YYYYMMDD_HHMMSS.csv`

---

### Proses 4 – Rekonsiliasi & Audit Kebocoran Biaya
- Menggunakan data valid dari Proses 3.
- Menetapkan tarif lembur per role (Operator 25.000, Staff 30.000, Sales 35.000).
- Menghitung `Overtime_Leakage_IDR` jika `OT_Variance > 0`.
- Melakukan agregasi:
  - Total leakage per `Branch`
  - Total leakage per `Role`
  - Total leakage per `Employee_ID` (diurutkan menurun)
- Mencetak ringkasan di konsol.
- Mengekspor:
  - Detail rekonsiliasi (semua baris)
  - Summary per branch, per role, per employee

**Output** → 
- `rekonsiliasi_detail_YYYYMMDD_HHMMSS.csv`
- `summary_leakage_branch_YYYYMMDD_HHMMSS.csv`
- `summary_leakage_role_YYYYMMDD_HHMMSS.csv`
- `summary_leakage_employee_YYYYMMDD_HHMMSS.csv`

---

### Proses 5 (Opsional) – Audit Report Generator
Skrip terpisah yang membaca file `rekonsiliasi_detail_*.csv` terbaru dan menghasilkan:

- **Kolom tambahan untuk audit manual**:
  - `Audit_Priority` (Tidak Ada Leakage / Rendah / Sedang / Tinggi)
  - `Audit_Status` (Pending Review)
  - `Auditor_Assigned`, `Investigation_Notes`, `Final_Action`
  - `Is_Imputed_Checkout` (flag bantuan)

- **Executive Summary** (dicetak di konsol dan diekspor ke CSV):
  - Total transaksi, total fraud, total leakage, rata‑rata leakage per fraud
  - Top 3 branch dan Top 5 karyawan dengan leakage tertinggi
  - Distribusi severity
  - Rekomendasi strategis (contoh: jika leakage > Rp500.000, atau satu branch menyumbang >40% leakage)

- **File output**:
  - `audit_ready_detail_YYYYMMDD_HHMMSS.csv` – siap diedit di Excel oleh tim audit
  - `executive_summary_YYYYMMDD_HHMMSS.csv` – laporan ringkas untuk manajemen
  - `top5_employees_priority_YYYYMMDD_HHMMSS.csv` – daftar prioritas investigasi

---

## 🖥️ Prasyarat & Instalasi

- Python 3.8 atau lebih baru
- Library: `pandas`, `numpy` (dan `glob`, `os` yang sudah bawaan)

Instalasi library (jika belum ada):
```bash
pip install pandas numpy