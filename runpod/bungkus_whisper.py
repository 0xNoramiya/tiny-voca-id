#!/usr/bin/env python3
"""Runs the recipe's whisper_check.py or whisper_score.py with our normaliser on both sides.

    python runpod/bungkus_whisper.py /opt/recipe/scripts/whisper_check.py --root ...

The recipe spells out digits with num2words. The teacher read "Rp12.500" the way our front end does, and Whisper may write it
back as "Rp12.500", "12.500 rupiah" or in words. Only the same normaliser on both sides makes these comparable.
"""
import importlib.util
import os
import runpy
import sys
from pathlib import Path


def pasang(skrip, frontend):
    sys.path.insert(0, str(Path(skrip).resolve().parent))
    spec = importlib.util.spec_from_file_location("frontend_id", frontend)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    import metrics
    import numerals
    asli = metrics.normalize
    metrics.normalize = lambda teks: asli(modul.normalkan(teks))
    numerals.whisper_digits = lambda teks, decimal=".", symbols=None: teks     # our normaliser reads Whisper's digits itself


if __name__ == "__main__":
    skrip = sys.argv[1]
    pasang(skrip, os.environ["TVID_FRONTEND"])
    sys.argv = sys.argv[1:]
    runpy.run_path(skrip, run_name="__main__")
