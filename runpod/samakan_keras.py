#!/usr/bin/env python3
"""Bring all voices of a fresh dataset to the same loudness, with one gain per voice.

    python runpod/samakan_keras.py /state/id/dataset/raw

A cloned voice keeps the level of its reference clip, and the levels of invented voices differ by several dB. The model would
copy that. The quietest voice sets the level, so nothing is amplified or clipped. make_dataset.py links the audio, so scaled
copies replace the links and the rendered corpus stays as it was. The gains are written to preparation.json.
"""
import hashlib
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import soundfile as sf

CONTOH = 400        # clips per voice that are measured


def keras(path):
    """RMS level in dB of the parts that are speech."""
    y, laju = sf.read(path, dtype="float32")
    n = laju // 50
    daya = (y[: len(y) // n * n].reshape(-1, n) ** 2).mean(1)
    return 10 * np.log10(daya[daya > daya.max() * 1e-3].mean())


def main():
    data = Path(sys.argv[1])
    bagian = {p: [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines()] for p in (data / f"{s}.jsonl" for s in ("train", "validation", "test"))}
    semua = [b for isi in bagian.values() for b in isi]
    with ThreadPoolExecutor(16) as kolam:
        tingkat = {}
        for v in sorted({b["voice_id"] for b in semua}):
            milik = sorted((b for b in semua if b["voice_id"] == v), key=lambda b: hashlib.sha256(b["id"].encode()).digest())[:CONTOH]
            tingkat[v] = float(np.median(list(kolam.map(lambda b: keras(data / b["audio"]), milik))))
        naik = {v: round(min(tingkat.values()) - t, 2) for v, t in tingkat.items()}

        def tulis(b):
            path = data / b["audio"]
            y, laju = sf.read(path, dtype="float32")
            sementara = path.with_name(path.name + ".tmp")
            sf.write(sementara, y * 10 ** (naik[b["voice_id"]] / 20), laju, subtype="PCM_16", format="WAV")
            sementara.replace(path)
            b["audio_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        list(kolam.map(tulis, semua))
    for path, isi in bagian.items():
        path.write_text("".join(json.dumps(b, ensure_ascii=False) + "\n" for b in isi), encoding="utf-8")
    persiapan = json.loads((data / "preparation.json").read_text(encoding="utf-8"))
    persiapan["transforms"].append("one gain per voice, so that all voices are equally loud")
    persiapan["voice_gain_db"] = naik
    (data / "preparation.json").write_text(json.dumps(persiapan, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"voice_level_db": {v: round(t, 2) for v, t in tingkat.items()}, "voice_gain_db": naik}))


if __name__ == "__main__":
    main()
