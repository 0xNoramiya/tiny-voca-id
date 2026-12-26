#!/usr/bin/env python3
"""Which words of a sentence file are missing from the lexicon, so that their e is a guess.

    python scripts/periksa_korpus.py kalimat.txt
"""
import argparse
import collections
import sys
from pathlib import Path

AKAR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AKAR / "frontend" / "python"))
from tiny_voca_id import Frontend  # noqa: E402


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("berkas", type=Path)
    a = p.parse_args()
    depan, tebakan, tanpa_bunyi = Frontend(), collections.Counter(), []
    kalimat = [x for x in a.berkas.read_text(encoding="utf-8").splitlines() if x.strip()]
    for teks in kalimat:
        kata = depan.ucap.jelaskan(depan.normalkan(teks))
        if not kata:
            tanpa_bunyi.append(teks)
        tebakan.update((k.lower(), baca) for k, baca, sumber, _ in kata if sumber == "tebakan")
    print(f"{len(kalimat)} kalimat, {len(tebakan)} kata ditebak, {len(tanpa_bunyi)} kalimat tanpa kata yang bisa dibaca")
    for (kata, baca), jumlah in tebakan.most_common():
        print(f"{jumlah}\t{kata}\t{baca}")
    for teks in tanpa_bunyi:
        print(f"tidak bisa dibaca: {teks}", file=sys.stderr)


if __name__ == "__main__":
    main()
