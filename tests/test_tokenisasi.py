"""Our tokens must be the ones the model was trained on. Needs the pinned engine for the comparison:
MESIN_DIR=/path/to/tiny-voca-it python -m pytest tests/test_tokenisasi.py"""
import importlib.util
import json
import os
import sys
import types
from pathlib import Path

import pytest

AKAR = Path(__file__).resolve().parents[1]
MESIN = Path(os.environ.get("MESIN_DIR", "/opt/tiny-voca")) / "src" / "tiny_voca"
sys.path.insert(0, str(AKAR / "frontend" / "python"))
from tiny_voca_id import Frontend  # noqa: E402
from tiny_voca_id.tokenisasi import PANJANG, kalimat, potongan, token  # noqa: E402
from tiny_voca_id.ucap import FONEM, VOKAL_FONEM  # noqa: E402


@pytest.fixture
def mesin(monkeypatch):
    """The engine's text module without its package, which would import torch."""
    if not (MESIN / "text.py").exists():
        pytest.skip("set MESIN_DIR ke mesin yang dipasang")
    paket = types.ModuleType("tiny_voca")
    paket.__path__ = [str(MESIN)]
    for nama in [n for n in sys.modules if n.split(".")[0] == "tiny_voca"]:
        monkeypatch.delitem(sys.modules, nama)
    monkeypatch.setitem(sys.modules, "tiny_voca", paket)
    from tiny_voca import languages, text
    spec = importlib.util.spec_from_file_location("frontend_id", AKAR / "frontend/dist/frontend_id.py")
    depan = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(depan)
    text.espeak_words = lambda piece, voice=None: depan.words(piece)
    konsonan = tuple(x for x in FONEM if x not in VOKAL_FONEM)
    profil = languages.LanguageProfile(language="id", locale="id-ID", version=1, espeak_voice="x", consonants=konsonan, vowels=tuple(sorted(VOKAL_FONEM)),
                                       voiceless=frozenset(), fricatives=frozenset(), abbreviations=frozenset(), canonical_map={}, expansions={},
                                       aligner_labels={}, default_asr_language="id", closure_consonants=frozenset())
    yield lambda teks: text.phonemize(teks, profil), list(profil.symbols)
    for nama in [n for n in sys.modules if n.split(".")[0] == "tiny_voca"]:
        sys.modules.pop(nama)


def test_sama_dengan_mesin(mesin):
    fonem, simbol = mesin
    f = Frontend()
    kalimat_uji = [json.loads(x)["text"] for x in (AKAR / "korpus/korpus.jsonl").read_text(encoding="utf-8").splitlines()]
    kalimat_uji += [x.split("\t")[1] for x in (AKAR / "tests/data/normalisasi.tsv").read_text(encoding="utf-8").splitlines() if x and x[0] != "#"]
    beda = []
    for teks in kalimat_uji:
        ids, tekanan = token(f.normalkan(teks), f.kata, simbol)
        try:
            p = fonem(teks)
        except ValueError:          # nothing to pronounce
            p = None
        if (ids, tekanan) != ((list(p.ids), list(p.stress)) if p else ([], [])):
            beda.append(teks)
    assert not beda, f"{len(beda)} dari {len(kalimat_uji)} berbeda, misalnya {beda[:5]}"


def test_potongan():
    assert potongan("Jum'at, pukul 08.15.") == [(False, "Jum'at"), (True, ","), (False, "pukul 08.15"), (True, ".")]


def test_teks_panjang_dipotong():
    teks = "Selamat pagi. Apa kabar? " + "Kami membeli beras, telur, dan kecap di warung sebelah rumah nenek " * 6
    hasil = kalimat(teks)
    assert hasil[:2] == ["Selamat pagi.", "Apa kabar?"] and max(map(len, hasil)) <= PANJANG
    assert " ".join(hasil).split() == teks.split()
