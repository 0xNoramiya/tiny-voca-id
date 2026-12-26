#!/usr/bin/env python3
"""Build the training text: pinned public sources plus our own sentences, cleaned, with source and licence on every row.

    python scripts/susun_korpus.py --unduhan FOLDER [--jumlah 10000]

FOLDER holds the two downloads named in korpus/sumber.json (their checksums are verified). Writes korpus/korpus.jsonl,
korpus/laporan.json and korpus/dibuang.tsv (every sentence left out, with the reason). Same input, same output.

Which sentences are taken: all of ours, then public ones with a rare sound, then long ones, then the rest, with a ceiling on
short ones. Every row gets a `split`: latih, validasi, uji, or sulit (korpus/sulit.tsv, never rendered for training).
Validation, test and hard sentences have no near-twin anywhere else in the corpus.
"""
import argparse
import bz2
import collections
import hashlib
import json
import random
import re
import sys
from pathlib import Path

AKAR = Path(__file__).resolve().parents[1]
KORPUS = AKAR / "korpus"
sys.path.insert(0, str(AKAR / "frontend" / "python"))
from tiny_voca_id import FONEM, Frontend  # noqa: E402

RAPI = str.maketrans({"“": '"', "”": '"', "‘": "'", "’": "'", "，": ",", "！": "!", "？": "?", "\u00a0": " ", "–": "-", "—": "-"})
BOLEH = re.compile(r"[A-Za-zé0-9 .,?!;:'\"()/%°&-]+")
KATA_MAKS = 24
CACAT = re.compile(r"[()]|[a-z]/[a-z]|tatoeba|[a-z] (?:mu|ku|nya)\b", re.I)      # asides, two words at once, about the website, split suffixes
LANGKA = {"z", "ʃ", "x", "v", "eɪ", "oɪ"}
PENDEK_MAKS = ((3, 0.035), (6, 0.27))      # at most this share of the corpus has 1-3 words, and 4-6 words
MIRIP = 0.6                                # shared words / all words of two sentences, from which they count as near-twins


def kunci(teks):
    """Two sentences are the same when only case and punctuation differ."""
    return " ".join(re.sub(r"[^\w\s]", " ", teks.lower()).split())


def rapikan(teks):
    teks = " ".join(teks.translate(RAPI).split())
    if teks.count('"') % 2:
        teks = teks.replace('"', "")
    teks = teks[:1].upper() + teks[1:]
    return teks if teks[-1:] in ".?!\"" else teks.rstrip(",;:-") + "."


def periksa_sha(path, sha):
    isi = path.read_bytes()
    if hashlib.sha256(isi).hexdigest() != sha:
        raise SystemExit(f"{path}: checksum berbeda dari korpus/sumber.json")
    return isi


def baca_sumber(unduhan):
    pin = json.loads((KORPUS / "sumber.json").read_text())
    cv, tt = pin["common_voice"], pin["tatoeba"]
    tatoeba = collections.OrderedDict()
    for baris in bz2.decompress(periksa_sha(unduhan / tt["berkas"], tt["sha256"])).decode().splitlines():
        nomor, _, teks, penulis = baris.split("\t")[:4]
        tatoeba.setdefault(kunci(teks), (nomor, penulis if penulis != "\\N" else "", teks))
    for path in sorted((KORPUS / "tulis").glob("*.txt")):
        for teks in path.read_text(encoding="utf-8").splitlines():
            if teks.strip():
                yield {"text": teks.strip(), "source": "tiny-voca-id", "category": path.stem, "license": "CC-BY-4.0"}
    for teks in periksa_sha(unduhan / Path(cv["berkas"]).name, cv["sha256"]).decode().splitlines():
        if not teks.strip():
            continue
        baris = {"text": teks.strip(), "source": "common-voice", "category": "umum", "license": "CC0-1.0"}
        if kunci(teks) in tatoeba:         # the same sentence under two licences: follow the stricter one and give credit
            nomor, penulis, _ = tatoeba[kunci(teks)]
            baris |= {"source": "common-voice+tatoeba", "license": "CC-BY-2.0-FR", "tatoeba_id": nomor, "author": penulis}
        yield baris
    for nomor, penulis, teks in tatoeba.values():
        yield {"text": teks, "source": "tatoeba", "category": "umum", "license": "CC-BY-2.0-FR", "tatoeba_id": nomor, "author": penulis}


class Mirip:
    """Finds sentences that share most of their words."""

    def __init__(self, baris):
        self.kata = [frozenset(kunci(b["text"]).split()) for b in baris]
        self.indeks = collections.defaultdict(list)
        for i, ks in enumerate(self.kata):
            for k in ks:
                self.indeks[k].append(i)

    def cari(self, teks, kecuali=-1):
        ks = frozenset(kunci(teks).split())
        sama = collections.Counter(i for k in ks for i in self.indeks.get(k, ()) if i != kecuali)
        return [i for i, n in sama.items() if n / len(ks | self.kata[i]) >= MIRIP]


def baca_sulit(f):
    """The hard set must be readable without a single guess: a wrong reading there would hide behind the model."""
    salah = []
    for baris in (KORPUS / "sulit.tsv").read_text(encoding="utf-8").splitlines():
        if not baris.strip():
            continue
        kategori, teks = baris.split("\t")
        normal = f.normalkan(teks)
        tebakan = [k for k, _, asal, _ in f.ucap.jelaskan(normal) if asal == "tebakan"]
        if tebakan:
            salah.append(f"{', '.join(tebakan)}: {teks}")
        yield {"text": teks, "source": "tiny-voca-id", "category": kategori, "license": "CC-BY-4.0", "read": normal, "words": len(normal.split()), "split": "sulit"}
    if salah:
        raise SystemExit("kumpulan sulit masih memuat tebakan:\n  " + "\n  ".join(salah))


def aturan_buang():
    """korpus/saring.tsv: reason<TAB>regular expression, matched without regard to case on whole words."""
    for baris in (KORPUS / "saring.tsv").read_text(encoding="utf-8").splitlines():
        if baris.strip() and not baris.startswith("#"):
            alasan, pola = baris.split("\t")
            yield alasan, re.compile(rf"\b(?:{pola})\b", re.I)


def alasan_buang(baris, f, saring):
    teks, milik_kami = baris["text"], baris["source"] == "tiny-voca-id"
    if not BOLEH.fullmatch(teks):
        return "tanda baca atau huruf asing"
    for alasan, pola in saring:
        if pola.search(teks):
            return alasan
    if not milik_kami and CACAT.search(teks):
        return "susunan yang membingungkan kalau dibaca"
    try:
        normal = f.normalkan(teks)
        kata = f.ucap.jelaskan(normal)
    except ValueError as galat:
        return f"ditolak normaliser: {galat}"
    jumlah = len(normal.split())
    if jumlah > KATA_MAKS:
        return "terlalu panjang"
    if baris["source"] == "tatoeba" and jumlah < 7:
        return "tatoeba pendek (kalimat pendek sudah cukup)"
    tebakan = [k for k, _, asal, _ in kata if asal == "tebakan"]
    if tebakan:
        return "ada kata yang bacaannya masih tebakan: " + ", ".join(tebakan) if milik_kami else "ada kata yang bacaannya masih tebakan"
    baris |= {"read": normal, "words": jumlah}
    baris["_fonem"] = collections.Counter(p for _, _, _, b in kata for g in b if g for p, _ in g)
    return None


def golongan(baris):
    """The ceiling a short sentence falls under, or 0."""
    return next((n for n, _ in PENDEK_MAKS if baris["words"] <= n), 0)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--unduhan", type=Path, required=True)
    p.add_argument("--jumlah", type=int, default=10000)
    p.add_argument("--tahan", type=int, default=200, help="sentences held out for validation, and as many again for the test")
    p.add_argument("--nama-maks", type=int, default=120, help="how many sentences may contain the same first name from the sources")
    a = p.parse_args()
    f, saring = Frontend(), list(aturan_buang())
    acak = random.Random(20261224)
    sulit = list(baca_sulit(f))
    kunci_sulit, mirip_sulit = {kunci(b["text"]) for b in sulit}, Mirip(sulit)
    ada, dibuang, terima = set(), [], collections.defaultdict(list)
    for baris in baca_sumber(a.unduhan):
        k = kunci(baris["text"])
        asli, baris["text"] = baris["text"], rapikan(baris["text"])
        if not k or k in ada:
            alasan = "kembar"
        elif k in kunci_sulit or mirip_sulit.cari(baris["text"]):
            alasan = "ada di kumpulan sulit, atau mirip sekali"
        else:
            alasan = alasan_buang(baris, f, saring)
        ada.add(k)
        if alasan:
            dibuang.append((alasan, baris["source"], asli))
        else:
            terima[baris["source"]].append(baris)
    pilih = list(terima["tiny-voca-id"])
    publik = [b for s in ("common-voice", "common-voice+tatoeba", "tatoeba") for b in terima[s]]
    acak.shuffle(publik)
    publik.sort(key=lambda b: (not LANGKA & b["_fonem"].keys(), b["words"] < 11))       # stable: the shuffle decides the rest
    jatah = {n: round(bagian * a.jumlah) for n, bagian in PENDEK_MAKS}
    isi, nama = collections.Counter(map(golongan, pilih)), collections.Counter()
    for baris in publik:
        # The same few names fill the public sources, so those are thinned.
        orang = set(re.findall(r"\b(Tom|Mary|Maria|John|Jim|Bob|Ken|Jane|Tanaka|Yamada|Sato|Sami|Layla|Ziri|Yanni)\b", baris["text"]))
        n = golongan(baris)
        if any(nama[o] >= a.nama_maks for o in orang):
            alasan = "nama yang sama terlalu sering"
        elif n and isi[n] >= jatah[n]:
            alasan = "kalimat pendek sudah cukup"
        elif len(pilih) >= a.jumlah:
            alasan = "tidak diperlukan lagi"
        else:
            nama.update(orang)
            isi[n] += 1
            pilih.append(baris)
            continue
        dibuang.append((alasan, baris["source"], baris["text"]))
    if len(pilih) < a.jumlah:
        raise SystemExit(f"hanya {len(pilih)} kalimat yang lolos, diminta {a.jumlah}")
    pilih.sort(key=lambda b: kunci(b["text"]))       # so that moving a sentence to another file never changes the split
    mirip, urut = Mirip(pilih), list(range(len(pilih)))
    acak.shuffle(urut)
    sendiri = (i for i in urut if not mirip.cari(pilih[i]["text"], kecuali=i))
    for bagian in ("validasi", "uji"):
        for _ in range(a.tahan):
            pilih[next(sendiri)]["split"] = bagian
    for baris in pilih:
        baris.setdefault("split", "latih")
    fonem = sum((b.pop("_fonem") for b in pilih), collections.Counter())
    keluar = [{"id": "t_" + hashlib.sha1(b["text"].encode()).hexdigest()[:16], **b} for b in pilih + sulit]
    keluar.sort(key=lambda b: b["id"])
    if len({b["id"] for b in keluar}) != len(keluar):
        raise SystemExit("ada id kembar")
    (KORPUS / "korpus.jsonl").write_text("".join(json.dumps(b, ensure_ascii=False) + "\n" for b in keluar), encoding="utf-8")
    (KORPUS / "dibuang.tsv").write_text("".join("\t".join(x) + "\n" for x in sorted(dibuang)), encoding="utf-8")
    total = sum(fonem.values())
    laporan = {
        "kalimat": len(keluar), "kata": sum(b["words"] for b in keluar), "bagian": collections.Counter(b["split"] for b in keluar),
        "sumber": collections.Counter(b["source"] for b in keluar), "lisensi": collections.Counter(b["license"] for b in keluar),
        "kategori": collections.Counter(b["category"] for b in keluar),
        "panjang_kata": {k: sum(lo <= b["words"] <= hi for b in keluar) for k, lo, hi in
                         (("1-3", 1, 3), ("4-6", 4, 6), ("7-10", 7, 10), ("11-15", 11, 15), ("16+", 16, 99))},
        "tanya": sum(b["text"].endswith("?") for b in keluar), "seru": sum(b["text"].endswith("!") for b in keluar),
        "dibuang": collections.Counter(re.split(r"[:(]", x[0])[0].strip() for x in dibuang),
        "fonem": {p: {"jumlah": fonem[p], "per_seribu": round(1000 * fonem[p] / total, 2)} for p in sorted(FONEM, key=lambda p: fonem[p])},
        "sha256": hashlib.sha256((KORPUS / "korpus.jsonl").read_bytes()).hexdigest()}
    (KORPUS / "laporan.json").write_text(json.dumps(laporan, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in laporan.items() if k != "fonem"}, ensure_ascii=False, indent=1))
    print("fonem paling jarang:", {p: v["jumlah"] for p, v in list(laporan["fonem"].items())[:10]})


if __name__ == "__main__":
    main()
