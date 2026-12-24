#!/usr/bin/env python3
"""Compile lexicon/*.tsv and frontend/data/aturan.json into one data file, and check every line on the way.

    python scripts/bangun.py            write the files below
    python scripts/bangun.py --periksa  only check that they are up to date

``data.json`` belongs to the Python package and ``data.mjs`` to the browser. ``frontend_id.py`` is the single file the recipe loads (``frontend.module``). The recipe identifies a front end by the
sha256 of that one file, so the lexicon must be inside it: a lexicon edit then changes the hash, as it should.
"""
import argparse
import collections
import json
import re
import sys
from pathlib import Path

AKAR = Path(__file__).resolve().parents[1]
LEKSIKON, DIST, PY = AKAR / "lexicon", AKAR / "frontend" / "dist", AKAR / "frontend" / "python" / "tiny_voca_id"
sys.path.insert(0, str(PY))
from ucap import konteks_e  # noqa: E402

BACAAN = re.compile(r"[a-dfi-zghéêK.' ]+")


def baris(nama, kolom):
    for no, isi in enumerate((LEKSIKON / nama).read_text(encoding="utf-8").splitlines(), 1):
        if not isi.strip() or isi.startswith("#"):
            continue
        sel = isi.split("\t")
        if len(sel) < kolom[0] or len(sel) > kolom[1] or any(x != x.strip() for x in sel):
            raise SystemExit(f"lexicon/{nama}:{no}: harus {kolom[0]} kolom dipisah TAB, tanpa spasi di ujung: {isi!r}")
        yield no, sel


SALAH = []


def periksa_baca(nama, no, kata, baca):
    if not baca or not BACAAN.fullmatch(baca):
        SALAH.append(f"lexicon/{nama}:{no}: cara baca {baca!r} untuk {kata!r} memuat huruf yang tidak dikenal. "
                         "Setiap e harus ditulis é (enak) atau ê (besar).")


def latih_tebakan(leksikon, minimal=4):
    """Learn from the lexicon how an unlisted word reads its e. Returns contexts, the most reliable first, each followed by its vowel.

    Contexts seen fewer than `minimal` times, and those that never decide an e of the lexicon, are left out. The general ones stay.
    """
    contoh = [(kata, polos) for kata, baca in sorted(leksikon.items()) if "e" in kata
              for polos in [re.sub("[.']", "", baca).replace("K", "k")] if re.sub("[éê]", "e", polos) == kata]
    hitung = collections.defaultdict(collections.Counter)

    def tiap_e(kata, polos):
        for i in range(len(kata) - 1, -1, -1):
            if kata[i] == "e":
                yield konteks_e(kata[:i + 1] + polos[i + 1:], i), polos[i]

    for kata, polos in contoh:
        for konteks, vokal in tiap_e(kata, polos):
            for k in konteks:
                hitung[k][vokal] += 1
    urut = []
    for k, n in hitung.items():
        banyak, vokal = max((n[v], v) for v in n)
        if n.total() >= minimal or k[0] in "hj":
            urut.append((-(banyak + 0.5) / (n.total() + 1), -n.total(), k, vokal))
    nomor = {k: i for i, (_, _, k, _) in enumerate(sorted(urut))}
    pakai = {min((k for k in konteks if k in nomor), key=nomor.get) for kata, polos in contoh for konteks, _ in tiap_e(kata, polos)}
    return [k + v for _, _, k, v in sorted(urut) if k in pakai or k[0] in "hj"]


def susun():
    aturan = json.loads((AKAR / "frontend" / "data" / "aturan.json").read_text(encoding="utf-8"))
    leksikon, asal = {}, {}
    for nama in ("kata.tsv", "serapan.tsv", "nama.tsv"):
        for no, (kata, baca) in baris(nama, (2, 2)):
            periksa_baca(nama, no, kata, baca)
            for kunci in {kata.lower(), re.sub("[^a-z]", "", kata.lower())}:
                if " " in kata:
                    continue
                if kunci in leksikon and leksikon[kunci] != baca:
                    raise SystemExit(f"lexicon/{nama}:{no}: {kata!r} sudah ada di {asal[kunci]} dengan bacaan {leksikon[kunci]!r}. "
                                     "Kalau keduanya benar, pindahkan ke homograf.tsv.")
                leksikon[kunci], asal[kunci] = baca, f"{nama}:{no}"
    homograf = {}
    for no, sel in baris("homograf.tsv", (5, 5)):
        kata, baca, kiri, kanan, _ = sel
        periksa_baca("homograf.tsv", no, kata, baca)
        if kata in leksikon:
            raise SystemExit(f"lexicon/homograf.tsv:{no}: {kata!r} juga ada di {asal[kata]}; hapus salah satu")
        homograf.setdefault(kata, []).append([baca, kiri.split(), kanan.split()])
    for kata, isi in homograf.items():
        if isi[-1][1] or isi[-1][2] or any(not a and not b for _, a, b in isi[:-1]):
            raise SystemExit(f"lexicon/homograf.tsv: {kata!r} perlu tepat satu baris bawaan, di urutan terakhir")
    akronim = {}
    for no, (kata, cara) in baris("akronim.tsv", (2, 2)):
        if cara not in ("eja", "kata"):
            periksa_baca("akronim.tsv", no, kata, cara)
        akronim[kata] = cara
    if SALAH:
        raise SystemExit("\n".join(SALAH))
    akar = sorted({x.strip() for x in (LEKSIKON / "akar.txt").read_text(encoding="utf-8").splitlines() if x.strip() and x[0] != "#"})
    huruf_baca = {k: v.replace("e", "é") for k, v in aturan["huruf"].items()}
    huruf_baca = {**{v: huruf_baca[k] for k, v in aturan["huruf"].items()}}
    return {"aturan": aturan, "leksikon": dict(sorted(leksikon.items())), "homograf": homograf, "akronim": akronim, "akar": akar,
            "huruf_baca": huruf_baca, "tebakan": latih_tebakan(leksikon),
            "satuan": {k: v for _, (k, v) in baris("satuan.tsv", (2, 2))}, "gaul": {k: v for _, (k, v) in baris("gaul.tsv", (2, 2))},
            "singkatan": [sel for _, sel in baris("singkatan.tsv", (3, 3))],
            "dikenal": sorted({*leksikon, *homograf, *akar})}


def modul_tunggal(data):
    """One self-contained Python file: normal.py + ucap.py + data + the hooks the recipe calls."""
    normal = (PY / "normal.py").read_text(encoding="utf-8")
    ucap = (PY / "ucap.py").read_text(encoding="utf-8")
    kait = (AKAR / "frontend" / "python" / "kait_resep.py").read_text(encoding="utf-8")
    ucap = re.sub(r'^""".*?"""\n', "", ucap, count=1, flags=re.S)
    return (normal + "\n\n# --- ucap.py " + "-" * 100 + "\n" + ucap + "\n\n# --- data " + "-" * 103 + "\nimport json\nDATA = json.loads("
            + repr(json.dumps(data, ensure_ascii=False, sort_keys=True)) + ")\n\n" + kait)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--periksa", action="store_true")
    a = p.parse_args()
    data = susun()
    teks = json.dumps(data, ensure_ascii=False, sort_keys=True, indent=0) + "\n"
    keluaran = {PY / "data.json": teks, DIST / "data.mjs": "export default " + teks.rstrip() + ";\n", DIST / "frontend_id.py": modul_tunggal(data)}
    DIST.mkdir(parents=True, exist_ok=True)
    for jalur, isi in keluaran.items():
        if a.periksa:
            if not jalur.exists() or jalur.read_text(encoding="utf-8") != isi:
                sys.exit(f"{jalur.relative_to(AKAR)} belum diperbarui: jalankan python scripts/bangun.py")
        else:
            jalur.write_text(isi, encoding="utf-8")
    print(f"{len(data['leksikon'])} bacaan, {len(data['homograf'])} homograf, {len(data['akar'])} akar, {len(data['akronim'])} akronim")


if __name__ == "__main__":
    main()
