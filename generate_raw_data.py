import numpy as np
import pandas as pd
from datetime import datetime, timedelta

np.random.seed(2026)
print("🔷 [PROSES 1] Simulasi Data Absensi untuk 2.000 Karyawan (Periode 16 Mei – 15 Juni 2026)")

# ---------- 1. Master Data Karyawan (2.000 unik) ----------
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

# ---------- 2. Generate semua hari kerja dalam periode 16 Mei – 15 Juni 2026 ----------
start_date = datetime(2026, 5, 16)
end_date = datetime(2026, 6, 15)
work_days = []
current = start_date
while current <= end_date:
    if current.weekday() < 5:  # Senin=0, Jumat=4
        work_days.append(current)
    current += timedelta(days=1)

print(f"📅 Total hari kerja dalam periode: {len(work_days)} hari")

# ---------- 3. Bangun data per karyawan per hari ----------
rows = []
for emp_id in employee_ids:
    # Ambil atribut karyawan dari master
    branch = df_employees[df_employees["Employee_ID"] == emp_id]["Branch"].values[0]
    role = df_employees[df_employees["Employee_ID"] == emp_id]["Role"].values[0]
    
    for date in work_days:
        # Simulasi kehadiran (95% hadir)
        if np.random.rand() < 0.05:
            continue  # skip (absen)
        
        # Generate jam kerja berdasarkan role
        if role == "Operator Pabrik":
            in_hour = np.random.uniform(6.5, 7.5)
            out_hour = np.random.uniform(16.0, 18.0)
        elif role == "Sales Field":
            in_hour = np.random.uniform(8.0, 9.5)
            out_hour = np.random.uniform(17.0, 20.0)
        else:  # Staff Admin
            in_hour = np.random.uniform(8.0, 9.0)
            out_hour = np.random.uniform(17.0, 18.5)
        
        # Hitung OT aktual (float, dibulatkan ke 0.5 jam)
        normal_out = 17.0
        raw_ot = max(0, out_hour - normal_out)
        actual_ot = round(raw_ot * 2) / 2
        
        # Simulasi klaim OT di ERP (markup 10% kasus)
        if np.random.rand() < 0.10:
            markup = actual_ot * np.random.uniform(0.1, 0.3) + 0.5
            claimed_ot = actual_ot + markup
        else:
            claimed_ot = actual_ot
        claimed_ot = round(claimed_ot * 2) / 2
        
        # Anomali: 4% kemungkinan pulang tidak tercatat (NaN)
        if np.random.rand() < 0.04:
            out_hour = np.nan
            claimed_ot = np.nan  # OT tidak valid
        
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

# ---------- 4. DataFrame final ----------
df_raw = pd.DataFrame(rows)

# Tambahkan kolom periode payroll (untuk identifikasi)
df_raw["Payroll_Period"] = "16 Mei - 15 Juni 2026"

print(f"✔️ Berhasil membuat {len(df_raw)} baris data (kehadiran + anomali).")
print("Contoh 5 data pertama:")
print(df_raw.head())

# ---------- 5. Ekspor ke CSV dengan timestamp ----------
timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
filename = f"data_absensi_2000karyawan_16Mei-15Juni2026_{timestamp}.csv"
df_raw.to_csv(filename, index=False)
print(f"✅ File CSV tersimpan: {filename}")
print(f"📊 Dimensi: {df_raw.shape[0]} baris × {df_raw.shape[1]} kolom")