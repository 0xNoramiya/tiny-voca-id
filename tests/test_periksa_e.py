import json
import subprocess
import sys
from pathlib import Path

SKRIP = Path(__file__).resolve().parents[1] / "scripts" / "periksa_e.py"


def klip(i, *vokal, suara="PR1"):
    return {"klip": f"{suara}-t{i}", "suara": suara, "e": [dict(zip(("kata", "baca", "ke", "sumber", "leksikon", "kiri", "bukti"), v)) for v in vokal]}


def test_bias_sesudah_s_bukan_kesalahan(tmp_path):
    """The recogniser leans to e after s. Words there must be judged against each other, not against zero."""
    isi = [klip(i, ("besar", "bêsar", 1, "leksikon", "ə", "b", -4.0), ("bebek", "bébék", 1, "leksikon", "e", "b", 4.0),
                ("sekitar", "sêkitar", 1, "leksikon", "ə", "s", 1.0), ("seri", "séri", 1, "leksikon", "e", "s", 6.0)) for i in range(40)]
    isi += [klip(100 + i, ("setan", "sétan", 1, "leksikon", "e", "s", 0.5)) for i in range(3)]       # heard as schwa, although above zero
    isi += [klip(200, ("besar", "bêsar", 1, "leksikon", "ə", "b", 4.0))]                             # one misread clip
    (tmp_path / "PR1.jsonl").write_text("".join(json.dumps(k) + "\n" for k in isi))
    subprocess.run([sys.executable, str(SKRIP), "laporan", str(tmp_path / "PR1.jsonl"), "--keluar", str(tmp_path / "l.tsv"), "--buang", str(tmp_path / "b.tsv")], check=True)
    assert [x.split("\t")[0] for x in (tmp_path / "l.tsv").read_text().splitlines()[1:]] == ["setan"]
    assert (tmp_path / "b.tsv").read_text().splitlines() == ["PR1-t100\tsetan", "PR1-t101\tsetan", "PR1-t102\tsetan", "PR1-t200\tbesar"]


def test_suara_disetarakan_dulu(tmp_path):
    """A voice whose vowels all sound more like e to the recogniser is not misreading every schwa."""
    def biasa(geser, suara):
        return [klip(i, ("besar", "bêsar", 1, "leksikon", "ə", "b", geser - 3.0), ("bebek", "bébék", 1, "leksikon", "e", "b", geser + 3.0), suara=suara) for i in range(40)]
    isi = biasa(0.0, "PR1") + biasa(6.0, "LK1") + [klip(100, ("besar", "bêsar", 1, "leksikon", "ə", "b", 3.0), suara="PR1")]
    (tmp_path / "semua.jsonl").write_text("".join(json.dumps(k) + "\n" for k in isi))
    subprocess.run([sys.executable, str(SKRIP), "laporan", str(tmp_path / "semua.jsonl"), "--keluar", str(tmp_path / "l.tsv"), "--buang", str(tmp_path / "b.tsv")], check=True)
    assert (tmp_path / "b.tsv").read_text().splitlines() == ["PR1-t100\tbesar"]


def test_kata_yang_selalu_dibaca_lain(tmp_path):
    """The lexicon stays as it is, so every clip that is heard the other way goes, also those above the limit for a single vowel."""
    isi = [klip(i, ("besar", "bêsar", 1, "leksikon", "ə", "b", -4.0), ("bebek", "bébék", 1, "leksikon", "e", "b", 4.0)) for i in range(40)]
    isi += [klip(100 + i, ("apel", "apêl", 1, "leksikon", "ə", "p", b)) for i, b in enumerate((2.5, 2.8, 2.2, -3.0))]
    isi += [klip(200, ("kera", "kêra", 1, "leksikon", "ə", "k", 2.8))]                               # once is not again and again
    (tmp_path / "PR1.jsonl").write_text("".join(json.dumps(k) + "\n" for k in isi))
    subprocess.run([sys.executable, str(SKRIP), "laporan", str(tmp_path / "PR1.jsonl"), "--keluar", str(tmp_path / "l.tsv"), "--buang", str(tmp_path / "b.tsv")], check=True)
    assert (tmp_path / "b.tsv").read_text().splitlines() == ["PR1-t100\tapel", "PR1-t101\tapel", "PR1-t102\tapel"]


def test_bunyi_yang_tidak_terbedakan_tidak_dinilai(tmp_path):
    """After ny both vowels look alike to the recogniser, so a high or low value there says nothing."""
    isi = [klip(i, ("besar", "bêsar", 1, "leksikon", "ə", "b", -4.0), ("bebek", "bébék", 1, "leksikon", "e", "b", 4.0),
                ("nyeri", "nyéri", 1, "leksikon", "e", "ɲ", 3.2), ("menyebut", "mênyêbut", 3, "leksikon", "ə", "ɲ", 3.0 if i else 4.0)) for i in range(40)]
    (tmp_path / "PR1.jsonl").write_text("".join(json.dumps(k) + "\n" for k in isi))
    subprocess.run([sys.executable, str(SKRIP), "laporan", str(tmp_path / "PR1.jsonl"), "--keluar", str(tmp_path / "l.tsv"), "--buang", str(tmp_path / "b.tsv")], check=True)
    assert (tmp_path / "b.tsv").read_text() == ""
