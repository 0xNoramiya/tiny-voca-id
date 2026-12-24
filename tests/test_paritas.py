"""Python and JavaScript must give identical text and identical phones: every test case, the lexicon, and a sentence file."""
import json
import os
import subprocess
import sys
from pathlib import Path

AKAR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AKAR / "frontend" / "python"))
from tiny_voca_id import Frontend  # noqa: E402
from tiny_voca_id.tokenisasi import TANDA, kalimat, token  # noqa: E402
from tiny_voca_id.ucap import FONEM  # noqa: E402

SIMBOL = ["<pad>", "<bos>", "<eos>", "<sp>", "<unk>", *sorted(TANDA), *sorted(FONEM)]


def bandingkan(baris):
    f = Frontend()
    baris = [b.replace("\n", " ") for b in baris if b.strip()]
    js = subprocess.run(["node", str(AKAR / "frontend/js/paritas.mjs"), json.dumps(SIMBOL)], input="\n".join(baris), capture_output=True, text=True, encoding="utf-8")
    assert js.returncode == 0, js.stderr[-2000:]
    hasil = js.stdout.splitlines()
    assert len(hasil) == len(baris)
    beda = []
    for b, j in zip(baris, hasil):
        teks = f.normalkan(b)
        py = json.loads(json.dumps([teks, f.kata(teks), kalimat(teks), token(teks, f.kata, SIMBOL)]))
        if py != json.loads(j):
            beda.append(f"{b!r}\n  py {py[0]!r}\n  js {json.loads(j)[0]!r}")
    assert not beda, f"{len(beda)} dari {len(baris)} berbeda:\n" + "\n".join(beda[:20])


def test_kasus_normalisasi():
    bandingkan([l.split("\t")[1] for l in (AKAR / "tests/data/normalisasi.tsv").read_text(encoding="utf-8").splitlines() if l and l[0] != "#"])


def test_leksikon():
    data = json.loads((AKAR / "frontend/python/tiny_voca_id/data.json").read_text(encoding="utf-8"))
    kata = sorted({*data["leksikon"], *data["homograf"], *data["akar"], *data["gaul"], *data["akronim"]})
    bandingkan(kata + ["me" + k for k in kata] + [k + "kan" for k in kata] + ["ber" + k + "an" for k in kata])


def test_kata_di_luar_leksikon():
    """Invented words, half of one and half of another, so that every e has to be guessed."""
    data = json.loads((AKAR / "frontend/python/tiny_voca_id/data.json").read_text(encoding="utf-8"))
    kata = sorted(k for k in data["leksikon"] if "e" in k)
    bandingkan([a[:len(a) // 2] + b[len(b) // 2:] for lompat in (7, 501) for a, b in zip(kata, kata[lompat:])])


def test_korpus():
    """Point TVID_KORPUS at a text file (one sentence per line) to compare on a whole corpus."""
    jalur = os.environ.get("TVID_KORPUS")
    bandingkan(Path(jalur).read_text(encoding="utf-8").splitlines() if jalur else
               (AKAR / "tests/data/kalimat.txt").read_text(encoding="utf-8").splitlines())
