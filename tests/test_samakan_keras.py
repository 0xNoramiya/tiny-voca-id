import json
import subprocess
import sys
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
sf = pytest.importorskip("soundfile")
SKRIP = Path(__file__).resolve().parents[1] / "runpod" / "samakan_keras.py"


def test_suara_sama_keras_dan_asli_utuh(tmp_path):
    data, asal = tmp_path / "raw", tmp_path / "corpus"
    (data / "audio").mkdir(parents=True)
    asal.mkdir()
    nada = np.sin(np.arange(24000) * 2 * np.pi * 200 / 24000)
    baris = {"train": [], "validation": [], "test": []}
    for suara, puncak in (("A", 0.8), ("B", 0.2)):
        for bagian in baris:
            nama = f"{suara}-{bagian}"
            sf.write(asal / f"{nama}.wav", puncak * nada, 24000, subtype="PCM_16")
            (data / "audio" / f"{nama}.wav").symlink_to(asal / f"{nama}.wav")
            baris[bagian].append({"id": nama, "voice_id": suara, "audio": f"audio/{nama}.wav", "audio_sha256": "lama"})
    for bagian, isi in baris.items():
        (data / f"{bagian}.jsonl").write_text("".join(json.dumps(b) + "\n" for b in isi))
    (data / "preparation.json").write_text(json.dumps({"transforms": []}))
    subprocess.run([sys.executable, str(SKRIP), str(data)], check=True)
    puncak = {p.stem: abs(sf.read(p)[0]).max() for p in (data / "audio").glob("*.wav")}
    assert len(puncak) == 6 and all(abs(x - 0.2) < 0.002 for x in puncak.values())
    assert not any(p.is_symlink() for p in (data / "audio").iterdir())
    assert abs(abs(sf.read(asal / "A-train.wav")[0]).max() - 0.8) < 0.002
    assert json.loads((data / "preparation.json").read_text())["voice_gain_db"] == {"A": -12.04, "B": 0.0}
    assert all(json.loads(x)["audio_sha256"] != "lama" for x in (data / "train.jsonl").read_text().splitlines())
