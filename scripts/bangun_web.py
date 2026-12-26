#!/usr/bin/env python3
"""Build the browser demo into web/dist: plain files for any static host.

    python scripts/bangun_web.py --model folder        (folder with model.json and one of the names in MODEL)
    python -m http.server -d web/dist

The page loads nothing from other sites. The ONNX runtime and the typeface come from npm at the versions below, checked by
their sha512, and are served from the same folder as the page.
"""
import argparse
import base64
import gzip
import hashlib
import io
import json
import shutil
import tarfile
import urllib.request
from pathlib import Path

AKAR = Path(__file__).resolve().parents[1]
WEB, DIST, SIMPAN = AKAR / "web", AKAR / "web" / "dist", AKAR / "state" / "npm"
MODEL = ("model-q4.onnx", "model-fp16.onnx", "model.onnx")       # the first one found is used
PAKET = {
    "onnxruntime-web/-/onnxruntime-web-1.31.1.tgz": (
        "5GeH+bWQ+HxM10z7erGlsWqryrwMbSvm/1tkIsKTT48g0fI19VXVVC435t4t7VsPdSQeS7NmuZPXrQ73k82URw==",
        {"dist/ort.wasm.min.mjs": "ort/ort.wasm.min.mjs", "dist/ort-wasm-simd-threaded.mjs": "ort/ort-wasm-simd-threaded.mjs",
         "dist/ort-wasm-simd-threaded.wasm": "ort/ort-wasm-simd-threaded.wasm"}),
    "@fontsource-variable/plus-jakarta-sans/-/plus-jakarta-sans-5.3.1.tgz": (
        "gAU0yNCltN+rvUKNdc5KkVfI8fli4yNd9LFvxQd+EQ7qArbV9CmcfrrDQMZvKYQat6XDqpQSOVZr0OKOJopqEg==",
        {"files/plus-jakarta-sans-latin-wght-normal.woff2": "plus-jakarta-sans.woff2", "LICENSE": "plus-jakarta-sans.LICENSE"}),
}


def ambil(nama, sidik):
    path = SIMPAN / nama.split("/")[-1]
    if not path.exists():
        SIMPAN.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(f"https://registry.npmjs.org/{nama}", timeout=300) as r:
            path.write_bytes(r.read())
    isi = path.read_bytes()
    if base64.b64encode(hashlib.sha512(isi).digest()).decode() != sidik:
        path.unlink()
        raise SystemExit(f"{nama}: sha512 tidak cocok")
    return isi


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--model", type=Path, required=True)
    a = p.parse_args()
    if DIST.exists():
        shutil.rmtree(DIST)
    (DIST / "ort").mkdir(parents=True)
    for nama in ("index.html", "gaya.css", "app.mjs"):
        shutil.copyfile(WEB / nama, DIST / nama)
    shutil.copyfile(WEB / "onnxruntime.LICENSE", DIST / "ort" / "LICENSE")
    (DIST / "depan" / "dist").mkdir(parents=True)
    shutil.copytree(AKAR / "frontend" / "js", DIST / "depan" / "js", ignore=shutil.ignore_patterns("paritas.mjs"))
    shutil.copyfile(AKAR / "frontend" / "dist" / "data.mjs", DIST / "depan" / "dist" / "data.mjs")
    for nama, (sidik, berkas) in PAKET.items():
        with tarfile.open(fileobj=io.BytesIO(ambil(nama, sidik))) as t:
            for asal, tujuan in berkas.items():
                (DIST / tujuan).write_bytes(t.extractfile(f"package/{asal}").read())
    model = next(a.model / n for n in MODEL if (a.model / n).exists())
    shutil.copyfile(model, DIST / model.name)
    mesin = DIST / "ort" / "ort-wasm-simd-threaded.wasm"
    mesin.with_suffix(".wasm.gz").write_bytes(gzip.compress(mesin.read_bytes(), 9, mtime=0))      # not every host compresses it
    mesin.unlink()
    besar = {n: (DIST / n).read_bytes() for n in (model.name, "ort/ort-wasm-simd-threaded.wasm.gz")}
    simpanan = "besar-" + hashlib.sha256(b"".join(hashlib.sha256(x).digest() for x in besar.values())).hexdigest()[:12]
    isi_besar = json.dumps({"simpanan": simpanan, "berkas": {n: len(x) for n, x in besar.items()}})
    pekerja = (WEB / "pekerja.mjs").read_text(encoding="utf-8").replace("__BESAR__", isi_besar)
    (DIST / "pekerja.mjs").write_text(pekerja, encoding="utf-8")
    info = json.loads((a.model / "model.json").read_text(encoding="utf-8"))
    info = {k: info[k] for k in ("sample_rate", "hop", "voices", "symbols")} | {"unduhan": round(sum(map(len, besar.values())) / 1e6)}
    (DIST / "model.json").write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
    semua = sorted(x for x in DIST.rglob("*") if x.is_file())
    versi = hashlib.sha256(b"".join(hashlib.sha256(x.read_bytes()).digest() for x in semua)).hexdigest()[:12]
    ringan = ["./"] + [str(x.relative_to(DIST)) for x in semua if x.stat().st_size < 1e6 and "LICENSE" not in x.name]
    sw = (WEB / "sw.js").read_text(encoding="utf-8").replace("__VERSI__", versi).replace("__BERKAS__", json.dumps(ringan))
    (DIST / "sw.js").write_text(sw, encoding="utf-8")
    print(f"web/dist versi {versi}, {len(semua) + 1} berkas, model dan mesin {info['unduhan']} MB")


if __name__ == "__main__":
    main()
