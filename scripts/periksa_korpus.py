#!/usr/bin/env python3
"""What the front end makes of a sentence file: rejected sentences, guessed words, phone counts.

    python scripts/periksa_korpus.py kalimat.txt [--mesin PATH_TO_tiny-voca-it/src] [--json laporan.json]

With --mesin every sentence also goes through the pinned engine's own text path (normalize_text, chunks, tokenize) with the
bundled front end installed as the recipe installs it, and the token limit of the model applies.
"""
import argparse
import collections
import importlib.util
import json
import sys
from pathlib import Path

AKAR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AKAR / "frontend" / "python"))
from tiny_voca_id import FONEM, VOKAL_FONEM, Frontend  # noqa: E402

BATAS_TOKEN = 512


def pasang_mesin(src):
    """Same steps as recipe scripts/tv.py: load the module, replace espeak_words, register a profile."""
    from types import MappingProxyType, ModuleType
    paket = ModuleType("tiny_voca")      # the package's __init__ imports torch, which the text path does not need
    paket.__path__ = [str(Path(src) / "tiny_voca")]
    sys.modules["tiny_voca"] = paket
    from tiny_voca import languages, text
    spec = importlib.util.spec_from_file_location("tv_custom_frontend", AKAR / "frontend/dist/frontend_id.py")
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    text.espeak_words = lambda piece, voice=None: modul.words(piece, voice)
    profil = languages.LanguageProfile(
        language="id", locale="id-ID", version=1, espeak_voice="custom:uji", consonants=tuple(f for f in FONEM if f not in VOKAL_FONEM),
        vowels=tuple(f for f in FONEM if f in VOKAL_FONEM), voiceless=frozenset(), fricatives=frozenset(), abbreviations=frozenset())
    languages.PROFILES = MappingProxyType({**languages.PROFILES, "id": profil})
    return lambda kalimat: text.phonemize(kalimat, profil)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("berkas", type=Path)
    p.add_argument("--mesin", type=Path)
    p.add_argument("--json", type=Path)
    a = p.parse_args()
    f = Frontend()
    mesin = pasang_mesin(a.mesin) if a.mesin else None
    kalimat = [x.strip() for x in a.berkas.read_text(encoding="utf-8").splitlines() if x.strip()]
    ditolak, alasan, sumber, tebakan, fonem, dengan_tebakan, beda = [], collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter(), 0, 0
    for k in kalimat:
        try:
            teks = f.normalkan(k)
            kata = f.ucap.jelaskan(teks)
            bagian = [x for _, _, _, b in kata for x in b if x]
            if not bagian:
                raise ValueError("tidak ada yang bisa dibaca")
            if mesin:
                hasil = mesin(k)
                if hasil.unknown:
                    raise ValueError("fonem tidak dikenal")
                if len(hasil.ids) > BATAS_TOKEN:
                    raise ValueError("terlalu panjang")
                fon = [s for s in hasil.symbols if s in FONEM]
                if fon != [x for b in bagian for x, _ in b]:
                    beda += 1      # context windows end at punctuation inside the engine, so homographs may differ
        except Exception as e:
            ditolak.append(k)
            alasan[f"{type(e).__name__}: {e}"] += 1
            continue
        for kt, baca, s, _ in kata:
            sumber[s] += 1
            if s == "tebakan":
                tebakan[kt.lower()] += 1
        dengan_tebakan += any(s == "tebakan" for _, _, s, _ in kata)
        fonem.update(x for b in bagian for x, _ in b)
    n = len(kalimat)
    laporan = {"kalimat": n, "ditolak": len(ditolak), "persen_ditolak": round(100 * len(ditolak) / n, 3), "alasan": dict(alasan),
               "kalimat_dengan_kata_tebakan": dengan_tebakan, "persen_kalimat_dengan_tebakan": round(100 * dengan_tebakan / n, 3),
               "sumber_bacaan": dict(sumber.most_common()), "beda_dengan_jalur_mesin": beda if mesin else "tidak diukur",
               "fonem": dict(fonem.most_common()), "fonem_tidak_muncul": [x for x in FONEM if x not in fonem],
               "kata_tebakan_teratas": dict(tebakan.most_common(40))}
    print(json.dumps(laporan, ensure_ascii=False, indent=1))
    if a.json:
        a.json.write_text(json.dumps(laporan, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
