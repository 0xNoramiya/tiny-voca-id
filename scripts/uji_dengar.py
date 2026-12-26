#!/usr/bin/env python3
"""Blind listening test for native speakers: a static page, and the sums afterwards.

    python scripts/uji_dengar.py buat --hasil eval --keluar web/dist/dengar --kunci kunci.json --formulir https://docs.google.com/forms/d/e/.../formResponse --isian entry.123
    python scripts/uji_dengar.py hitung --kunci kunci.json jawaban.csv

`buat` takes the held-out sentences of every voice in each system (teacher, model, baseline), gives all clips the same loudness and
a random name, and writes the page. The key that says which clip came from which system stays with you. The page sends one line of text
to a Google Form with a single text question. The line holds the scores and, if the listener chooses to fill it in, their region.
`hitung` reads any text that holds such lines, like the form's CSV export, and prints the median and the mean with a 95% bootstrap
interval over listeners. A line that was sent twice counts once.
"""
import argparse
import json
import random
import re
import statistics
from pathlib import Path

SISTEM = ("teacher", "model", "baseline")
AWALAN = "TVID1"


def buat(a):
    import numpy as np
    import soundfile as sf
    acak = random.Random(a.benih)
    (a.keluar / "klip").mkdir(parents=True, exist_ok=True)
    kunci, paket = {}, []
    for soal in sorted((a.hasil / "sets").glob("*.jsonl")):
        suara = soal.stem
        baris = [json.loads(x) for x in soal.read_text(encoding="utf-8").splitlines()]
        sistem = [s for s in SISTEM if (a.hasil / suara / s).exists()]
        baris = acak.sample([b for b in baris if 5 <= len(b["text"].split()) <= 18], a.kalimat * len(sistem))
        for i, b in enumerate(baris):           # every sentence in every system; a listener hears a sentence once per voice
            isi = {}
            for s in sistem:
                folder = a.hasil / suara / s
                y, laju = sf.read((folder if s == "teacher" else folder / "wav") / f"{b['id']}.wav", dtype="float32")
                y = y * (10 ** (-23 / 20) / max(float(np.sqrt(np.mean(y ** 2))), 1e-6))
                y = y / max(1.0, float(np.abs(y).max()) / 0.97)
                nama = f"{acak.randrange(16 ** 8):08x}"
                sf.write(a.keluar / "klip" / f"{nama}.wav", y, laju, subtype="PCM_16")
                kunci[nama] = {"suara": suara, "sistem": s, "id": b["id"], "teks": b["text"]}
                isi[s] = nama
            paket.append({"grup": i % len(sistem), "klip": [isi[s] for s in sistem], "teks": b["text"]})
    a.kunci.parent.mkdir(parents=True, exist_ok=True)
    a.kunci.write_text(json.dumps(kunci, ensure_ascii=False, indent=1), encoding="utf-8")
    halaman = Path(__file__).resolve().parents[1] / "web" / "dengar.html"
    (a.keluar / "index.html").write_text(halaman.read_text(encoding="utf-8").replace("__PAKET__", json.dumps(paket, ensure_ascii=False))
                                         .replace("__FORMULIR__", json.dumps({"alamat": a.formulir, "isian": a.isian})), encoding="utf-8")
    print(f"{len(kunci)} klip, {len(paket)} kalimat, tiap pendengar menilai {len(paket)} klip. Kunci: {a.kunci}")


def baca(teks, kunci):
    """[(clip, score, misread)] of every listener whose line is in the text."""
    orang = {}
    for nilai in re.findall(rf"{AWALAN};[^;\s]*;([0-9a-f:x,]+)", teks):
        orang[nilai] = [(k, int(n), bool(x)) for k, n, x in re.findall(r"([0-9a-f]{8}):([1-5])(x?)", nilai) if k in kunci]
    return [o for o in orang.values() if o]


def hitung(a):
    kunci = json.loads(a.kunci.read_text(encoding="utf-8"))
    orang = baca("\n".join(Path(x).read_text(encoding="utf-8") for x in a.berkas), kunci)
    acak = random.Random(1)
    print(f"{len(orang)} pendengar\n\n| sistem | suara | nilai | median | rata-rata (95%) | dilaporkan salah baca |\n|---|---|---|---|---|---|")
    for sistem in dict.fromkeys(k["sistem"] for k in kunci.values()):
        for suara in [None, *sorted({k["suara"] for k in kunci.values()})]:
            milik = [[(n, x) for k, n, x in o if kunci[k]["sistem"] == sistem and suara in (None, kunci[k]["suara"])] for o in orang]
            milik = [m for m in milik if m]
            semua = [n for m in milik for n, _ in m]
            if not semua:
                continue
            ulang = sorted(statistics.fmean(n for m in acak.choices(milik, k=len(milik)) for n, _ in m) for _ in range(2000))
            salah = sum(x for m in milik for _, x in m)
            print(f"| {sistem} | {suara or 'semua'} | {len(semua)} | {statistics.median(semua):g} | {statistics.fmean(semua):.2f} "
                  f"({ulang[50]:.2f} sampai {ulang[1949]:.2f}) | {salah} |")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="aksi", required=True)
    b = s.add_parser("buat")
    b.add_argument("--hasil", type=Path, required=True)
    b.add_argument("--keluar", type=Path, required=True)
    b.add_argument("--kunci", type=Path, required=True)
    b.add_argument("--formulir", required=True, help="address that receives the answers, ending in /formResponse")
    b.add_argument("--isian", required=True, help="name of the form's text question, such as entry.123")
    b.add_argument("--kalimat", type=int, default=2, help="clips per listener, for each voice and system")
    b.add_argument("--benih", type=int, default=20261225)
    h = s.add_parser("hitung")
    h.add_argument("--kunci", type=Path, required=True)
    h.add_argument("berkas", nargs="+")
    a = p.parse_args()
    (buat if a.aksi == "buat" else hitung)(a)


if __name__ == "__main__":
    main()
