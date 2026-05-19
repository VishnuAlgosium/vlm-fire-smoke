import csv
import os
import re
import subprocess
import threading
import time

from app.core.config import settings
from app.core.logger import logger


CSV_FIELDS = [
    "timestamp",
    "ram_used_mb",
    "ram_total_mb",
    "ram_percent",
    "gpu_usage_percent",
    "cpu_avg_percent",
    "gpu_temp_c"
]


def parse_tegrastats(line):

    try:
        ram = re.search(r'RAM (\d+)/(\d+)MB', line)

        ram_used = int(ram.group(1)) if ram else 0
        ram_total = int(ram.group(2)) if ram else 0

        gpu = re.search(r'GR3D_FREQ (\d+)%', line)

        gpu_usage = int(gpu.group(1)) if gpu else 0

        cpu_vals = re.findall(r'(\d+)%@\d+', line)

        cpu_avg = (
            round(sum(int(v) for v in cpu_vals) / len(cpu_vals), 1)
            if cpu_vals else 0
        )

        temp = re.search(r'gpu@([\d.]+)C', line)

        gpu_temp = float(temp.group(1)) if temp else 0

        return {
            "timestamp": time.strftime('%Y-%m-%d %H:%M:%S'),
            "ram_used_mb": ram_used,
            "ram_total_mb": ram_total,
            "ram_percent": round(ram_used / ram_total * 100, 1)
            if ram_total else 0,
            "gpu_usage_percent": gpu_usage,
            "cpu_avg_percent": cpu_avg,
            "gpu_temp_c": gpu_temp
        }

    except Exception:
        return None


def start_tegrastats_logger():

    os.makedirs(
        os.path.dirname(settings.LOG_FILE),
        exist_ok=True
    )

    if not os.path.exists(settings.LOG_FILE):

        with open(settings.LOG_FILE, "w", newline="") as f:

            writer = csv.DictWriter(
                f,
                fieldnames=CSV_FIELDS
            )

            writer.writeheader()

    def run():

        process = subprocess.Popen(
            ["sudo", "tegrastats", "--interval", "1000"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True
        )

        for line in process.stdout:

            stats = parse_tegrastats(line.strip())

            if stats:

                with open(settings.LOG_FILE, "a", newline="") as f:

                    writer = csv.DictWriter(
                        f,
                        fieldnames=CSV_FIELDS
                    )

                    writer.writerow(stats)

                logger.info(
                    f"RAM:{stats['ram_used_mb']}MB "
                    f"GPU:{stats['gpu_usage_percent']}% "
                    f"CPU:{stats['cpu_avg_percent']}%"
                )

    thread = threading.Thread(
        target=run,
        daemon=True
    )

    thread.start()

    logger.info("Tegrastats logger started")