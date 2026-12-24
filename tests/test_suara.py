"""Speaking with a stand-in for the model: every token lasts one frame."""
import hashlib
import json
import sys
import types
import wave
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "frontend" / "python"))
from tiny_voca_id import FONEM, suara  # noqa: E402
from tiny_voca_id.tokenisasi import TANDA  # noqa: E402


@pytest.fixture
def folder(tmp_path, monkeypatch):
    panggilan = []

    class Sesi:
        def __init__(self, path, *_, **__):
            assert Path(path).name == "model.onnx"

        def run(self, _, masuk):
            panggilan.append(masuk)
            n = masuk["tokens"].shape[1]
            return np.full((1, n * 256), 0.5, dtype=np.float32), np.ones((1, n), dtype=np.int64)
    monkeypatch.setitem(sys.modules, "onnxruntime", types.SimpleNamespace(SessionOptions=types.SimpleNamespace, InferenceSession=Sesi))
    (tmp_path / "model.onnx").write_bytes(b"x")
    (tmp_path / "model.json").write_text(json.dumps({"sample_rate": 24000, "voices": ["PR1", "LK1"], "symbols": [
        "<pad>", "<bos>", "<eos>", "<sp>", "<unk>", *sorted(TANDA), *FONEM]}), encoding="utf-8")
    return tmp_path, panggilan


def test_tiap_kalimat_sendiri(folder):
    path, panggilan = folder
    s = suara.Suara(path)
    s.simpan("Rapat pukul 08.15. Jangan lupa!\nTerima kasih", path / "a.wav", oleh="laki-laki", kecepatan=1.2)
    assert len(panggilan) == 3 and all(m["voice"][0] == 1 and m["speed"][0] == np.float32(1.2) for m in panggilan)
    n = sum(m["tokens"].shape[1] for m in panggilan) * 256 + 2 * int(0.2 * 24000)
    with wave.open(str(path / "a.wav")) as w:
        assert (w.getnframes(), w.getframerate(), w.getnchannels()) == (n, 24000, 1)


def test_salah_pakai(folder):
    s = suara.Suara(folder[0])
    for argumen in (dict(teks="halo", oleh="robot"), dict(teks="halo", kecepatan=9), dict(teks="?!")):
        with pytest.raises(ValueError):
            s.ucap(**argumen)


def test_unduhan_diperiksa(folder, tmp_path_factory, monkeypatch):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path_factory.mktemp("cache")))
    with pytest.raises(FileNotFoundError, match="belum dirilis"):
        suara.Suara()
    isi = {n: hashlib.sha256((folder[0] / n).read_bytes()).hexdigest() for n in ("model.onnx", "model.json")}
    monkeypatch.setattr(suara, "ASAL", folder[0].as_uri() + "/")
    monkeypatch.setattr(suara, "SIDIK", {**isi, "model.onnx": "0" * 64})
    with pytest.raises(OSError, match="rusak"):
        suara.Suara()
    monkeypatch.setattr(suara, "SIDIK", isi)
    assert len(suara.Suara().ucap("halo")) > 0
