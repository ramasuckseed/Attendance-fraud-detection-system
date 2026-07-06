import numpy as np
import pandas as pd
from datetime import datetime, timedelta

# ============================================================
# SETUP AWAL
# ============================================================
np.random.seed(2026)
print("=" * 60)
print("🚀 SIMULASI DATA ABSENSI & REKONSILIASI PAYROLL")
print("=" * 60)

# ============================================================
# PROSES 1: GENERATE RAW DATA
# ============================================================
print("\n🔷 [PROSES 1] Generate Data Mentah Multi-Sistem...")

# 1.1 Master Karyawan (2.000 unik)
n_employees = 2000
employee_ids = [f"OTS-EMP-{i+1000}" for i in range(n_employees)]

branches_pool = ["Pabrik Sukabumi", "Pabrik Pasuruan", "HQ Jakarta", "Depo Sales Bandung"]
roles_pool = ["Operator Pabrik", "Sales Field", "Staff Admin"]
role_probs = [0.6, 0.2, 0.2]
branch_probs = [0.35, 0.25, 0.25, 0.15]

employee_branch = np.random.choice(branches_pool, size=n_employees, p=branch_probs)
employee_role = np.random.choice(roles_pool, size=n_employees, p=role_probs)

df_employees = pd.DataFrame({
    "Employee_ID": employee_ids,
    "Branch": employee_branch,
    "Role": employee_role
})

# 1.2 Hari kerja dalam periode 16 Mei – 15 Juni 2026
start_date = datetime(2026, 5, 16)
end_date = datetime(2026, 6, 15)
work_days = []
current = start_date
while current <= end_date:
    if current.weekday() < 5:  # Senin=0, Jumat=4
        work_days.append(current)
    current += timedelta(days=1)
print(f"📅 Total hari kerja: {len(work_days)} hari")

# 1.3 Bangun data per karyawan per hari
rows = []
for emp_id in employee_ids:
    branch = df_employees[df_employees["Employee_ID"] == emp_id]["Branch"].values[0]
    role = df_employees[df_employees["Employee_ID"] == emp_id]["Role"].values[0]
    for date in work_days:
        # Absen 5%
        if np.random.rand() < 0.05:
            continue

        # Jam masuk & pulang berdasarkan role
        if role == "Operator Pabrik":
            in_hour = np.random.uniform(6.5, 7.5)
            out_hour = np.random.uniform(16.0, 18.0)
        elif role == "Sales Field":
            in_hour = np.random.uniform(8.0, 9.5)
            out_hour = np.random.uniform(17.0, 20.0)
        else:  # Staff Admin
            in_hour = np.random.uniform(8.0, 9.0)
            out_hour = np.random.uniform(17.0, 18.5)

        # OT aktual (selisih dari 17.00, dibulatkan 0.5)
        normal_out = 17.0
        raw_ot = max(0, out_hour - normal_out)
        actual_ot = round(raw_ot * 2) / 2

        # Klaim ERP (10% markup)
        if np.random.rand() < 0.10:
            markup = actual_ot * np.random.uniform(0.1, 0.3) + 0.5
            claimed_ot = actual_ot + markup
        else:
            claimed_ot = actual_ot
        claimed_ot = round(claimed_ot * 2) / 2

        # Anomali pulang kosong (4%)
        if np.random.rand() < 0.04:
            out_hour = np.nan
            claimed_ot = np.nan

        rows.append({
            "Date": date,
            "Employee_ID": emp_id,
            "Branch": branch,
            "Role": role,
            "Fingerprint_In": in_hour,
            "Fingerprint_Out": out_hour,
            "Actual_OT_Hrs": actual_ot if not np.isnan(out_hour) else np.nan,
            "ERP_Claimed_OT_Hrs": claimed_ot,
            "Working_Hours": out_hour - in_hour if not np.isnan(out_hour) else np.nan
        })

df_raw = pd.DataFrame(rows)
df_raw["Payroll_Period"] = "16 Mei - 15 Juni 2026"
print(f"✔️ Data mentah: {len(df_raw):,} baris")

# Export raw
raw_filename = f"data_mentah_absensi_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
df_raw.to_csv(raw_filename, index=False)
print(f"📁 Data mentah tersimpan: {raw_filename}")

# ============================================================
# PROSES 2: DATA CLEANSING
# ============================================================
print("\n🔷 [PROSES 2] Pembersihan Data...")
df_clean = df_raw.copy()

# 2.1 Imputasi Fingerprint_In (jika ada)
missing_in = df_clean["Fingerprint_In"].isna().sum()
if missing_in > 0:
    role_median_in = df_clean.groupby("Role")["Fingerprint_In"].median()
    for role in role_median_in.index:
        mask = (df_clean["Role"] == role) & (df_clean["Fingerprint_In"].isna())
        df_clean.loc[mask, "Fingerprint_In"] = role_median_in[role]
    print(f"✅ {missing_in} baris Fingerprint_In diimputasi dengan median per role.")

# 2.2 Imputasi Fingerprint_Out yang hilang
checkout_was_nan = df_clean["Fingerprint_Out"].isna()

def impute_checkout(row):
    if pd.isna(row["Fingerprint_Out"]):
        estimated = row["Fingerprint_In"] + 9.0  # 8 kerja + 1 istirahat
        estimated = max(17.0, estimated)
        return round(estimated * 2) / 2
    return row["Fingerprint_Out"]

df_clean["Fingerprint_Out"] = df_clean.apply(impute_checkout, axis=1)
df_clean["Is_Checkout_Imputed"] = checkout_was_nan
print(f"✅ {checkout_was_nan.sum()} baris Fingerprint_Out diimputasi.")

# 2.3 Hitung jam kerja bersih (setelah potong 1 jam istirahat)
df_clean["Actual_Work_Hrs_Net"] = (df_clean["Fingerprint_Out"] - df_clean["Fingerprint_In"] - 1.0).clip(lower=0)

# 2.4 Hitung OT dari mesin (konsisten: selisih dari 17.00, bulat 0.5)
df_clean["Calculated_Machine_OT_Hrs"] = (df_clean["Fingerprint_Out"] - 17.0).clip(lower=0)
df_clean["Calculated_Machine_OT_Hrs"] = (df_clean["Calculated_Machine_OT_Hrs"] * 2).round() / 2

# 2.5 Validasi data
df_clean["Data_Error"] = df_clean["Fingerprint_Out"] < df_clean["Fingerprint_In"]
df_clean.loc[df_clean["Calculated_Machine_OT_Hrs"] > 8, "Data_Error"] = True
df_clean["Data_Quality"] = df_clean.apply(
    lambda r: "Error" if r["Data_Error"] else ("Imputed" if r["Is_Checkout_Imputed"] else "Valid"), axis=1
)

print(f"⚠️ Data error: {df_clean['Data_Error'].sum():,} baris")
print(f"📊 Kualitas data: {df_clean['Data_Quality'].value_counts().to_dict()}")

# Export data bersih
clean_filename = f"data_bersih_absensi_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
df_clean.to_csv(clean_filename, index=False)
print(f"📁 Data bersih tersimpan: {clean_filename}")

# ============================================================
# PROSES 3: DETEKSI KECURANGAN (FRAUD)
# ============================================================
print("\n🔷 [PROSES 3] Deteksi Kecurangan...")

# Hanya data valid (bukan error)
fraud_df = df_clean[~df_clean["Data_Error"]].copy()
# Isi klaim ERP yang hilang dengan 0
fraud_df["ERP_Claimed_OT_Hrs"] = fraud_df["ERP_Claimed_OT_Hrs"].fillna(0)

# Hitung selisih
fraud_df["OT_Discrepancy"] = fraud_df["ERP_Claimed_OT_Hrs"] - fraud_df["Calculated_Machine_OT_Hrs"]

# Flag fraud jika selisih > 0.5 jam
fraud_df["Fraud_Flag"] = fraud_df["OT_Discrepancy"] > 0.5

# Severity
def severity(val):
    if val <= 0.5:
        return "Normal"
    elif val <= 1.5:
        return "Ringan"
    elif val <= 3.0:
        return "Sedang"
    else:
        return "Berat"

fraud_df["Fraud_Severity"] = fraud_df["OT_Discrepancy"].apply(severity)

# Statistik
total_valid = len(fraud_df)
fraud_count = fraud_df["Fraud_Flag"].sum()
print(f"📊 Total baris valid: {total_valid:,}")
print(f"🚨 Terdeteksi {fraud_count:,} baris fraud ({fraud_count/total_valid*100:.2f}%)")
print("Distribusi severity:")
print(fraud_df["Fraud_Severity"].value_counts())

# Export data fraud (hanya yang terindikasi)
fraud_only = fraud_df[fraud_df["Fraud_Flag"]]
if len(fraud_only) > 0:
    fraud_filename = f"data_fraud_detected_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    fraud_only.to_csv(fraud_filename, index=False)
    print(f"📁 Data fraud tersimpan: {fraud_filename} ({len(fraud_only):,} baris)")

# ============================================================
# PROSES 4: REKONSILIASI & AUDIT KEBOCORAN BIAYA
# ============================================================
print("\n🔷 [PROSES 4] Rekonsiliasi & Audit Kebocoran Biaya...")

df_recon = fraud_df.copy()  # sudah valid

# 4.1 Rate OT per role (dinamis)
ot_rate_map = {
    "Operator Pabrik": 25000,
    "Staff Admin": 30000,
    "Sales Field": 35000
}
df_recon["OT_Rate"] = df_recon["Role"].map(ot_rate_map).fillna(25000)

# 4.2 Hitung leakage (hanya jika variance > 0)
df_recon["OT_Variance_Hrs"] = df_recon["OT_Discrepancy"]  # sudah dihitung
df_recon["Overtime_Leakage_IDR"] = np.where(
    df_recon["OT_Variance_Hrs"] > 0,
    df_recon["OT_Variance_Hrs"] * df_recon["OT_Rate"],
    0
)

# 4.3 Agregasi
# Per cabang
summary_branch = df_recon.groupby("Branch")["Overtime_Leakage_IDR"].sum().reset_index()
summary_branch.columns = ["Branch", "Total_Leakage_IDR"]
summary_branch = summary_branch.sort_values("Total_Leakage_IDR", ascending=False)

# Per role
summary_role = df_recon.groupby("Role")["Overtime_Leakage_IDR"].sum().reset_index()
summary_role.columns = ["Role", "Total_Leakage_IDR"]
summary_role = summary_role.sort_values("Total_Leakage_IDR", ascending=False)

# Per karyawan (top 5)
summary_employee = df_recon.groupby("Employee_ID")["Overtime_Leakage_IDR"].sum().reset_index()
summary_employee.columns = ["Employee_ID", "Total_Leakage_IDR"]
summary_employee = summary_employee.sort_values("Total_Leakage_IDR", ascending=False)

# 4.4 Cetak ringkasan
print("\n📊 Total Leakage per Cabang:")
print(summary_branch.to_string(index=False))

print("\n📊 Total Leakage per Role:")
print(summary_role.to_string(index=False))

print("\n🏆 Top 5 Karyawan dengan Leakage Tertinggi:")
print(summary_employee.head(5).to_string(index=False))

total_leakage = df_recon["Overtime_Leakage_IDR"].sum()
print(f"\n💰 Total kerugian perusahaan (leakage): Rp {total_leakage:,.2f}")

# 4.5 Export detail rekonsiliasi + summary
timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

recon_detail_filename = f"rekonsiliasi_detail_{timestamp}.csv"
df_recon.to_csv(recon_detail_filename, index=False)
print(f"\n📁 Detail rekonsiliasi tersimpan: {recon_detail_filename}")

summary_branch.to_csv(f"summary_leakage_branch_{timestamp}.csv", index=False)
summary_role.to_csv(f"summary_leakage_role_{timestamp}.csv", index=False)
summary_employee.to_csv(f"summary_leakage_employee_{timestamp}.csv", index=False)

print("\n✅ SEMUA PROSES SELESAI.")
print("=" * 60)