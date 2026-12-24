import json
import subprocess
import sys
from pathlib import Path

SKRIP = Path(__file__).resolve().parents[1] / "scripts" / "periksa_e.py"


def test_bias_sesudah_s_bukan_kesalahan(tmp_path):
    """The recogniser leans to e after s. Words there must be judged against each other, not against zero."""
    def klip(i, *vokal):
        return {"klip": f"PR1-t{i}", "suara": "PR1", "e": [dict(zip(("kata", "baca", "ke", "sumber", "leksikon", "kiri", "bukti"), v)) for v in vokal]}
    isi = [klip(i, ("besar", "bêsar", 1, "leksikon", "ə", "b", -4.0), ("bebek", "bébék", 1, "leksikon", "e", "b", 4.0),
                ("sekitar", "sêkitar", 1, "leksikon", "ə", "s", 1.0), ("seri", "séri", 1, "leksikon", "e", "s", 6.0)) for i in range(40)]
    isi += [klip(100 + i, ("setan", "sétan", 1, "leksikon", "e", "s", 0.5)) for i in range(3)]       # heard as schwa, although above zero
    isi += [klip(200, ("besar", "bêsar", 1, "leksikon", "ə", "b", 4.0))]                             # one misread clip
    (tmp_path / "PR1.jsonl").write_text("".join(json.dumps(k) + "\n" for k in isi))
    subprocess.run([sys.executable, str(SKRIP), "laporan", str(tmp_path / "PR1.jsonl"), "--keluar", str(tmp_path / "l.tsv"), "--buang", str(tmp_path / "b.tsv")], check=True)
    assert [x.split("\t")[0] for x in (tmp_path / "l.tsv").read_text().splitlines()[1:]] == ["setan"]
    assert (tmp_path / "b.tsv").read_text().splitlines() == ["PR1-t100\tsetan", "PR1-t101\tsetan", "PR1-t102\tsetan", "PR1-t200\tbesar"]
