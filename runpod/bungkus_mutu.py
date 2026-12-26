#!/usr/bin/env python3
"""Runs the recipe's quality.py with several groups side by side.

    python runpod/bungkus_mutu.py /opt/recipe/scripts/quality.py --out quality.json --group "PR1 model=/state/..." --group ...

quality.py scores one clip at a time, and onnxruntime starts a thread for every core of the host, not of the Pod. On 24 of 112
cores that took 2 seconds per clip and starved every other job. Here each group gets its own process with two threads.
The scores and the output file stay the same.
"""
import argparse
import functools
import json
import os
import runpy
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

UTAS = 2


def inti():
    """The cores this container may use; os.cpu_count() is the whole host's."""
    try:
        kuota, periode = Path("/sys/fs/cgroup/cpu.max").read_text().split()
        return max(1, int(kuota) // int(periode))
    except (OSError, ValueError):
        return os.cpu_count() or 1


def satu(argumen):
    import torch
    import torchmetrics.functional.audio.dnsmos as dnsmos
    torch.set_num_threads(UTAS)
    dnsmos.deep_noise_suppression_mean_opinion_score = functools.partial(dnsmos.deep_noise_suppression_mean_opinion_score, num_threads=UTAS)
    sys.argv = argumen
    runpy.run_path(argumen[0], run_name="__main__")


def semua(skrip, keluar, kelompok):
    def jalankan(i):
        berkas = Path(sementara) / f"{i}.json"
        subprocess.run([sys.executable, __file__, "--satu", skrip, "--out", str(berkas), "--group", kelompok[i]], check=True)
        return json.loads(berkas.read_text(encoding="utf-8"))
    # a third of the cores stays free for the jobs that run at the same time
    with tempfile.TemporaryDirectory() as sementara, ThreadPoolExecutor(max(1, inti() * 2 // 3 // UTAS)) as kolam:
        hasil = list(kolam.map(jalankan, range(len(kelompok))))
    keluar.parent.mkdir(parents=True, exist_ok=True)
    keluar.write_text(json.dumps({**hasil[0], "groups": {n: g for h in hasil for n, g in h["groups"].items()}}, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    if sys.argv[1] == "--satu":
        satu(sys.argv[2:])
    else:
        p = argparse.ArgumentParser()
        p.add_argument("skrip")
        p.add_argument("--out", type=Path, required=True)
        p.add_argument("--group", action="append", required=True)
        a = p.parse_args()
        semua(a.skrip, a.out, a.group)
