import pandas as pd
import numpy as np
from datetime import datetime
import glob
import os

print("=" * 60)
print("🔍 AUDIT REPORT GENERATOR - OVERTIME LEAKAGE")
print("=" * 60)

# ---------- 1. Cari file rekonsiliasi terbaru ----------
pattern = "rekonsiliasi_detail_*.csv"
files = glob.glob(pattern)
if not files:
    print(f"❌ Tidak ditemukan file dengan pola '{pattern}'.")
    print("   Pastikan Anda sudah menjalankan data_cleansing_recon.py terlebih dahulu.")
    exit()

# Ambil file terbaru berdasarkan timestamp
latest_file = max(files, key=os.path.getctime)
print(f"📂 Membaca file: {latest_file}")

# ---------- 2. Baca data ----------
df = pd.read_csv(latest_file, parse_dates=["Date"])

# Konversi kolom yang mungkin jadi NaN/string
df["ERP_Claimed_OT_Hrs"] = pd.to_numeric(df["ERP_Claimed_OT_Hrs"], errors="coerce").fillna(0)
df["Calculated_Machine_OT_Hrs"] = pd.to_numeric(df["Calculated_Machine_OT_Hrs"], errors="coerce").fillna(0)
df["OT_Discrepancy"] = pd.to_numeric(df["OT_Discrepancy"], errors="coerce").fillna(0)

# ---------- 3. Pastikan kolom Overtime_Leakage_IDR ada, hitung jika tidak ----------
if "Overtime_Leakage_IDR" not in df.columns:
    print("⚠️ Kolom Overtime_Leakage_IDR tidak ditemukan, akan dihitung ulang.")
    ot_rate_map = {
        "Operator Pabrik": 25000,
        "Staff Admin": 30000,
        "Sales Field": 35000
    }
    df["OT_Rate"] = df["Role"].map(ot_rate_map).fillna(25000)
    df["Overtime_Leakage_IDR"] = np.where(
        df["OT_Variance_Hrs"] > 0,
        df["OT_Variance_Hrs"] * df["OT_Rate"],
        0
    )
else:
    print("✅ Kolom Overtime_Leakage_IDR sudah ada.")

# ---------- 4. Tambahkan kolom audit manual ----------
def assign_priority(leakage):
    if leakage <= 0:
        return "Tidak Ada Leakage"
    elif leakage <= 25000:
        return "Rendah"
    elif leakage <= 75000:
        return "Sedang"
    else:
        return "Tinggi"

df["Audit_Priority"] = df["Overtime_Leakage_IDR"].apply(assign_priority)
df["Audit_Status"] = "Pending Review"
df["Auditor_Assigned"] = ""
df["Investigation_Notes"] = ""
df["Final_Action"] = ""

# Flag jika checkout diimputasi (jika kolom ada)
if "Is_Checkout_Imputed" in df.columns:
    df["Is_Imputed_Checkout"] = df["Is_Checkout_Imputed"]
else:
    df["Is_Imputed_Checkout"] = False

# ---------- 5. Hitung metrik untuk Executive Summary ----------
total_transaksi = len(df)
total_fraud = df["Fraud_Flag"].sum() if "Fraud_Flag" in df.columns else 0
total_leakage = df["Overtime_Leakage_IDR"].sum()
avg_leakage_per_fraud = df[df["Fraud_Flag"]]["Overtime_Leakage_IDR"].mean() if total_fraud > 0 else 0

# Top 3 branch
top_branches = df.groupby("Branch")["Overtime_Leakage_IDR"].sum().sort_values(ascending=False).head(3)
top_branch_name = top_branches.index[0] if len(top_branches) > 0 else "-"
top_branch_value = top_branches.iloc[0] if len(top_branches) > 0 else 0

# Top 5 employees
top_employees = df.groupby("Employee_ID")["Overtime_Leakage_IDR"].sum().sort_values(ascending=False).head(5)

# Severity distribution (jika ada)
if "Fraud_Severity" in df.columns:
    severity_dist = df["Fraud_Severity"].value_counts().to_dict()
else:
    severity_dist = {}

# ---------- 6. Cetak Executive Summary di console ----------
print("\n" + "="*70)
print("📊 EXECUTIVE SUMMARY REPORT - OVERTIME LEAKAGE AUDIT")
print("="*70)
print(f"Periode              : 16 Mei - 15 Juni 2026")
print(f"Total Transaksi      : {total_transaksi:,} baris")
print(f"Total Fraud Terdeteksi : {total_fraud:,} baris ({total_fraud/total_transaksi*100:.2f}%)")
print(f"Total Kerugian (Leakage) : Rp {total_leakage:,.2f}")
print(f"Rata-rata Leakage per Fraud : Rp {avg_leakage_per_fraud:,.2f}")
print("-"*70)
print("🏢 TOP 3 CABANG DENGAN LEAKAGE TERTINGGI:")
for i, (branch, value) in enumerate(top_branches.items(), 1):
    print(f"   {i}. {branch} : Rp {value:,.2f}")
print("-"*70)
print("👤 TOP 5 KARYAWAN DENGAN LEAKAGE TERTINGGI:")
for i, (emp_id, value) in enumerate(top_employees.items(), 1):
    emp_data = df[df["Employee_ID"] == emp_id].iloc[0]
    print(f"   {i}. {emp_id} ({emp_data['Role']} - {emp_data['Branch']}) : Rp {value:,.2f}")
print("-"*70)
if severity_dist:
    print("📈 SEVERITY DISTRIBUTION:")
    for severity, count in severity_dist.items():
        pct = count/total_transaksi*100
        print(f"   {severity} : {count} transaksi ({pct:.2f}%)")
print("-"*70)
print("🎯 REKOMENDASI STRATEGIS UNTUK MANAJEMEN:")
if total_leakage > 500000:
    print("   ⚠️  LEAKAGE MELEBIHI Rp 500.000! Prioritaskan audit mendalam.")
else:
    print("   ✅  Leakage dalam batas toleransi. Tetap lakukan sample audit.")
if top_branch_value > total_leakage * 0.4 and total_leakage > 0:
    print(f"   🔥  Cabang '{top_branch_name}' menyumbang >40% leakage. Periksa proses approval lembur di cabang ini.")
if total_fraud > 100:
    print("   📋  Jumlah fraud >100 transaksi. Evaluasi kebijakan klaim lembur manual di ERP.")
print("="*70)

# ---------- 7. Export file audit dan summary ----------
timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

# A. Detail audit ready
audit_filename = f"audit_ready_detail_{timestamp}.csv"
df.to_csv(audit_filename, index=False)
print(f"\n📁 File detail siap audit: {audit_filename}")

# B. Executive summary (CSV)
summary_data = {
    "Metric": [
        "Periode",
        "Total Transaksi",
        "Total Fraud Terdeteksi",
        "Persentase Fraud",
        "Total Kerugian (Leakage)",
        "Rata-rata Leakage per Fraud",
        "Cabang dengan Leakage Tertinggi",
        "Nilai Leakage Cabang Tertinggi",
        "Karyawan dengan Leakage Tertinggi",
        "Nilai Leakage Karyawan Tertinggi"
    ],
    "Value": [
        "16 Mei - 15 Juni 2026",
        f"{total_transaksi:,}",
        f"{total_fraud:,}",
        f"{total_fraud/total_transaksi*100:.2f}%",
        f"Rp {total_leakage:,.2f}",
        f"Rp {avg_leakage_per_fraud:,.2f}",
        top_branch_name,
        f"Rp {top_branch_value:,.2f}",
        top_employees.index[0] if len(top_employees) > 0 else "-",
        f"Rp {top_employees.iloc[0]:,.2f}" if len(top_employees) > 0 else "Rp 0"
    ]
}
df_summary = pd.DataFrame(summary_data)
exec_summary_filename = f"executive_summary_{timestamp}.csv"
df_summary.to_csv(exec_summary_filename, index=False)
print(f"📁 Executive Summary (CSV): {exec_summary_filename}")

# C. Top 5 karyawan (untuk tim investigasi)
if len(top_employees) > 0:
    top_emp_df = pd.DataFrame({
        "Employee_ID": top_employees.index,
        "Total_Leakage_IDR": top_employees.values
    })
    top_emp_df["Role"] = top_emp_df["Employee_ID"].apply(
        lambda x: df[df["Employee_ID"] == x].iloc[0]["Role"] if len(df[df["Employee_ID"] == x]) > 0 else ""
    )
    top_emp_df["Branch"] = top_emp_df["Employee_ID"].apply(
        lambda x: df[df["Employee_ID"] == x].iloc[0]["Branch"] if len(df[df["Employee_ID"] == x]) > 0 else ""
    )
    top_emp_filename = f"top5_employees_priority_{timestamp}.csv"
    top_emp_df.to_csv(top_emp_filename, index=False)
    print(f"📁 Top 5 karyawan prioritas: {top_emp_filename}")

print("\n✅ PROSES AUDIT REPORT SELESAI.")
print("="*60)
print("📌 INSTRUKSI UNTUK TIM AUDIT:")
print("   1. Buka file 'audit_ready_detail_*.csv' di Excel.")
print("   2. Filter kolom 'Audit_Priority' = 'Tinggi' atau 'Sedang'.")
print("   3. Isi kolom 'Audit_Status' dan 'Investigation_Notes' berdasarkan temuan lapangan.")
print("   4. Laporkan hasil ke manajemen menggunakan 'executive_summary_*.csv'.")
print("="*60)