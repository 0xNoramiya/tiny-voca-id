import json
import subprocess
import sys
from pathlib import Path

SKRIP = Path(__file__).resolve().parents[1] / "scripts" / "uji_dengar.py"


def test_hitung(tmp_path):
    kunci = {f"{i:08x}": {"suara": "PR1", "sistem": s, "id": str(i), "teks": "x"} for i, s in enumerate(("teacher", "model", "teacher", "model"))}
    (tmp_path / "kunci.json").write_text(json.dumps(kunci))
    (tmp_path / "a.txt").write_text("Ini hasil saya:\nTVID1;Banjar;00000000:5,00000001:3x,ffffffff:1\n")
    (tmp_path / "b.csv").write_text('"Timestamp","hasil"\n"2026/12/27 9:00","TVID1;;00000002:4,00000003:4"\n"2026/12/27 9:01","TVID1;;00000002:4,00000003:4"\n')
    r = subprocess.run([sys.executable, str(SKRIP), "hitung", "--kunci", str(tmp_path / "kunci.json"), str(tmp_path / "a.txt"), str(tmp_path / "b.csv")],
                       capture_output=True, text=True, check=True).stdout
    assert "2 pendengar" in r and "| teacher | semua | 2 | 4.5 | 4.50 (4.00 sampai 5.00) | 0 |" in r
    assert "| model | PR1 | 2 | 3.5 | 3.50 (3.00 sampai 4.00) | 1 |" in r
