"""Quality scoring side by side: same file as one after the other, thread limit set, a failed group is an error."""
import json
import os
import subprocess
import sys
from pathlib import Path

BUNGKUS = Path(__file__).resolve().parents[1] / "runpod/bungkus_mutu.py"
SKRIP = """import argparse, json, pathlib, sys
from torchmetrics.functional.audio.dnsmos import deep_noise_suppression_mean_opinion_score as nilai
p = argparse.ArgumentParser(); p.add_argument('--group', action='append'); p.add_argument('--out', type=pathlib.Path); a = p.parse_args()
hasil = {}
for g in a.group:
    nama, pola = g.split('=', 1)
    if pola == 'rusak': raise SystemExit('no files')
    hasil[nama] = {'files': len(pola), 'utas': nilai(None, 16000)}
a.out.write_text(json.dumps({'metrics': {'dnsmos': 'x'}, 'groups': hasil}))
"""


def siapkan(tmp_path):
    (tmp_path / "torch.py").write_text("def set_num_threads(n): pass\n")
    paket = tmp_path / "torchmetrics/functional/audio"
    paket.mkdir(parents=True)
    for p in (paket, paket.parent, paket.parent.parent):
        (p / "__init__.py").write_text("")
    (paket / "dnsmos.py").write_text("def deep_noise_suppression_mean_opinion_score(x, sr, num_threads=None): return num_threads\n")
    (tmp_path / "quality.py").write_text(SKRIP)
    return lambda *k: subprocess.run([sys.executable, BUNGKUS, tmp_path / "quality.py", "--out", tmp_path / "keluar/quality.json",
                                      *(x for g in k for x in ("--group", g))], env={**os.environ, "PYTHONPATH": str(tmp_path)}, capture_output=True, text=True)


def test_sama_dan_berurutan(tmp_path):
    nama = [f"PR{i} model" for i in range(9)]
    h = siapkan(tmp_path)(*(f"{n}={'x' * i}" for i, n in enumerate(nama)))
    assert h.returncode == 0, h.stderr
    isi = json.loads((tmp_path / "keluar/quality.json").read_text())
    assert isi["metrics"] == {"dnsmos": "x"} and list(isi["groups"]) == nama
    assert [g["files"] for g in isi["groups"].values()] == list(range(9)) and all(g["utas"] == 2 for g in isi["groups"].values())


def test_kelompok_gagal(tmp_path):
    assert siapkan(tmp_path)("A=x", "B=rusak").returncode != 0
    assert not (tmp_path / "keluar/quality.json").exists()
