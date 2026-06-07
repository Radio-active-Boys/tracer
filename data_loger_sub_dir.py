import os
import csv
import json
import time
import psutil
import getpass
import matplotlib.pyplot as plt
from datetime import datetime
from collections import defaultdict

# ================== BASIC PATHS ==================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data/sub")
STATE_FILE = os.path.join(BASE_DIR, "run_state.json")

os.makedirs(DATA_DIR, exist_ok=True)

DISK_CSV = os.path.join(DATA_DIR, "disk_daily.csv")
FOLDER_CSV = os.path.join(DATA_DIR, "folder_sizes.csv")
ALERT_CSV = os.path.join(DATA_DIR, "folder_growth_alerts.csv")

DRIVE = "C:\\"
ALERT_THRESHOLD_MB = 100

# ================== USER AUTO-DETECT ==================

USERNAME = getpass.getuser()
USER_HOME = os.path.join("C:\\Users", USERNAME)

# ================== FOLDER TARGETS ==================

TRACK_FOLDERS = {
    "Users": USER_HOME,
    "ProgramFiles": "C:\\Program Files",
    "ProgramFiles_x86": "C:\\Program Files (x86)",
    "Windows": "C:\\Windows",
    "Temp": os.environ.get("TEMP", "")
}

TRACK_SUBFOLDERS = {
    "Users_AppData_Local": os.path.join(USER_HOME, "AppData", "Local"),
    "Users_AppData_Roaming": os.path.join(USER_HOME, "AppData", "Roaming"),
    "Windows_WinSxS": "C:\\Windows\\WinSxS",
    "Windows_SoftwareDistribution": "C:\\Windows\\SoftwareDistribution",
    "Windows_Defender": "C:\\ProgramData\\Microsoft\\Windows Defender",
    "Windows_Search": "C:\\ProgramData\\Microsoft\\Search",
}

# ================== SAFE CLEANUP TARGETS ==================

SAFE_CLEANUP_PATHS = {
    "User_Temp": os.environ.get("TEMP"),
    "Windows_Temp": "C:\\Windows\\Temp",
    "Pip_Cache": os.path.join(USER_HOME, "AppData", "Local", "pip", "Cache"),
    "Npm_Cache": os.path.join(USER_HOME, "AppData", "Local", "npm-cache"),
}

# ================== RUN-ONCE-PER-DAY ==================

def already_ran_today():
    today = datetime.now().strftime("%Y-%m-%d")
    if not os.path.exists(STATE_FILE):
        return False
    try:
        with open(STATE_FILE, "r") as f:
            return json.load(f).get("last_run") == today
    except:
        return False

def mark_ran_today():
    with open(STATE_FILE, "w") as f:
        json.dump({"last_run": datetime.now().strftime("%Y-%m-%d")}, f)

# ================== CSV WRITER ==================

def write_csv(path, row):
    exists = os.path.exists(path) 
    with open(path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=row.keys())
        if not exists:
            writer.writeheader()
        writer.writerow(row)

# ================== SIZE CALCULATOR ==================

def folder_size(path):
    total = 0
    for root, _, files in os.walk(path):
        for file in files:
            try:
                total += os.path.getsize(os.path.join(root, file))
            except:
                pass
    return round(total / (1024 ** 3), 2)

# ================== PREVIOUS SIZE ==================

def get_previous_size(folder):
    if not os.path.exists(FOLDER_CSV):
        return None
    last = None
    with open(FOLDER_CSV, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["folder"] == folder:
                last = row
    return float(last["size_gb"]) if last else None

# ================== LOGGING ==================

def log_disk():
    d = psutil.disk_usage(DRIVE)
    write_csv(DISK_CSV, {
        "date": datetime.now().strftime("%Y-%m-%d"),
        "used_gb": round(d.used / (1024**3), 2),
        "free_gb": round(d.free / (1024**3), 2)
    })

def log_folders():
    today = datetime.now().strftime("%Y-%m-%d")
    targets = {**TRACK_FOLDERS, **TRACK_SUBFOLDERS}

    for name, path in targets.items():
        if not path or not os.path.exists(path):
            continue

        size_gb = folder_size(path)
        prev = get_previous_size(name)
        growth_mb = round((size_gb - prev) * 1024, 2) if prev else None

        write_csv(FOLDER_CSV, {
            "date": today,
            "folder": name,
            "size_gb": size_gb,
            "growth_mb": growth_mb
        })

        if growth_mb and growth_mb >= ALERT_THRESHOLD_MB:
            write_csv(ALERT_CSV, {
                "date": today,
                "folder": name,
                "growth_mb": growth_mb,
                "path": path
            })
            print(f"⚠ ALERT: {name} grew {growth_mb} MB")

# ================== SAFE CLEANUP ==================

def safe_cleanup():
    freed = 0
    for _, path in SAFE_CLEANUP_PATHS.items():
        if not path or not os.path.exists(path):
            continue
        for root, _, files in os.walk(path):
            for f in files:
                try:
                    fp = os.path.join(root, f)
                    freed += os.path.getsize(fp)
                    os.remove(fp)
                except:
                    pass
    print(f"🧹 Freed ~{round(freed / (1024**2), 2)} MB safely")

# ================== GRAPHING ==================

def plot_growth_trends(days=7):
    if not os.path.exists(FOLDER_CSV):
        print("📉 No folder data yet to plot.")
        return

    folder_data = defaultdict(list)

    # Collect data per folder
    with open(FOLDER_CSV, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            folder_data[row["folder"]].append(
                (row["date"], float(row["size_gb"]))
            )

    plt.figure(figsize=(10, 6))

    for folder, records in folder_data.items():
        # Keep last N records for THIS folder
        records = records[-days:]

        dates = [r[0] for r in records]
        sizes = [r[1] for r in records]

        if len(dates) < 2:
            continue  # not enough data to draw a line

        plt.plot(dates, sizes, marker="o", label=folder)

    plt.title("Folder Growth Trend (per folder)")
    plt.xlabel("Date")
    plt.ylabel("Size (GB)")
    plt.xticks(rotation=45)
    plt.legend(fontsize=8)
    plt.tight_layout()
    plt.show()

# ================== PROCESS DISK ATTRIBUTION ==================

def track_disk_processes(duration=15):
    usage = {}
    print("\n🔍 Monitoring disk-active processes...")
    start = time.time()

    while time.time() - start < duration:
        for p in psutil.process_iter(["name"]):
            try:
                for f in p.open_files():
                    usage.setdefault(p.info["name"], set()).add(f.path)
            except:
                pass
        time.sleep(1)

    print("\n📊 Top disk-active processes:")
    for proc, files in sorted(usage.items(), key=lambda x: len(x[1]), reverse=True)[:10]:
        print(f"{proc}: {len(files)} files")

# ================== MAIN ==================

if __name__ == "__main__":
    if already_ran_today():
        print("⏭ Already ran today — skipping.")
        exit(0)

    print("📊 Logging disk usage...")
    log_disk()

    print("📁 Logging folders...")
    log_folders()

    print("🧹 Cleaning safe caches...")
    safe_cleanup()

    print("📈 Plotting growth trends...")
    plot_growth_trends()

    # Optional: comment out if not needed every day
    track_disk_processes(10)

    mark_ran_today()
    print("✔ Done.")
