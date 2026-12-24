#!/usr/bin/env python3
"""What the Pod is doing: finished stages, clips and steps per hour, disk use. Reads files only, never touches a run.

    python3 runpod/laporan.py [--json]
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

VOLUME = Path(os.environ.get("VOLUME_DIR", "/workspace"))


def jsonl(path):
    keluar = []
    for baris in path.read_text(encoding="utf-8").splitlines() if path.exists() else []:
        try:
            keluar.append(json.loads(baris))
        except ValueError:
            pass             # a line that is being written right now
    return keluar


def klip_per_jam(folder, terakhir=200):
    """Clips per hour of one voice, from the times its latest clips were really finished: streams start one after another,
    so adding up each stream's own speed would count streams that never ran side by side."""
    total = audio = 0
    waktu = []
    for path in folder.glob("shard-[0-9]*/clips.jsonl"):
        baris = jsonl(path)
        total += len(baris)
        audio += sum(b["audio_seconds"] for b in baris)
        for b in baris[-terakhir:]:
            wav = path.parent / "wav" / f"{b['id']}.wav"
            if wav.exists():
                waktu.append(wav.stat().st_mtime)
    waktu = sorted(waktu)[-terakhir:]
    rentang = waktu[-1] - waktu[0] if len(waktu) > 1 else 0
    return {"klip": total, "audio_menit": round(audio / 60, 1), "klip_per_jam": round(3600 * (len(waktu) - 1) / rentang) if rentang else 0}


def langkah_per_jam(path):
    baris = [b for b in jsonl(path) if "steps_per_second" in b]
    if not baris:
        return None
    akhir = baris[-min(10, len(baris)):]
    return {"langkah": baris[-1]["step"], "langkah_per_jam": round(3600 * sum(b["steps_per_second"] for b in akhir) / len(akhir))}


def main():
    lap = {"proyek": {}}
    for rumah in sorted((VOLUME / "state").glob("*/id")):
        p = lap["proyek"][rumah.parent.name] = {
            "selesai": [m.name for m in sorted((rumah / ".done").glob("*"), key=lambda m: m.stat().st_mtime)],
            "waktu_menit": [[w["tahap"], round(w["detik"] / 60, 1), w["hasil"]] for w in jsonl(rumah / "waktu.jsonl")]}
        p["suara"] = {s.name: klip_per_jam(s) for s in sorted((rumah / "corpus").glob("*")) if s.is_dir()}
        p["latihan"] = {str(m.relative_to(rumah / "runs").parent): x for m in sorted((rumah / "runs").glob("*/*/metrics.jsonl")) if (x := langkah_per_jam(m))}
    lap["isi_volume_gb"] = {d.name: round(sum(f.stat().st_size for f in d.rglob("*") if f.is_file() and not f.is_symlink()) / 1e9, 1)
                            for d in sorted(VOLUME.iterdir()) if d.is_dir() and d.name in ("env", "model", "shared", "state")}
    lap["disk_pod_bebas_gb"] = round(shutil.disk_usage("/").free / 1e9, 1)
    try:
        lap["gpu"] = subprocess.run(["nvidia-smi", "--query-gpu=name,utilization.gpu,memory.used,memory.total", "--format=csv,noheader"],
                                    capture_output=True, text=True, check=True).stdout.strip()
        lap["berjalan"] = subprocess.run(["pgrep", "-af", "penjalan.py"], capture_output=True, text=True).stdout.strip().splitlines()
    except (OSError, subprocess.CalledProcessError):
        lap["gpu"] = "tidak ada"
    if "--json" in sys.argv:
        return print(json.dumps(lap, ensure_ascii=False))
    for nama, p in lap["proyek"].items():
        print(f"== {nama}\nselesai : {' '.join(p['selesai']) or '-'}")
        for tahap, menit, hasil in p["waktu_menit"]:
            print(f"  {tahap:8s} {menit:7.1f} menit  {hasil}")
        for nama_suara, s in p["suara"].items():
            print(f"suara {nama_suara}: {s['klip']} klip, {s['audio_menit']} menit audio, {s['klip_per_jam']} klip per jam")
        for nama_run, r in p["latihan"].items():
            print(f"latihan {nama_run}: langkah {r['langkah']}, {r['langkah_per_jam']} langkah per jam")
    for k in ("berjalan", "gpu", "isi_volume_gb", "disk_pod_bebas_gb"):
        print(f"{k}: {lap.get(k)}")


if __name__ == "__main__":
    main()
