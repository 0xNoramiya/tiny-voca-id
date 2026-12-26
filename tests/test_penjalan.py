"""The RunPod runner, without a GPU: each environment's `python` is a stand-in that records how it was called.
Needs the pinned recipe: RESEP_DIR=/path/to/tiny-voca-any-language python -m pytest tests/test_penjalan.py"""
import hashlib
import json
import os
import signal
import stat
import subprocess
import sys
import time
from pathlib import Path

import pytest

AKAR = Path(__file__).resolve().parents[1]
RESEP = os.environ.get("RESEP_DIR", "/opt/recipe")
pytestmark = pytest.mark.skipif(not Path(RESEP, "recipe.py").exists(), reason="set RESEP_DIR ke resep yang dipasang")

PALSU = """#!{py}
import json, os, sys, time
from pathlib import Path
kunci = ("HF_HOME", "HF_HUB_OFFLINE", "TV_PROFILE", "CUDA_VISIBLE_DEVICES", "PATH", "HOME", "TVID_FRONTEND")
with open({catatan!r}, "a") as f:
    f.write(json.dumps(dict(argv=sys.argv[1:], pid=os.getpid(), env={{k: os.environ.get(k) for k in kunci}})) + "\\n")
if "--output" in sys.argv:
    d = Path(sys.argv[sys.argv.index("--output") + 1].replace("/state/", {state!r} + "/", 1))
    d.mkdir(parents=True, exist_ok=True)
    (d / "separuh").write_text("x")
    if os.environ.get("LAMBAT"):
        time.sleep(float(os.environ["LAMBAT"]))
    (d / "summary.json").write_text("{{}}")
"""


@pytest.fixture
def pod(tmp_path, monkeypatch):
    volume, env, state = tmp_path / "volume", tmp_path / "env", tmp_path / "state"
    catatan = tmp_path / "panggilan.jsonl"
    for nama in ("engine", "teacher", "quality"):
        (env / nama / "bin").mkdir(parents=True)
        python = env / nama / "bin" / "python"
        python.write_text(PALSU.format(py=sys.executable, catatan=str(catatan), state=str(state)))
        python.chmod(python.stat().st_mode | stat.S_IXUSR)
    (volume / "inputs").mkdir(parents=True)
    config = json.loads((AKAR / "config/uji.json").read_text())
    korpus = volume / "inputs" / "korpus.jsonl"
    korpus.write_bytes((AKAR / "config/uji/korpus.jsonl").read_bytes())
    config["texts"]["corpus"] = str(korpus)
    (tmp_path / "uji.json").write_text(json.dumps(config))
    for k, v in dict(RESEP_DIR=RESEP, ENV_DIR=env, VOLUME_DIR=volume, STATE_LINK=state, GPUS="0", LOKAL_DIR=tmp_path / "lokal", MODEL_DIR=tmp_path / "model").items():
        monkeypatch.setenv(k, str(v))
    monkeypatch.setenv("TVID_HOME_UJI", str(tmp_path / "home"))
    monkeypatch.delenv("RUNPOD_POD_ID", raising=False)

    class Pod:
        config_path, akar, rumah = tmp_path / "uji.json", tmp_path, volume / "state" / "uji"

        def panggilan(self):
            return [json.loads(x) for x in catatan.read_text().splitlines()] if catatan.exists() else []

        def buat(self):
            sys.path.insert(0, str(AKAR / "runpod"))
            sys.modules.pop("penjalan", None)
            import penjalan
            asli = penjalan.variabel_layanan
            penjalan.variabel_layanan = lambda: {k: (e, {**v, "HOME": str(tmp_path / "home")}) for k, (e, v) in asli().items()}
            p = penjalan.Penjalan(self.config_path)
            for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
                signal.signal(s, signal.SIG_DFL)
            return p
    return Pod()


def test_teks_beku_dan_pembagian(pod):
    p = pod.buat()
    p.stage("texts")
    baris = p.jsonl(p.h / "texts" / "texts.jsonl")
    pisah = json.loads((p.h / "texts" / "splits.json").read_text())
    assert len(baris) == 50 and {k: len(v) for k, v in pisah.items()} == {"validation": 5, "test": 5}
    assert any("45.000" in b["text"] for b in baris)          # the recipe's own stage would have dropped it
    assert (p.h / ".done" / "texts").exists()
    catatan = p.jsonl(p.h / "waktu.jsonl")
    p.stage("texts")
    assert p.jsonl(p.h / "waktu.jsonl") == catatan == [{**catatan[0], "tahap": "texts", "hasil": "selesai"}]


def test_kalimat_dibagi_rata_antar_suara(pod):
    config = json.loads(pod.config_path.read_text())
    config["voices"] = [{**config["voices"][0], "id": v} for v in ("A", "B", "C", "D")]
    config["texts"]["voices_per_sentence"] = 2
    pod.config_path.write_text(json.dumps(config))
    p = pod.buat()
    p.stage("texts")
    ditahan = {i for ids in json.loads((p.h / "texts" / "splits.json").read_text()).values() for i in ids}
    bagian = {v: {b["id"] for b in p.bagian_suara(v)} for v in p.voices}
    assert all(ditahan <= b for b in bagian.values())                                       # every voice reads the held-out ones
    latih = {b["id"] for b in p.jsonl(p.h / "texts" / "texts.jsonl")} - ditahan
    assert all(sum(i in b for b in bagian.values()) == 2 for i in latih)
    assert max(map(len, bagian.values())) - min(map(len, bagian.values())) <= 2


def test_kalimat_panjang_tambahan(pod):
    config = json.loads(pod.config_path.read_text())
    config["voices"] = [{**config["voices"][0], "id": v} for v in ("A", "B")]
    config["texts"]["voices_per_sentence"] = 1
    pod.config_path.write_text(json.dumps(config))
    p = pod.buat()
    p.stage("texts")
    sebelum = {v: p.bagian_suara(v) for v in p.voices}
    v, w = p.voices
    p.c["texts"]["extra_long"] = {v: 2}
    punya, ditahan = {b["id"] for b in sebelum[v]}, {i for ids in json.loads((p.h / "texts" / "splits.json").read_text()).values() for i in ids}
    baru = [b for b in p.bagian_suara(v) if b["id"] not in punya]
    sisa = [b for b in p.jsonl(p.h / "texts" / "texts.jsonl") if b["id"] not in punya | {b["id"] for b in baru} | ditahan]
    assert len(baru) == 2 and len(p.bagian_suara(v)) == len(punya) + 2
    assert min(len(b["text"]) for b in baru) >= max(len(b["text"]) for b in sisa)
    assert p.bagian_suara(w) == sebelum[w]


def test_korpus_yang_berubah_ditolak(pod):
    p = pod.buat()
    with open(p.c["texts"]["corpus"], "a") as f:
        f.write("\n")
    with pytest.raises(SystemExit, match="sha256"):
        p.stage("texts")
    assert not (p.h / ".done" / "texts").exists()


def test_lingkungan_tiap_layanan(pod):
    p = pod.buat()
    p.run("engine", ["python", "a"])
    (p.h / "profile.json").write_text("{}")
    p.run("engine", ["python", "b"], gpu="0")
    p.run("teacher", ["python", "c"], gpu="0")
    p.run("whisper", ["python", "/opt/recipe/scripts/whisper_check.py", "--root", "r"], gpu="0")
    p.run("quality", ["python", "/opt/recipe/scripts/quality.py", "--out", "q"])
    e0, e1, g, w, q = pod.panggilan()
    assert e0["env"]["TV_PROFILE"] is None and e0["env"]["CUDA_VISIBLE_DEVICES"] == ""
    assert e1["env"]["TV_PROFILE"] == "/state/id/profile.json" and e1["env"]["CUDA_VISIBLE_DEVICES"] == "0"
    assert (e1["env"]["HF_HOME"], g["env"]["HF_HOME"], w["env"]["HF_HOME"], q["env"]["HF_HOME"]) == (
        "/opt/hf", "/opt/voxcpm/hf", "/state/shared/hf", "/opt/quality/hf")
    assert w["env"]["PATH"].split(":")[0].endswith("env/teacher/bin") and w["env"]["TVID_FRONTEND"] == "/inputs/frontend_id.py"
    assert w["argv"][0].endswith("bungkus_whisper.py") and w["argv"][1:] == ["/opt/recipe/scripts/whisper_check.py", "--root", "r"]
    assert q["argv"][0].endswith("bungkus_mutu.py") and q["argv"][1:] == ["/opt/recipe/scripts/quality.py", "--out", "q"]


def test_model_di_disk_pod_dipakai(pod):
    for nama in ("VoxCPM2", "whisper"):
        (pod.akar / "model" / nama).mkdir(parents=True)
    p = pod.buat()
    p.run("whisper", ["python", "/opt/recipe/scripts/whisper_check.py"], gpu="0")
    assert p.layanan["teacher"][1]["VOXCPM_PATH"] == str(pod.akar / "model" / "VoxCPM2")
    assert pod.panggilan()[0]["env"]["HF_HOME"] == str(pod.akar / "model" / "whisper")


def test_annotate_melanjutkan(pod):
    p = pod.buat()
    perintah = ["python", "tv.py", "-m", "tiny_voca.annotate", "--features", "f", "--output", "/state/id/align/annotations"]
    p.run("engine", perintah)
    assert "--resume" not in pod.panggilan()[-1]["argv"]
    (p.h / "align" / "annotations" / "annotations.json").write_text("{}")
    p.run("engine", perintah)
    assert pod.panggilan()[-1]["argv"][-1] == "--resume"


def test_dataset_utuh_atau_tidak_ada(pod):
    p = pod.buat()
    tujuan = p.h / "dataset" / "raw"
    perintah = ["python", "/opt/recipe/scripts/make_dataset.py", "--output", "/state/id/dataset/raw"]
    p.layanan["quality"][1]["LAMBAT"] = "30"
    proses, _ = p.start("quality", perintah)
    while not pod.panggilan():
        time.sleep(0.05)
    time.sleep(0.2)
    os.killpg(proses.pid, signal.SIGKILL)
    proses.wait()
    assert not tujuan.exists() and tujuan.with_name("raw.tmp").exists()
    p.layanan["quality"][1].pop("LAMBAT")
    p.run("quality", perintah)
    assert sorted(x.name for x in tujuan.iterdir()) == ["separuh", "summary.json"] and not tujuan.with_name("raw.tmp").exists()
    with pytest.raises(SystemExit, match="sudah lengkap"):
        p.run("quality", perintah)


def test_suara_disamakan_sebelum_dataset_jadi(pod):
    p = pod.buat()
    p.c["dataset"] = {"match_voice_level": True}
    p.run("quality", ["python", "/opt/recipe/scripts/make_dataset.py", "--output", "/state/id/dataset/raw"])
    dibuat, disamakan = pod.panggilan()
    assert disamakan["argv"][0].endswith("runpod/samakan_keras.py") and disamakan["argv"][1].endswith("dataset/raw.tmp")
    assert (p.h / "dataset" / "raw").exists()


def test_kegagalan_menghentikan_tahap(pod):
    p = pod.buat()
    (pod.akar / "env/quality/bin/python").write_text("#!/bin/sh\nexit 3\n")
    with pytest.raises(SystemExit, match="failed: dataset"):
        p.stage("dataset")
    assert not p.marker("dataset").exists() and p.jsonl(p.h / "waktu.jsonl")[-1]["hasil"] == "gagal"


def test_baris_terpotong(pod):
    p = pod.buat()
    folder = p.h / "corpus/P1/shard-0"
    folder.mkdir(parents=True)
    utuh = '{"id": "a"}\n{"id": "b"}\n'
    for isi in (utuh + '{"id": "c', utuh + '{"id": "c\n', utuh, ""):
        (folder / "clips.jsonl").write_text(isi)
        sys.modules["penjalan"].rapikan_jsonl(folder / "clips.jsonl")
        assert (folder / "clips.jsonl").read_text() == (utuh if isi else "")


def test_latihan_tanpa_checkpoint_dipindah(pod, monkeypatch):
    p = pod.buat()
    suara = p.rh / "voice"
    suara.mkdir(parents=True)
    (suara / "metrics.jsonl").write_text('{"step": 10}\n')
    monkeypatch.setattr(sys.modules["penjalan"].resep.Recipe, "train", lambda self: None)
    p.train()
    assert not suara.exists() and list(p.rh.glob("voice.batal-*/metrics.jsonl"))
    suara.mkdir()
    (suara / "last.pt").write_text("x")
    p.train()
    assert (suara / "last.pt").exists()


def test_dibunuh_lalu_dijalankan_lagi(pod):
    """SIGKILL on the runner takes its job along, and a second runner is refused while the first one lives."""
    kode = ("import sys; sys.path.insert(0, sys.argv[1]); import penjalan\n"
            "asli = penjalan.variabel_layanan\n"
            "penjalan.variabel_layanan = lambda: {k: (e, {**v, 'HOME': sys.argv[3], 'LAMBAT': '60'}) for k, (e, v) in asli().items()}\n"
            "p = penjalan.Penjalan(sys.argv[2]); p.run('quality', ['python', 'x', '--output', '/state/id/lama'])")
    jalan = [sys.executable, "-c", kode, str(AKAR / "runpod"), str(pod.config_path), str(pod.akar / "home")]
    pertama = subprocess.Popen(jalan)
    while not pod.panggilan():
        time.sleep(0.05)
    kedua = subprocess.run(jalan, capture_output=True, text=True, timeout=30)
    assert kedua.returncode != 0 and "masih berjalan" in kedua.stderr
    pertama.kill()
    pertama.wait()
    anak = pod.panggilan()[0]["pid"]
    for _ in range(100):
        if not Path(f"/proc/{anak}").exists() or Path(f"/proc/{anak}/stat").read_text().split(")")[1].split()[0] == "Z":
            break
        time.sleep(0.05)
    else:
        pytest.fail("pekerjaan masih hidup setelah penjalannya dibunuh")
    assert pod.buat()


@pytest.mark.parametrize("skrip,tanda", [("teacher_voxcpm.py", "Warm up VoxCPMModel..."), ("voice_design.py", '{"id": "hangat-s11-0", "seconds": 3.1}')])
def test_guru_memuat_bergiliran(pod, skrip, tanda):
    p = pod.buat()
    (pod.akar / "env/teacher/bin/python").write_text(
        f"#!/bin/sh\necho mulai $(date +%s%N) >> {pod.akar}/urutan\nsleep 1\necho '{tanda}'\n"
        f"echo termuat $(date +%s%N) >> {pod.akar}/urutan\nsleep 2\n")
    awal = time.monotonic()
    p.wait(*[p.start("teacher", ["python", f"/opt/recipe/scripts/{skrip}"], "0", f"render-{n}") for n in range(3)])
    urutan = [x.split()[0] for x in (pod.akar / "urutan").read_text().splitlines()]
    assert urutan == ["mulai", "termuat"] * 3           # never two loading at once
    assert time.monotonic() - awal < 8                  # but they do run side by side (one after another would take 9 s)


def test_guru_yang_mati_tidak_menahan_giliran(pod):
    p = pod.buat()
    (pod.akar / "env/teacher/bin/python").write_text("#!/bin/sh\nexit 1\n")
    awal = time.monotonic()
    with pytest.raises(SystemExit, match="failed: a, b"):
        p.wait(*[p.start("teacher", ["python", "/opt/recipe/scripts/teacher_voxcpm.py"], "0", n) for n in "ab"])
    assert time.monotonic() - awal < 5


def test_aliran_dibatasi_ram(pod, monkeypatch):
    p = pod.buat()
    modul = sys.modules["penjalan"]
    p.gpu_info, p.c["teacher"]["streams_per_gpu"] = [("0", 32), ("1", 32)], 4
    for ram, harap in ((None, 8), (200, 8), (30, 4), (15, 2), (3, 1)):
        monkeypatch.setattr(modul, "ram_gb", lambda ram=ram: ram)
        assert len(p.streams()) == harap
    monkeypatch.setattr(modul, "ram_gb", lambda: 15)
    assert p.streams() == [("0", 0), ("1", 0)]          # one on each GPU before a second on either


def test_kehabisan_ram_disebut(pod, monkeypatch):
    p = pod.buat()
    hitung = iter([4, 8])
    monkeypatch.setattr(sys.modules["penjalan"], "terbunuh_oom", lambda: next(hitung))
    (pod.akar / "env/quality/bin/python").write_text("#!/bin/sh\nkill -9 $$\n")
    with pytest.raises(SystemExit, match="failed: x.*Kehabisan RAM: kernel menghentikan 4 proses"):
        p.run("quality", ["python", "x"], name="x")


def test_mematikan_pod_dengan_runpodctl_lama_dan_baru(pod, monkeypatch, capsys):
    pod.buat()
    modul, bin_ = sys.modules["penjalan"], pod.akar / "bin"
    bin_.mkdir()
    monkeypatch.setenv("PATH", f"{bin_}:/usr/bin:/bin")
    modul.matikan_pod()
    assert "bukan Pod" in capsys.readouterr().out
    monkeypatch.setenv("RUNPOD_POD_ID", "p1")
    monkeypatch.delenv("RUNPOD_API_KEY", raising=False)
    modul.matikan_pod()
    assert "POD MASIH BERJALAN DAN BERBIAYA" in capsys.readouterr().out
    for lama in ("stop pod", "pod stop"):
        (bin_ / "runpodctl").write_text(f'#!/bin/sh\n[ "$1 $2" = "{lama}" ] && [ "$3" = p1 ]\n')
        (bin_ / "runpodctl").chmod(0o755)
        modul.matikan_pod()
        assert f"permintaan berhenti diterima (runpodctl {lama})" in capsys.readouterr().out


def test_vokoder_membaca_dari_disk_lokal(pod, monkeypatch, capsys):
    p = pod.buat()
    modul, fitur, pasangan = sys.modules["penjalan"], p.h / "align/features", p.h / "runs/main/pairs"
    for folder in (fitur / "train", pasangan):
        folder.mkdir(parents=True)
    for i in range(3):
        (fitur / f"train/{i}.pt").write_bytes(b"f" * (i + 1))
        (pasangan / f"{i}.pt").write_bytes(b"p" * (i + 1))
    (fitur / "train.jsonl").write_text("".join(json.dumps({"id": i, "speaker": "P1", "path": f"train/{i}.pt"}) + "\n" for i in range(3)))
    (pasangan / "pairs.jsonl").write_text("".join(json.dumps({"id": i, "path": str(fitur / f"train/{i}.pt"), "pair": str(pasangan / f"{i}.pt")}) + "\n" for i in range(3)))
    perintah = ["python", "/opt/recipe/scripts/tv.py", "-m", "tiny_voca.train_vocoder", "--manifests", f"{fitur}/train.jsonl", "--validation",
                f"{fitur}/train.jsonl", "--pairs", f"{pasangan}/pairs.jsonl", "--output", f"{p.rv}/vocoder-base", "--steps", 10]
    baru = p.sesuaikan("engine", perintah)
    assert baru[:5] == perintah[:5] and baru[10:] == ["--output", f"{p.rv}/vocoder-base", "--steps", "10"]
    lokal = pod.akar / "lokal"
    for daftar, kunci in ((baru[5], ["path"]), (baru[7], ["path"]), (baru[9], ["path", "pair"])):
        for i, b in enumerate(p.jsonl(Path(daftar))):
            for k in kunci:
                assert Path(b[k]).is_relative_to(lokal) and Path(b[k]).read_bytes() == (b"f" if k == "path" else b"p") * (i + 1)
    assert "3 dari 3 berkas" in capsys.readouterr().out
    (lokal / str(fitur / "train/1.pt")[1:]).write_bytes(b"")           # a copy that was cut short is made again, the rest is kept
    p.sesuaikan("engine", perintah)
    assert "1 dari 3 berkas" in capsys.readouterr().out
    monkeypatch.setattr(modul, "SISA_DISK", 1e18)
    (lokal / str(fitur / "train/1.pt")[1:]).unlink()
    assert p.sesuaikan("engine", perintah)[5] == f"{fitur}/train.jsonl" and "dibaca langsung dari volume" in capsys.readouterr().out


def test_kata_hilang_atau_berulang(pod):
    pod.buat()
    f = sys.modules["penjalan"].hilang_atau_berulang
    assert f("dia pergi ke pasar", "dia pergi pasar") == ["ke > (tidak ada)"]
    assert f("dia pergi ke pasar", "dia pergi pergi ke pasar") == ["(tidak ada) > pergi"]
    assert f("di antara rumah dan pasar", "diantara rumah dan pasar") == [] == f("bebek itu enak", "bebeg itu enak")


def test_vokal_menyisihkan_dan_mengembalikan(pod):
    """Clips that contradict the lexicon leave the training list, and come back when the lexicon is fixed. Test sentences stay."""
    p = pod.buat()
    data, h = p.h / "dataset" / "raw", p.h / "vokal"
    data.mkdir(parents=True)
    h.mkdir()
    a, b = p.voices[:2]
    isi = {"train": [(a, "t1"), (a, "t2"), (b, "t1")], "validation": [(b, "t3")], "test": [(a, "t4")]}
    for s, klip in isi.items():
        (data / f"{s}.jsonl").write_text("".join(json.dumps({"id": f"{v}-{t}", "voice_id": v, "text_id": t, "split": s, "duration_seconds": 3600}) + "\n" for v, t in klip))
    (data / "preparation.json").write_text("{}")
    p.c["frontend"]["module"] = str(pod.akar / "frontend_id.py")
    Path(p.frontend()).write_text("leksikon baru")
    (h / "bukti.jsonl").write_text("lama\n")

    def isi_sekarang():
        return {s: [json.loads(x)["id"] for x in (data / f"{s}.jsonl").read_text().splitlines()] for s in ("train", "validation", "test", "dibuang")}
    (h / "klip.tsv").write_text(f"{a}-t2\tsetelah\n{b}-t3\tmemang\n")
    p.stage("vokal")
    assert isi_sekarang() == {"train": [f"{a}-t1", f"{b}-t1"], "validation": [], "test": [f"{a}-t4"], "dibuang": [f"{a}-t2", f"{b}-t3"]}
    assert json.loads((data / "preparation.json").read_text())["vowel_check"]["hours_left"] == {v: 1.0 if v in (a, b) else 0 for v in p.voices}
    ukur, laporan = pod.panggilan()
    assert ukur["env"]["CUDA_VISIBLE_DEVICES"] == "0" and ukur["argv"][ukur["argv"].index("--klip") + 1] == "/state/id/dataset/raw/train.jsonl"
    assert not (h / "bukti.jsonl").exists()                   # it was measured with another lexicon
    (h / "bukti.jsonl").write_text("baru\n")
    (h / "klip.tsv").write_text("")
    p.vokal()
    assert isi_sekarang() == {"train": [f"{a}-t1", f"{a}-t2", f"{b}-t1"], "validation": [f"{b}-t3"], "test": [f"{a}-t4"], "dibuang": []}
    assert (h / "bukti.jsonl").exists()


def test_overfit_menolak_data_yang_tidak_bisa_dihafal(pod):
    p = pod.buat()
    dengar = p.h / "overfit" / "dengar"
    dengar.mkdir(parents=True)
    (p.h / "overfit" / "selesai").touch()
    (dengar / "report.json").write_text(json.dumps({"samples": [{"id": "a", "text": "halo", "generated": "g.wav", "reference": "r.wav"}]}))

    def nilai(model):
        (p.h / "overfit" / "asr.json").write_text(json.dumps({"groups": {"model": {"cer": model}, "guru": {"cer": 0.0}}}))
    nilai(0.5)
    with pytest.raises(SystemExit, match="menghafal"):
        p.stage("overfit")
    nilai(0.05)
    p.stage("overfit")
    skor = [c for c in pod.panggilan() if "/opt/recipe/scripts/whisper_score.py" in c["argv"]][-1]["argv"]
    assert "model=/state/id/overfit/dengar/generated.jsonl" in skor


def test_sulit_per_kategori(pod):
    korpus = pod.rumah.parents[1] / "inputs" / "korpus.jsonl"
    baris = [{"id": f"s{i}", "text": "x", "source": "s", "license": "l", "split": "sulit", "category": k} for i, k in enumerate(("angka", "kata-e"))]
    korpus.write_text("".join(json.dumps(b) + "\n" for b in baris))
    p = pod.buat()
    p.reference = lambda vid: {"audio": "a.wav", "text": "t"}
    p.c["eval"]["probes"] = "/state/id/texts/sulit.jsonl"
    for vid in p.voices:
        (p.rh / "eval" / vid / "model-probes").mkdir(parents=True)
    hasil = lambda c1, c2: {"clips": 2, "rows": [{"id": "s0", "reference": "a" * 10, "hypothesis": "a" * 10, "cer": c1},
                                               {"id": "s1", "reference": "a" * 30, "hypothesis": "a" * 30, "cer": c2}]}
    (p.rh / "eval" / "asr.json").write_text(json.dumps({"groups": {}}))
    (p.rh / "eval" / "asr-sulit.json").write_text(json.dumps({"groups": {"P1 guru": hasil(0, 0), "P1 model": hasil(0.2, 0.1)}}))
    p.stage("sulit")
    assert "| P1 model | 12.5% | 20.0% | 10.0% |" in (p.rh / "eval" / "sulit.md").read_text()
    guru = [c["argv"] for c in pod.panggilan() if any(x.endswith("teacher_voxcpm.py") for x in c["argv"])]
    assert [g[g.index("--set") + 1] for g in guru] == ["/state/id/texts/sulit.jsonl"] * len(p.voices)


def test_export_dua_varian(pod):
    p = pod.buat()
    ekspor = p.rh / "export"
    for path in (ekspor / "x", p.rh / "voice" / "inference.pt", p.rh / "vocoder" / "vocoder.pt", p.h / "profile.json"):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{}")
    p.stage("export")
    perintah = [c["argv"] for c in pod.panggilan()]
    vokoder = {a[a.index("--output") + 1]: "--vocoder" in a for a in perintah if "tiny_voca.export" in a}
    assert vokoder == {"/state/id/runs/main/export/model.onnx": True, "/state/id/runs/main/export/bawaan/model.onnx": False}
    assert perintah[-1][-2:] == ["/state/id/runs/main/export", "/state/id/runs/main/export/bawaan"]


def test_masukan_latihan_utama_ada_di_repo():
    """Whoever clones this repository can start the full run: corpus and voice samples are here, unchanged."""
    akar, awalan = Path(__file__).resolve().parents[1], "/workspace/tiny-voca-id/"
    c = json.loads((akar / "config/utama.json").read_text())
    korpus = akar / c["texts"]["corpus"].removeprefix(awalan)
    assert hashlib.sha256(korpus.read_bytes()).hexdigest() == c["texts"]["sha256"]
    for v in c["voices"]:
        assert v["reference"]["audio"].startswith(awalan) and (akar / v["reference"]["audio"].removeprefix(awalan)).stat().st_size > 1e5
