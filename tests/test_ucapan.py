"""Hand-written pronunciations, homographs in context, symbols the aligner knows, and the file the recipe loads."""
import importlib.util
import json
import re
import subprocess
import sys
import types
from pathlib import Path

AKAR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AKAR / "frontend" / "python"))
from tiny_voca_id import FONEM, Frontend  # noqa: E402
from tiny_voca_id.ucap import Ucap  # noqa: E402

F = Frontend()


def baris(nama):
    return [l.split("\t") for l in (AKAR / "tests/data" / nama).read_text(encoding="utf-8").splitlines() if l and l[0] != "#"]


def test_ucapan():
    salah = []
    for teks, harapan in baris("ucapan.tsv"):
        hasil = " | ".join(" ".join(("ˈ" if s else "") + p for p, s in kata) for kata in F.kata(teks))
        if hasil != harapan:
            salah.append(f"{teks}: harusnya {harapan!r}, hasilnya {hasil!r}")
    assert not salah, "\n".join(salah)


def test_homograf():
    salah = []
    for kalimat, kata, harapan in baris("homograf.tsv"):
        baca = [b for k, b, _, _ in F.ucap.jelaskan(kalimat) if k.lower() == kata]
        if baca != [harapan]:
            salah.append(f"{kalimat}: harusnya {harapan}, hasilnya {baca}")
    assert not salah, "\n".join(salah)


def test_setiap_kata_leksikon_terbaca():
    for kata, baca in F.data["leksikon"].items():
        fonem = [x for b in baca.split(" ") for x, _ in F.ucap.fonem(b)]
        assert fonem and set(fonem) <= set(FONEM), (kata, baca, fonem)
        assert not re.search("e", baca), (kata, baca)


def test_fonem_dikenal_penyelaras():
    """Labels of facebook/wav2vec2-lv-60-espeak-cv-ft at ae45363b. A phone it lacks would be aligned as another sound."""
    label = set((AKAR / "tests/data/label_penyelaras.txt").read_text(encoding="utf-8").split())
    assert set(FONEM) <= label, set(FONEM) - label


def test_dist_terbaru():
    r = subprocess.run([sys.executable, str(AKAR / "scripts/bangun.py"), "--periksa"], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def test_modul_untuk_resep():
    """frontend_id.py stands alone, gives the same result, and puts the normaliser in front of tiny_voca's."""
    paket, teks = types.ModuleType("tiny_voca"), types.ModuleType("tiny_voca.text")
    teks.normalize_text = lambda value, profile=None: value.strip()
    paket.text = teks
    lama = {k: sys.modules.get(k) for k in ("tiny_voca", "tiny_voca.text")}
    sys.modules.update({"tiny_voca": paket, "tiny_voca.text": teks})
    try:
        spec = importlib.util.spec_from_file_location("tv_custom_frontend", AKAR / "frontend/dist/frontend_id.py")
        modul = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modul)
        assert teks.normalize_text("Buka 08.15–09.00, telp (021) 555-1234") == F.normalkan("Buka 08.15–09.00, telp (021) 555-1234")
        assert json.dumps(modul.words("Saya makan apel", "id")) == json.dumps(F.kata("Saya makan apel"))
        assert modul.teacher_text("dua belas") == "dua belas"
        pertama = teks.normalize_text
        modul._pasang()
        assert teks.normalize_text is pertama          # loading twice must not normalise twice
    finally:
        for k, v in lama.items():
            sys.modules.pop(k, None) if v is None else sys.modules.__setitem__(k, v)


def test_ajari():
    f = Frontend()
    for kata, baca in (("apel", "apél"), ("BPJS", "bépéjéés"), ("Zeblekuk", "zéblékuk")):
        f.ajari(kata, baca)
        assert f.ucap.jelaskan(f"beli {kata} pagi")[1][1:3] == (baca, "leksikon")
    assert F.ucap.jelaskan("apel")[0][1] == "apêl"      # another Frontend keeps its own reading


def test_tebakan_untuk_kata_baru():
    """Hide a tenth of the lexicon at a time, learn from the rest, and guess the hidden words. docs/bunyi.md quotes the result."""
    sys.path.insert(0, str(AKAR / "scripts"))
    from bangun import latih_tebakan
    isi = [(k, b) for k, b in F.data["leksikon"].items() if "e" in k and re.sub("[éê]", "e", b.replace("K", "k").replace(".", "").replace("'", "")) == k]
    kata = huruf = semua = 0
    for lipat in range(10):
        sisa = dict(x for i, x in enumerate(isi) if i % 10 != lipat)
        u = Ucap({**F.data, "tebakan": latih_tebakan(sisa)})
        for k, b in isi[lipat::10]:
            t, b = (re.findall("[éê]", x) for x in (u._tebak(k)[0], b))
            kata, huruf, semua = kata + (t == b), huruf + sum(x == y for x, y in zip(t, b)), semua + len(b)
    print(f"seluruh e benar pada {kata / len(isi):.1%} dari {len(isi)} kata, tiap e benar {huruf / semua:.1%}")
    assert kata / len(isi) > 0.7
