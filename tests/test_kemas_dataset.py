import json
import subprocess
import sys
from pathlib import Path

import pytest

pq = pytest.importorskip("pyarrow.parquet")
sf = pytest.importorskip("soundfile")
AKAR = Path(__file__).resolve().parents[1]


def test_kemas(tmp_path):
    korpus = [json.loads(x) for x in (AKAR / "korpus/korpus.jsonl").read_text(encoding="utf-8").splitlines()]
    tatoeba, sendiri = next(b for b in korpus if b.get("tatoeba_id")), next(b for b in korpus if not b.get("tatoeba_id"))
    (tmp_path / "s/dataset/trim/audio").mkdir(parents=True)
    (tmp_path / "s/align/annotations").mkdir(parents=True)
    klip = [{"id": f"PR1-{b['id']}", "text_id": b["id"], "text": b["text"], "voice_id": "PR1", "audio": f"audio/{i}.wav", "whisper_cer": 0.0} for i, b in enumerate((tatoeba, sendiri, sendiri))]
    klip[2]["id"] = "ditolak-penyelaras"
    for i in range(3):
        sf.write(tmp_path / f"s/dataset/trim/audio/{i}.wav", [0.1] * 2400, 24000)
    for bagian in ("train", "validation", "test"):
        (tmp_path / f"s/dataset/trim/{bagian}.jsonl").write_text("".join(json.dumps(k) + "\n" for k in klip))
        (tmp_path / f"s/align/annotations/{bagian}.jsonl").write_text(
            "".join(json.dumps({"id": k["id"], "frames": 10, "symbols": "<bos> b a t u . <eos>", "stress": [0, 0, 1, 0, 0, 0, 0]}) + "\n" for k in klip[:2]))
    subprocess.run([sys.executable, str(AKAR / "scripts/kemas_dataset.py"), "--state", str(tmp_path / "s"), "--keluar", str(tmp_path / "k")], check=True)
    isi = {b["source_url"] != "": b for b in pq.read_table(tmp_path / "k/data/train-00000-of-00001.parquet").to_pylist()}
    assert set(isi) == {True, False} and isi[True]["author"] == tatoeba["author"] and isi[True]["text_license"] == "CC-BY-2.0-FR"
    assert isi[False]["phones"] == "b ˈa t u ." and isi[False]["synthetic"] and isi[False]["audio"]["bytes"][:4] == b"fLaC"
