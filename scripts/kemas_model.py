#!/usr/bin/env python3
"""Gather the exported model into one folder for Hugging Face, with licence, card and checksums.

    python scripts/kemas_model.py --ekspor export --keluar rilis/model --dataset owner/name

The card is README.md with the metadata Hugging Face reads on top. Prints the lines that go into frontend/python/tiny_voca_id/suara.py,
so that the package accepts only these files.
"""
import argparse
import hashlib
import json
import re
import shutil
from pathlib import Path

AKAR = Path(__file__).resolve().parents[1]
REPO = "https://github.com/0xNoramiya/tiny-voca-id"
BERKAS = ("model.onnx", "model-q4.onnx", "model-fp16.onnx", "model-int8.onnx", "model.json", "voice.pt", "vocoder.pt", "profile.json",
          "bawaan/model.onnx", "bawaan/model-q4.onnx", "bawaan/model-fp16.onnx", "bawaan/model.json")
KEPALA = """---
language: [id]
license: apache-2.0
pipeline_tag: text-to-speech
tags: [tiny-voca, onnx, indonesian]
{dataset}---

"""


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--ekspor", type=Path, required=True)
    p.add_argument("--keluar", type=Path, required=True)
    p.add_argument("--dataset", help="the dataset's name on Hugging Face, owner/name")
    a = p.parse_args()
    kurang = [n for n in BERKAS if not (a.ekspor / n).exists()]
    if kurang:
        raise SystemExit(f"belum ada di {a.ekspor}: {', '.join(kurang)}")
    if a.keluar.exists():
        shutil.rmtree(a.keluar)
    for nama in BERKAS:
        (a.keluar / nama).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(a.ekspor / nama, a.keluar / nama)
    for nama in ("LICENSE", "NOTICE"):
        shutil.copyfile(AKAR / nama, a.keluar / nama)
    shutil.copyfile(AKAR / "frontend" / "dist" / "frontend_id.py", a.keluar / "frontend_id.py")
    kartu = re.sub(r"(!\[[^\]]*)?\]\((?!https?://|#)([^)]+)\)", lambda m: f"{m[1] or ''}]({REPO}/{'raw' if m[1] else 'blob'}/main/{m[2]})",
                   (AKAR / "README.md").read_text(encoding="utf-8"))
    (a.keluar / "README.md").write_text(KEPALA.format(dataset=f"datasets: [{a.dataset}]\n" if a.dataset else "") + kartu, encoding="utf-8")
    sidik = {str(x.relative_to(a.keluar)): hashlib.sha256(x.read_bytes()).hexdigest() for x in sorted(a.keluar.rglob("*")) if x.is_file()}
    (a.keluar / "SHA256SUMS").write_text("".join(f"{s}  {n}\n" for n, s in sidik.items()), encoding="utf-8")
    for nama in sidik:
        print(f"{(a.keluar / nama).stat().st_size / 1e6:8.1f} MB  {nama}")
    print("SIDIK = " + json.dumps({n: sidik[n] for n in ("model-q4.onnx", "model.json", "bawaan/model-q4.onnx", "bawaan/model.json")}))


if __name__ == "__main__":
    main()
