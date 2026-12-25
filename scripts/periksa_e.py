#!/usr/bin/env python3
"""Does the teacher say the e that the lexicon says? Indonesian writes two vowels as "e": e as in "enak", schwa as in "besar".
A model that is trained on audio with one and labels with the other learns to mumble both.

    TV_PROFILE=/state/id/profile.json python /opt/recipe/scripts/tv.py scripts/periksa_e.py ukur \\
        --klip /state/id/dataset/raw/train.jsonl --keluar /state/id/vokal/bukti.jsonl                  (engine environment, GPU)
    python scripts/periksa_e.py laporan /state/id/vokal/bukti.jsonl --keluar kata.tsv --buang klip.tsv

The stage `vokal` in runpod/penjalan.py does both. `--suara PR1` also reads the clips.jsonl of a voice that is still being rendered.

`ukur` aligns every clip twice per written e, once with each vowel, with the phone recogniser that also times the phones. The
difference of the two path scores is the evidence: the higher, the more the audio sounds like e.
The recogniser is not neutral. After s or c it hears nearly every schwa as e, and it leans to e for some voices. `laporan` therefore puts
the voices on one scale and compares a vowel only with vowels after the same sound: 1 is what the lexicon's vowel usually gets there, -1
what the other vowel usually gets. It then lists the words that are heard the other way again and again: fix the lexicon, or keep it if
the teacher is the one who is wrong. `--buang` lists the clips not to train on: those with a vowel at -1 or below, and for a word whose
median is -0.5 or below every clip that is heard the other way.
"""
import argparse
import collections
import json
import statistics
import sys
from pathlib import Path

E, SCHWA = ("e", "ɛ", "eː", "ɛː"), ("ə", "ɜ", "ɐ", "ʌ")      # the recogniser's labels for either vowel


def skor(log_probs, labels):
    """Log probability of the best CTC path through `labels`."""
    import torch
    from torchaudio.functional import forced_align
    _, nilai = forced_align(torch.from_numpy(log_probs)[None], torch.tensor([labels]), blank=0)
    return float(nilai.sum())


def ukur(a):
    import soundfile as sf
    from tiny_voca import languages
    from tiny_voca.align import PhoneRecognizer
    from tiny_voca.text import phonemize
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "frontend" / "python"))
    from tiny_voca_id import Frontend
    depan, profil = Frontend(), languages.PROFILES["id"]
    pengenal = PhoneRecognizer(device="cuda", profile=profil)
    assert pengenal.blank == 0
    calon = {"e": [pengenal.vocabulary[x] for x in E if x in pengenal.vocabulary], "ə": [pengenal.vocabulary[x] for x in SCHWA if x in pengenal.vocabulary]}
    a.keluar.parent.mkdir(parents=True, exist_ok=True)
    selesai = {json.loads(x)["klip"] for x in a.keluar.read_text().splitlines()} if a.keluar.exists() else set()
    hitung = collections.Counter()
    with a.keluar.open("a", encoding="utf-8") as f:
        for berkas, baris in ((p, json.loads(x)) for p in a.klip for x in p.read_text(encoding="utf-8").splitlines()):
            nama = f"{a.suara}-{baris['id']}" if a.suara else baris["id"]
            if nama in selesai:
                continue
            bunyi = [s for s in phonemize(baris["text"], profil).symbols if s in profil.phone_set]
            kata = depan.ucap.jelaskan(depan.normalkan(baris["text"]))
            letak = [(k, baca, sumber, ke, p) for k, baca, sumber, bagian in kata for ke, (p, _) in enumerate(x for potong in bagian for x in potong)]
            if [x[-1] for x in letak] != bunyi:
                hitung["beda dari mesin"] += 1
                continue
            suara, laju = sf.read(berkas.parent / (baris.get("audio") or f"wav/{baris['id']}.wav"), dtype="float32")
            lp = pengenal.log_probs(suara, laju)
            label = [pengenal.label(x) for x in bunyi]
            temuan = []
            try:
                for i, (k, baca, sumber, ke, p) in enumerate(letak):
                    if p in calon:
                        nilai = {v: max(skor(lp, label[:i] + [c] + label[i + 1:]) for c in calon[v]) for v in calon}
                        temuan.append({"kata": k.lower(), "baca": baca, "sumber": sumber, "ke": ke, "leksikon": p, "kiri": bunyi[i - 1] if i else "",
                                       "bukti": round(nilai["e"] - nilai["ə"], 2)})
            except (RuntimeError, ValueError):
                hitung["terlalu pendek"] += 1
                continue
            hitung["klip"] += 1
            f.write(json.dumps({"klip": nama, "suara": a.suara or baris["voice_id"], "e": temuan}, ensure_ascii=False) + "\n")
    print(dict(hitung))
    if hitung["beda dari mesin"] > 0.02 * hitung.total():
        raise SystemExit("banyak klip berbunyi lain di mesin latih: profile.json dibuat dengan leksikon yang berbeda, jalankan lagi tahap profile")


def setara(vokal, kunci, sedikit):
    """Rescales the values of every group so that 1 is the median of its e and -1 the median of its schwa. Where one of the two is rare it
    is put at the usual distance from the other. Leaves out the groups in which the two sound nearly the same to the recogniser."""
    grup = collections.defaultdict(lambda: {"e": [], "ə": []})
    for x in vokal:
        grup[x[kunci]][x["leksikon"]].append(x["nilai"])
    tengah = {}
    for nama, isi in grup.items():
        e, schwa = (statistics.median(isi[v]) if len(isi[v]) >= sedikit else None for v in ("e", "ə"))
        e, schwa = (1, -1) if e is None and schwa is None else (schwa + 2 if e is None else e, e - 2 if schwa is None else schwa)
        if e - schwa >= 0.5:
            tengah[nama] = (e + schwa, e - schwa)
    return [{**x, "nilai": (2 * x["nilai"] - tengah[x[kunci]][0]) / tengah[x[kunci]][1]} for x in vokal if x[kunci] in tengah]


def nilai_vokal(klip):
    """Every vowel with `nilai`: 1 sounds like e, -1 like schwa, first on the scale of its voice, then on that of the sound before it."""
    return setara(setara([{**x, "klip": k["klip"], "suara": k["suara"], "nilai": x["bukti"]} for k in klip for x in k["e"]], "suara", 1), "kiri", 20)


def laporan(a):
    klip = [json.loads(b) for path in a.berkas for b in Path(path).read_text(encoding="utf-8").splitlines()]
    kumpul, buang = collections.defaultdict(list), collections.defaultdict(set)
    for x in nilai_vokal(klip):
        nilai = x["nilai"] if x["leksikon"] == "e" else -x["nilai"]
        kumpul[x["kata"], x["baca"], x["ke"], x["leksikon"], x["sumber"]].append((nilai, x["suara"], x["klip"]))
        if nilai <= a.batas:
            buang[x["klip"]].add(x["kata"])
    for v in ("e", "ə"):
        nilai = [n for k, isi in kumpul.items() if k[3] == v for n, *_ in isi]
        print(f"{v}: {len(nilai)} kali, lebih mirip bacaan leksikon {sum(n > 0 for n in nilai) / max(1, len(nilai)):.1%}")
    keluar = [(statistics.median(n for n, *_ in isi), k, isi) for k, isi in kumpul.items() if len(isi) >= a.minimal]
    keluar = sorted((x for x in keluar if x[0] < 0), key=lambda x: (x[0] * len(x[2]), x[1]))
    a.keluar.write_text("kata\tbaca\tbunyi ke\tleksikon\tsumber\tklip\tnilai tengah\tsuara\n" + "".join(
        f"{k[0]}\t{k[1]}\t{k[2]}\t{k[3]}\t{k[4]}\t{len(isi)}\t{m:.2f}\t{' '.join(sorted({s for _, s, _ in isi}))}\n" for m, k, isi in keluar), encoding="utf-8")
    print(f"{len(keluar)} kata lebih sering terdengar lain -> {a.keluar}")
    for m, k, isi in keluar:
        if m <= a.batas_kata:
            for n, _, nama in isi:
                if n < 0:
                    buang[nama].add(k[0])
    if a.buang:
        a.buang.write_text("".join(f"{k}\t{' '.join(sorted(v))}\n" for k, v in sorted(buang.items())), encoding="utf-8")
        print(f"{len(buang)} dari {len(klip)} klip memuat vokal yang lain dari leksikon -> {a.buang}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(required=True)
    u = sub.add_parser("ukur")
    u.add_argument("--klip", type=Path, nargs="+", required=True)
    u.add_argument("--suara", help="voice of a clips.jsonl, which does not name it")
    u.add_argument("--keluar", type=Path, required=True)
    u.set_defaults(jalan=ukur)
    s = sub.add_parser("laporan")
    s.add_argument("berkas", nargs="+")
    s.add_argument("--keluar", type=Path, required=True)
    s.add_argument("--minimal", type=int, default=3, help="fewest clips with the word")
    s.add_argument("--buang", type=Path, help="write the clips whose vowel is clearly the other one")
    s.add_argument("--batas", type=float, default=-1.0, help="a vowel counts as clearly the other one at this score or below")
    s.add_argument("--batas-kata", type=float, default=-0.5, help="a word is read the other way at this median or below")
    s.set_defaults(jalan=laporan)
    a = p.parse_args()
    a.jalan(a)


if __name__ == "__main__":
    main()
