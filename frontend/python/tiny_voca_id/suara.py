"""Speech from text, on the CPU, without a network once the model is there.

    from tiny_voca_id import Suara
    suara = Suara()
    suara.simpan("Selamat pagi, apa kabar?", "halo.wav", oleh="perempuan")
"""
import hashlib
import json
import os
import urllib.request
import wave
from pathlib import Path

from .tokenisasi import kalimat, token

# The official ONNX Runtime reports usage to Microsoft unless this is set before it is imported. ORT_DISABLE_TELEMETRY=0 keeps the reports.
os.environ.setdefault("ORT_DISABLE_TELEMETRY", "1")

SUARA = {"perempuan": "PR1", "laki-laki": "LK1", "anak perempuan": "AP1", "anak laki-laki": "AL1"}
JEDA = 0.2           # seconds between two sentences
ASAL = "https://huggingface.co/kudaliar/tiny-voca-id/resolve/1e22763865674bda5b87664d4ee5357e32031821/"
SIDIK = {"model-q4.onnx": "0adc18ea140282ee4490c6a19ed5c5e56ccad48ada4654ce633802e7b66a8a23",
         "model.json": "dba087c59af54a86bf5aed0a93ed611e0570743c9db604cb44b3ee7de9437b11",
         "bawaan/model-q4.onnx": "d187a7477a3ec46515ec22ec0f63df1de2227b2e3331415cd68dd250d0706783",
         "bawaan/model.json": "deb1debd62604d948a9a31b3a51b8da79acbde40e070b7c69fc89ab22fb1e5f7"}


def unduh(ringan=False):
    """The folder with the released model. Downloads what is missing and checks every file before it is used."""
    if ASAL is None:
        raise FileNotFoundError("model belum dirilis. Beri folder model hasil latihan sendiri: Suara('folder-model')")
    folder = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "tiny-voca-id" / hashlib.sha256(json.dumps(SIDIK).encode()).hexdigest()[:12]
    for nama, sidik in SIDIK.items():
        if nama.startswith("bawaan/") != ringan or (folder / nama).exists():
            continue
        (folder / nama).parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(ASAL + nama, timeout=60) as jawaban:
            isi = jawaban.read()
        if hashlib.sha256(isi).hexdigest() != sidik:
            raise OSError(f"{nama} yang diunduh rusak atau berubah. Coba lagi")
        sementara = folder / f"{nama}.{os.getpid()}"
        sementara.write_bytes(isi)
        sementara.replace(folder / nama)
    return folder / "bawaan" if ringan else folder


class Suara:
    """All voices are invented. None of them copies a real person. `ringan` picks the smaller, faster model."""

    def __init__(self, folder=None, utas=None, ringan=False):
        import onnxruntime as ort
        from . import Frontend
        folder = Path(folder) if folder else unduh(ringan)
        self.info = json.loads((folder / "model.json").read_text(encoding="utf-8"))
        pilihan = ort.SessionOptions()
        pilihan.intra_op_num_threads = utas or 0
        berkas = next((folder / n for n in ("model.onnx", "model-q4.onnx", "model-fp16.onnx", "model-int8.onnx") if (folder / n).exists()), None)
        if berkas is None:
            raise FileNotFoundError(f"tidak ada model.onnx di {folder}")
        self.sesi = ort.InferenceSession(str(berkas), pilihan, providers=["CPUExecutionProvider"])
        self.depan = Frontend()
        self.laju = self.info["sample_rate"]

    def ucap(self, teks, oleh="perempuan", kecepatan=1.0):
        """Audio as a float32 array, `self.laju` samples per second."""
        import numpy as np
        nama = SUARA.get(oleh, oleh)
        if nama not in self.info["voices"]:
            raise ValueError(f"suara {oleh!r} tidak ada. Pilihan: {', '.join(k for k, v in SUARA.items() if v in self.info['voices']) or self.info['voices']}")
        if not 0.5 <= kecepatan <= 2:
            raise ValueError("kecepatan harus antara 0.5 dan 2")
        satu = lambda x, jenis: np.array([x], dtype=jenis)
        bagian = []
        for baris in teks.splitlines():
            for isi in kalimat(self.depan.normalkan(baris)):
                ids, tekanan = token(isi, self.depan.kata, self.info["symbols"])
                if not ids:
                    continue
                if bagian:
                    bagian.append(np.zeros(int(JEDA * self.laju), dtype=np.float32))
                audio, _ = self.sesi.run(None, {"tokens": satu(ids, np.int64), "stress": satu(tekanan, np.int64), "voice": satu(self.info["voices"].index(nama), np.int64),
                                                "speed": satu(kecepatan, np.float32), "pitch_shift": satu(0, np.float32), "pitch_range": satu(1, np.float32)})
                bagian.append(audio[0])
        if not bagian:
            raise ValueError("tidak ada kata yang bisa diucapkan")
        return np.concatenate(bagian)

    def simpan(self, teks, berkas, oleh="perempuan", kecepatan=1.0):
        """Write a 16-bit WAV file."""
        import numpy as np
        audio = self.ucap(teks, oleh, kecepatan)
        with wave.open(str(berkas), "wb") as f:
            f.setnchannels(1)
            f.setsampwidth(2)
            f.setframerate(self.laju)
            f.writeframes((np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes())
        return berkas
