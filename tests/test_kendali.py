"""`runpod/up` and `runpod/down` against a stand-in RunPod API: nothing is created without a yes, and nothing is forgotten."""
import json
import os
import stat
import subprocess
import sys
import threading
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from shutil import copytree, ignore_patterns

import pytest

AKAR = Path(__file__).resolve().parents[1]
KUNCI = "kunci-rahasia-uji"


@pytest.fixture
def dunia(tmp_path):
    repo = tmp_path / "repo"
    copytree(AKAR / "runpod", repo / "runpod", ignore=ignore_patterns("__pycache__"))
    minta = []
    stok = {"nilai": "LOW", "tolak": 0, "alasan": "There are no longer any instances available with the requested specifications."}

    class Api(BaseHTTPRequestHandler):
        def jawab(self, metode):
            isi = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            minta.append((metode, self.path.split("?")[0], json.loads(isi) if isi else None, self.headers["Authorization"]))
            jalur = minta[-1][1]
            pod = {"id": "pod1", "name": "tiny-voca-id", "status": "RUNNING", "cost": 0.72, "stopAt": "2030-01-01T00:00:00Z",
                   "ssh": {"direct": {"host": "127.0.0.1", "port": 2222}, "proxy": {"host": "ssh.example", "port": 22}}}
            data = {("GET", "/catalog/gpus"): {"gpus": [{"id": "NVIDIA RTX PRO 4500 Blackwell", "name": "RTX PRO 4500", "memory": 32,
                                                         "price": {"secure": 0.72}, "dataCenters": [{"id": "EU-RO-1", "availability": stok["nilai"]}]}]},
                    ("POST", "/network-volumes"): {"id": "vol1", "size": 100}, ("POST", "/pods"): pod, ("GET", "/pods/pod1"): pod,
                    ("GET", "/pods"): {"pods": [pod]}, ("GET", "/network-volumes"): {"networkVolumes": [{"id": "vol1", "name": "tiny-voca-id", "size": 100}]}}
            if (metode, jalur) == ("POST", "/pods") and stok["tolak"]:
                stok["tolak"] -= 1
                badan = json.dumps({"detail": stok["alasan"], "status": 400}).encode()
                self.send_response(400)
                self.send_header("Content-Length", str(len(badan)))
                self.end_headers()
                return self.wfile.write(badan)
            badan = b"" if metode == "DELETE" else json.dumps(data[(metode, jalur)]).encode()
            self.send_response(204 if metode == "DELETE" else 200)
            self.send_header("Content-Length", str(len(badan)))
            self.end_headers()
            self.wfile.write(badan)
        do_GET = lambda self: self.jawab("GET")
        do_POST = lambda self: self.jawab("POST")
        do_DELETE = lambda self: self.jawab("DELETE")
        log_message = lambda *a: None

    server = HTTPServer(("127.0.0.1", 0), Api)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    for nama in ("ssh", "rsync"):
        (bin_ / nama).write_text(f"#!/bin/sh\necho {nama} \"$@\" >> {tmp_path}/perintah.log\n[ ! -e {tmp_path}/gagal-{nama} ]\n")
        (bin_ / nama).chmod(0o755 | stat.S_IXUSR)

    class Dunia:
        akar, minta_, stok_ = tmp_path, minta, stok
        catatan = repo / "state" / "runpod"

        def jalan(self, *argumen, jawab=""):
            return subprocess.run([sys.executable, str(repo / "runpod/kendali.py"), *argumen], input=jawab, capture_output=True, text=True, timeout=30,
                                  env={**os.environ, "RUNPOD_API_KEY": KUNCI, "TVID_JEDA_STOK": "0.05", "RUNPOD_API_URL_V2": f"http://127.0.0.1:{server.server_port}",
                                       "PATH": f"{bin_}:{os.environ['PATH']}"})

        def dibuat(self):
            return [m[:2] for m in minta if m[0] != "GET"]
    yield Dunia()
    server.shutdown()


@pytest.mark.parametrize("jawab", ["", "tidak\n", "y\n", "\n"])
def test_tanpa_ya_tidak_ada_yang_dibuat(dunia, jawab):
    h = dunia.jalan("up", jawab=jawab)
    assert h.returncode != 0 and dunia.dibuat() == []
    assert "$0.72 per jam" in h.stdout and "$2.16" in h.stdout and "$9.00 per bulan" in h.stdout


def test_stok_habis_tidak_ada_yang_dibuat(dunia):
    dunia.stok_["nilai"] = "NONE"
    assert "stok habis" in dunia.jalan("up", jawab="ya\n").stderr and dunia.dibuat() == []


def test_stok_kosong_sebentar_dicoba_lagi(dunia):
    dunia.stok_["tolak"] = 2
    h = dunia.jalan("up", jawab="ya\n")
    assert h.returncode == 0 and h.stdout.count("stok sedang kosong") == 2, h.stderr
    assert dunia.dibuat() == [("POST", "/network-volumes")] + [("POST", "/pods")] * 3      # one volume, however many tries


def test_stok_tetap_kosong_berhenti_dan_mengaku(dunia):
    dunia.stok_["tolak"] = 10 ** 6
    h = dunia.jalan("up", "--tunggu", "0.005", jawab="ya\n")
    assert h.returncode != 0 and "Pod tidak dibuat. Volume tetap ada dan berbiaya" in h.stderr
    assert (dunia.catatan / "volume.json").exists() and not (dunia.catatan / "pod.json").exists()


def test_penolakan_lain_tidak_diulang(dunia):
    dunia.stok_.update(tolak=5, alasan="Insufficient balance")
    h = dunia.jalan("up", jawab="ya\n")
    assert h.returncode != 0 and "Insufficient balance" in h.stderr and dunia.dibuat().count(("POST", "/pods")) == 1


def test_up_lalu_down(dunia):
    h = dunia.jalan("up", "--hours", "2", jawab="ya\n")
    assert h.returncode == 0, h.stderr
    assert dunia.dibuat() == [("POST", "/network-volumes"), ("POST", "/pods")]
    isi = next(m[2] for m in dunia.minta_ if m[:2] == ("POST", "/pods"))
    selisih = datetime.fromisoformat(isi["stopAt"].replace("Z", "+00:00")) - datetime.now(timezone.utc)
    assert timedelta(hours=1, minutes=58) < selisih <= timedelta(hours=2)
    assert isi["mounts"]["network"] == [{"volumeId": "vol1", "path": "/workspace"}] and isi["env"]["PUBLIC_KEY"].startswith("ssh-ed25519 ")
    assert "sudah ada Pod" in dunia.jalan("up", jawab="ya\n").stderr
    assert "vol1" in dunia.jalan("status").stdout
    dunia.minta_.clear()
    h = dunia.jalan("down")
    assert dunia.dibuat() == [("DELETE", "/pods/pod1")] and "Volume vol1 tetap ada" in h.stdout      # the volume stays
    assert not (dunia.catatan / "pod.json").exists()
    dunia.minta_.clear()
    dunia.jalan("down", "--hapus-volume", jawab="tidak\n")
    assert dunia.dibuat() == []
    dunia.jalan("down", "--hapus-volume", jawab="ya\n")
    assert dunia.dibuat() == [("DELETE", "/network-volumes/vol1")]


def test_persiapan_gagal_pod_tetap_tercatat(dunia):
    (dunia.akar / "gagal-rsync").touch()
    assert dunia.jalan("up", jawab="ya\n").returncode != 0
    assert json.loads((dunia.catatan / "pod.json").read_text())["id"] == "pod1"
    dunia.minta_.clear()
    assert dunia.jalan("down", jawab="tidak\n").returncode != 0 and dunia.dibuat() == []      # copying back failed: asks first
    dunia.jalan("down", jawab="ya\n")
    assert dunia.dibuat() == [("DELETE", "/pods/pod1")]


def test_kunci_tidak_pernah_tercetak_atau_tersimpan(dunia):
    keluaran = "".join(h.stdout + h.stderr for h in (dunia.jalan("up", jawab="ya\n"), dunia.jalan("status"), dunia.jalan("down")))
    berkas = "".join(p.read_text(errors="replace") for p in dunia.akar.rglob("*") if p.is_file())
    assert all(m[3] == f"Bearer {KUNCI}" for m in dunia.minta_) and KUNCI not in keluaran + berkas
