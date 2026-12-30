"""System resource and hardware budget snapshot (Phase 7)."""

from __future__ import annotations

import os
import shutil
import subprocess
from typing import Any


def capture_resource_snapshot(target_dir: str = "/home/antigravity") -> dict[str, Any]:
    """Capture CPU, RAM, disk, and GPU/VRAM availability without external dependencies."""
    cpu_count = os.cpu_count() or 1
    ram_total_gb = None
    ram_avail_gb = None
    try:
        with open("/proc/meminfo", "r", encoding="utf-8") as fh:
            info = {}
            for line in fh:
                parts = line.split(":")
                if len(parts) == 2:
                    info[parts[0].strip()] = int(parts[1].strip().split()[0])
            if "MemTotal" in info:
                ram_total_gb = round(info["MemTotal"] / (1024 ** 2), 2)
            if "MemAvailable" in info:
                ram_avail_gb = round(info["MemAvailable"] / (1024 ** 2), 2)
    except OSError:
        pass

    du = shutil.disk_usage(target_dir)
    gpu_name = None
    vram_mb = None
    try:
        proc = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=3,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            parts = proc.stdout.strip().splitlines()[0].split(",")
            gpu_name = parts[0].strip()
            vram_mb = float(parts[1].strip())
    except Exception:  # noqa: BLE001
        pass

    return {
        "cpu_count": cpu_count,
        "ram_total_gb": ram_total_gb,
        "ram_available_gb": ram_avail_gb,
        "disk_free_gb": round(du.free / (1024 ** 3), 2),
        "gpu_detected": gpu_name is not None,
        "gpu_name": gpu_name or "none (CPU fallback)",
        "vram_mb": vram_mb,
        "cpu_fallback": gpu_name is None,
    }
