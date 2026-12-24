"""Whisper scoring: the teacher's reading and what Whisper writes must meet in the same words."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

AKAR = Path(__file__).resolve().parents[1]
RESEP = Path(os.environ.get("RESEP_DIR", "/opt/recipe"))
pytestmark = pytest.mark.skipif(not (RESEP / "recipe.py").exists(), reason="set RESEP_DIR ke resep yang dipasang")

PASANGAN = [("dua belas ribu lima ratus rupiah", "Rp12.500"), ("pukul lima lewat tiga puluh", "Pukul 05.30."), ("be pe je es", "BPJS"),
            ("pada tahun dua ribu sembilan belas", "pada tahun 2019"), ("anak-anak", "anak anak"), ("sepuluh persen", "10%")]


def test_kedua_sisi_sama():
    kode = ("import sys, json; sys.path.insert(0, sys.argv[1]); import bungkus_whisper as b\n"
            "b.pasang(sys.argv[2] + '/scripts/whisper_check.py', sys.argv[3])\n"
            "from metrics import cer, normalize\nfrom numerals import whisper_digits\n"
            "for a, h in json.loads(sys.argv[4]): print(cer(normalize(a), normalize(whisper_digits(h))), normalize(a), '|', normalize(h))")
    import json
    h = subprocess.run([sys.executable, "-c", kode, str(AKAR / "runpod"), str(RESEP), str(AKAR / "frontend/dist/frontend_id.py"), json.dumps(PASANGAN)],
                       capture_output=True, text=True, check=True).stdout.splitlines()
    assert len(h) == len(PASANGAN) and all(b.startswith("0.0 ") for b in h), h
