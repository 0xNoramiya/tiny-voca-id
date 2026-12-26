#!/usr/bin/env python3
"""Creates, uses and removes the RunPod Pod from your own computer. Standard library, ssh and rsync only.

    runpod/up [--gpu NAME] [--hours 3] [--volume-gb 100] [--dc EU-RO-1] [--tunggu 15]   price first, then asks, then creates
    runpod/run <config> <stage> [...] [--matikan]                         starts stages on the Pod, detached
    runpod/status                                                         stages, speed, and everything that costs money
    runpod/down                                                           copies small results back, then deletes the Pod
    runpod/down --hapus-volume                                            also deletes the volume, after a second question

RUNPOD_API_KEY is read from the environment and never written or printed. The Pod is created with `stopAt`, so RunPod itself
stops it at the deadline even when this computer is off. The network volume keeps costing money until you delete it.
"""
import argparse
import json
import os
import shlex
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CATATAN = REPO / "state" / "runpod"          # ignored by git: ids, addresses and the SSH key of this Pod
API = os.environ.get("RUNPOD_API_URL_V2", "https://api.runpod.io/v2")
IMAGE = "runpod/pytorch:1.0.3-cu1281-torch280-ubuntu2404"
HARGA_VOLUME = 0.09                          # USD per GB and month, docs.runpod.io/pods/pricing, read 2026-12-24
DISK_GB = 60
JEDA_STOK = float(os.environ.get("TVID_JEDA_STOK", 20))      # seconds between two tries when the GPU is out of stock


class Ditolak(SystemExit):
    """RunPod answered with an error. Uncaught, it ends the program with the message."""


def api(metode, jalur, isi=None, kepala=None):
    kunci = os.environ.get("RUNPOD_API_KEY")
    if not kunci:
        raise SystemExit("RUNPOD_API_KEY belum ada di environment")
    permintaan = urllib.request.Request(API + jalur, method=metode, data=None if isi is None else json.dumps(isi).encode(),
                                        headers={"Authorization": f"Bearer {kunci}", "Content-Type": "application/json",
                                                 "User-Agent": "tiny-voca-id", **(kepala or {})})
    try:
        with urllib.request.urlopen(permintaan, timeout=60) as jawaban:
            data = jawaban.read()
    except urllib.error.HTTPError as galat:
        raise Ditolak(f"RunPod menolak {metode} {jalur}: {galat.code} {galat.read().decode(errors='replace')[:500]}")
    return json.loads(data) if data else None


def daftar(jalur, nama):
    data = api("GET", jalur)
    return data if isinstance(data, list) else data[nama]


def baca(nama):
    path = CATATAN / nama
    return json.loads(path.read_text()) if path.exists() else None


def tulis(nama, isi):
    CATATAN.mkdir(parents=True, exist_ok=True)
    (CATATAN / nama).write_text(json.dumps(isi, indent=1))


def tanya(teks):
    return input(teks + " [ketik ya] ").strip().lower() == "ya"


def kunci_ssh():
    path = CATATAN / "kunci"
    if not path.exists():
        CATATAN.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "tiny-voca-id", "-f", str(path)], check=True)
    return path


def ssh_dasar(pod):
    return ["ssh", "-i", str(kunci_ssh()), "-p", str(pod["ssh_port"]), "-o", "StrictHostKeyChecking=accept-new", "-o",
            f"UserKnownHostsFile={CATATAN / 'known_hosts'}", "-o", "ConnectTimeout=15", "-o", "ServerAliveInterval=15"]


def ssh(pod, perintah, **k):
    return subprocess.run([*ssh_dasar(pod), f"root@{pod['ssh_host']}", perintah], **k)


def kirim(pod):
    """This repository without anything local: no state, no git history, no secrets, no packed releases."""
    luar = ["*:Zone.Identifier", ".git", "state", "rilis", "web/dist", ".env*", "__pycache__", ".pytest_cache", ".venv"]
    perintah = ["rsync", "-a", "--no-owner", "--no-group", "--delete", *(f"--exclude={x}" for x in luar), "-e", shlex.join(ssh_dasar(pod)),
                f"{REPO}/", f"root@{pod['ssh_host']}:/workspace/tiny-voca-id/"]
    for sisa in (2, 1, 0):
        kode = subprocess.run(perintah).returncode
        if kode == 0:
            return
        if kode not in (10, 12, 30, 35, 255) or not sisa:      # anything but a dropped connection
            raise SystemExit(f"rsync gagal dengan kode {kode}")
        time.sleep(3)


def alamat_ssh(pod_id, batas=600):
    akhir = time.time() + batas
    while time.time() < akhir:
        p = api("GET", f"/pods/{pod_id}")
        langsung = (p.get("ssh") or {}).get("direct")
        if langsung:
            return langsung["host"], langsung["port"]
        time.sleep(5)
    raise SystemExit(f"SSH belum siap setelah {batas} detik. Pod {pod_id} masih berjalan dan berbiaya: runpod/down")


def buat_pod(isi, jam, tunggu):
    """The stock shown by the catalogue comes and goes: keep asking for the same GPU at the same price for `tunggu` minutes."""
    akhir = time.time() + tunggu * 60
    while True:
        batas = datetime.now(timezone.utc) + timedelta(hours=jam)
        try:
            return api("POST", "/pods", {**isi, "stopAt": batas.strftime("%Y-%m-%dT%H:%M:%SZ")}, {"Idempotency-Key": str(uuid.uuid4())}), batas
        except Ditolak as galat:
            if not any(x in str(galat) for x in ("no longer any instances", "not enough free GPUs")):
                raise
            if time.time() + JEDA_STOK > akhir:
                raise SystemExit(f"stok tetap kosong selama {tunggu:g} menit, Pod tidak dibuat. Volume tetap ada dan berbiaya. Ulangi runpod/up nanti")
        print(f"stok sedang kosong, dicoba lagi dalam {JEDA_STOK:g} detik")
        time.sleep(JEDA_STOK)


def up(a):
    if baca("pod.json"):
        raise SystemExit("sudah ada Pod tercatat. Lihat runpod/status, atau hapus dengan runpod/down")
    gpu = next((g for g in daftar("/catalog/gpus?include=AVAILABILITY&product=POD&cloud=SECURE", "gpus") if a.gpu in (g["id"], g["name"])), None)
    if gpu is None:
        raise SystemExit(f"GPU {a.gpu!r} tidak ada di katalog")
    stok = next((d["availability"] for d in gpu.get("dataCenters") or [] if d["id"] == a.dc), "NONE")
    harga, volume = gpu["price"]["secure"], baca("volume.json")
    print(f"GPU       : {gpu['name']} {gpu['memory']} GB di {a.dc}, stok {stok}")
    print(f"Harga     : ${harga:.2f} per jam (dibaca sekarang)")
    print(f"Batas     : {a.hours} jam, paling banyak ${harga * a.hours:.2f}, lalu dihentikan otomatis oleh RunPod")
    print(f"Disk Pod  : {DISK_GB} GB, sekitar ${DISK_GB * 0.10 / 730 * a.hours:.2f}")
    if volume:
        print(f"Volume    : {volume['id']} ({volume['size']} GB) sudah ada")
    else:
        print(f"Volume    : baru, {a.volume_gb} GB, ${a.volume_gb * HARGA_VOLUME:.2f} per bulan sampai dihapus")
    if stok == "NONE":
        raise SystemExit("stok habis, tidak ada yang dibuat")
    if not tanya("Buat sekarang?"):
        raise SystemExit("batal, tidak ada yang dibuat")
    if not volume:
        v = api("POST", "/network-volumes", {"name": "tiny-voca-id", "size": a.volume_gb, "dataCenter": a.dc})
        volume = {"id": v["id"], "size": v["size"], "dc": a.dc}
        tulis("volume.json", volume)
    publik = kunci_ssh().with_suffix(".pub").read_text().strip()
    p, batas = buat_pod({"name": "tiny-voca-id", "image": IMAGE, "cloud": "SECURE", "dataCenterIds": [volume["dc"]],
                         "gpu": {"id": gpu["id"], "count": 1, "minCudaVersion": "12.8"}, "disk": DISK_GB, "ports": ["22/tcp"],
                         "env": {"PUBLIC_KEY": publik}, "mounts": {"network": [{"volumeId": volume["id"], "path": "/workspace"}]}}, a.hours, a.tunggu)
    pod = {"id": p["id"], "gpu": gpu["name"], "harga": harga, "mulai": time.time(), "batas": batas.isoformat()}
    tulis("pod.json", pod)          # written before anything can fail, so `down` always knows the Pod
    print(f"Pod {p['id']} dibuat, menunggu SSH")
    pod["ssh_host"], pod["ssh_port"] = alamat_ssh(p["id"])
    tulis("pod.json", pod)
    for _ in range(30):
        if ssh(pod, "true", capture_output=True).returncode == 0:
            break
        time.sleep(5)
    ssh(pod, "command -v rsync >/dev/null || (apt-get update -qq && apt-get install -y -qq rsync >/dev/null)", check=True)
    kirim(pod)
    hasil = ssh(pod, "mkdir -p /workspace/catatan && bash /workspace/tiny-voca-id/runpod/siapkan.sh 2>&1 | tee -a /workspace/catatan/siapkan.log; exit ${PIPESTATUS[0]}")
    if hasil.returncode:
        raise SystemExit("persiapan gagal. Pod masih berbiaya: perbaiki lalu ulangi siapkan.sh, atau runpod/down")
    print("siap. Lanjut dengan: runpod/run config/uji.json all")


def wajib_pod():
    pod = baca("pod.json")
    if not pod or "ssh_host" not in pod:
        raise SystemExit("belum ada Pod. Mulai dengan runpod/up")
    return pod


def run(a):
    pod = wajib_pod()
    kirim(pod)
    perintah = shlex.join(["python3", "runpod/penjalan.py", a.config, *a.tahap, *(["--matikan"] if a.matikan else [])])
    # PID 1 has the Pod's own variables (its id and Pod-scoped key), an SSH session does not
    jalan = ("set -e; cd /workspace/tiny-voca-id; set -a; . <(tr '\\0' '\\n' < /proc/1/environ | grep -E '^RUNPOD_(POD_ID|API_KEY|CPU_COUNT)='); set +a\n"
             # on a line of its own: in `a && b &` the waiting shell would keep the SSH session open
             f"RUN={shlex.quote(a.run)} AUTO_PICK={int(a.auto_pick)} setsid nohup {perintah} >> /workspace/catatan/penjalan.log 2>&1 < /dev/null &\n"
             "sleep 2; tail -n 3 /workspace/catatan/penjalan.log")
    ssh(pod, "bash -c " + shlex.quote(jalan), check=True)
    print("berjalan di Pod, terminal boleh ditutup. Pantau dengan runpod/status")


def status(_):
    pod = baca("pod.json")
    if pod and "ssh_host" in pod:
        ssh(pod, "python3 /workspace/tiny-voca-id/runpod/laporan.py")
    print("\nYang sedang berbiaya di akun RunPod ini:")
    ada = False
    for p in daftar("/pods", "pods"):
        ada = True
        milik = " (Pod proyek ini)" if pod and p["id"] == pod["id"] else ""
        print(f"  Pod {p['id']} {p['name']}: {p['status']}, ${p.get('cost', '?')} per jam, berhenti otomatis {p.get('stopAt') or 'TIDAK DIATUR'}{milik}")
    for v in daftar("/network-volumes", "networkVolumes"):
        ada = True
        print(f"  Volume {v['id']} {v['name']}: {v['size']} GB, sekitar ${v['size'] * HARGA_VOLUME:.2f} per bulan")
    print("" if ada else "  tidak ada")


def down(a):
    pod, volume = baca("pod.json"), baca("volume.json")
    if pod:
        if "ssh_host" in pod:
            tujuan = REPO / "state" / "hasil"
            tujuan.mkdir(parents=True, exist_ok=True)
            salin = subprocess.run(["rsync", "-a", "--prune-empty-dirs", "--include=*/", "--include=*.json", "--include=*.jsonl", "--include=*.md",
                                    "--include=*.log", "--include=*.txt", "--include=inference.pt", "--include=vocoder.pt", "--include=*.onnx",
                                    "--include=/state/*/id/voices/*.wav", "--include=/state/*/id/runs/*/listen/*.wav", "--exclude=*",
                                    "-e", shlex.join(ssh_dasar(pod)), *(f"root@{pod['ssh_host']}:/workspace/{d}" for d in ("state", "catatan")), f"{tujuan}/"])
            if salin.returncode and not tanya("Penyalinan gagal. Data tetap ada di volume. Hapus Pod?"):
                raise SystemExit("Pod tidak dihapus dan masih berbiaya")
        api("DELETE", f"/pods/{pod['id']}")
        jam = (time.time() - pod["mulai"]) / 3600
        with (CATATAN / "biaya.jsonl").open("a") as f:
            f.write(json.dumps({**{k: pod[k] for k in ("id", "gpu", "harga")}, "jam": round(jam, 3), "biaya_perkiraan": round(jam * pod["harga"], 2)}) + "\n")
        (CATATAN / "pod.json").unlink()
        print(f"Pod {pod['id']} dihapus setelah {jam:.2f} jam, sekitar ${jam * pod['harga']:.2f}")
    if a.hapus_volume and volume:
        if tanya(f"Hapus volume {volume['id']} beserta SEMUA data, audio dan checkpoint di dalamnya? Tidak bisa dibatalkan."):
            api("DELETE", f"/network-volumes/{volume['id']}")
            (CATATAN / "volume.json").unlink()
            print("volume dihapus")
    elif volume:
        print(f"Volume {volume['id']} tetap ada, sekitar ${volume['size'] * HARGA_VOLUME:.2f} per bulan")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="aksi", required=True)
    u = s.add_parser("up")
    u.add_argument("--gpu", default="NVIDIA RTX PRO 4500 Blackwell")
    u.add_argument("--hours", type=float, default=3)
    u.add_argument("--volume-gb", type=int, default=100)
    u.add_argument("--dc", default="EU-RO-1")
    u.add_argument("--tunggu", type=float, default=15, help="minutes to keep trying when the GPU is out of stock")
    r = s.add_parser("run")
    r.add_argument("config")
    r.add_argument("tahap", nargs="+")
    r.add_argument("--matikan", action="store_true", help="stop the Pod when these stages end, also after a failure")
    r.add_argument("--run", default="main")
    r.add_argument("--auto-pick", action="store_true", help="smoke test only: take the top-ranked voice without listening")
    s.add_parser("status")
    d = s.add_parser("down")
    d.add_argument("--hapus-volume", action="store_true")
    a = p.parse_args()
    {"up": up, "run": run, "status": status, "down": down}[a.aksi](a)


if __name__ == "__main__":
    sys.exit(main())
