#!/usr/bin/env python3
"""Runs the recipe's stages on a RunPod Pod, where Docker is not available.

    python3 runpod/penjalan.py config/uji.json texts profile design ...
    python3 runpod/penjalan.py config/uji.json all
    python3 runpod/penjalan.py config/uji.json choose P1 hangat-s11-0
    python3 runpod/penjalan.py config/uji.json status

The recipe stays at its pinned commit and is not edited. It starts every job through `Recipe.start()`. This file replaces
that one method: instead of `docker compose run <service>` it starts the Python of the service's own environment with the
variables the container would have. Stages, logs and `.done` markers are the recipe's.

It also closes the gaps that would stop a second start after an interruption:
  * `annotate` gets --resume when its folder already holds a run;
  * `make_dataset` and `trim_edges`, which refuse a folder that is not empty, write to <folder>.tmp and rename it at the end;
  * a training folder without a checkpoint is moved aside, because the engine refuses it;
  * a half-written last line in a clip list is cut off;
  * jobs die with this process, and a lock keeps two runs of the same project apart.

Whisper's scripts run through bungkus_whisper.py, so both sides of every comparison use our normaliser.
The quality scores run through bungkus_mutu.py, several groups at once with a thread limit.
The `texts` stage copies our frozen corpus instead of downloading and drawing one.
`texts.voices_per_sentence` lets each sentence be read by some of the voices only, so more voices need not cost more.
`texts.extra_long` gives a voice that many of the longest sentences it does not read yet: the cheapest way to add hours after the filters.

Two stages are ours:
  overfit  after align: can the model learn a handful of clips by heart? If not, the data is wrong and training would be wasted
  sulit    after eval: the teacher reads the hard set too, and every system is scored per category
"""
import ctypes
import difflib
import fcntl
import hashlib
import importlib.util
import itertools
import json
import os
import shutil
import signal
import subprocess
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SINI = Path(__file__).resolve().parent
RESEP = Path(os.environ.get("RESEP_DIR", "/opt/recipe"))
MESIN = Path(os.environ.get("MESIN_DIR", "/opt/tiny-voca"))
ENV = Path(os.environ.get("ENV_DIR", "/opt/env"))
VOLUME = Path(os.environ.get("VOLUME_DIR", "/workspace"))
STATE = Path(os.environ.get("STATE_LINK", "/state"))
LOKAL = Path(os.environ.get("LOKAL_DIR", "/root/lokal"))     # the Pod's own disk: fast, and gone when the Pod stops
MODEL = Path(os.environ.get("MODEL_DIR", "/root/model"))     # siapkan.sh copies the teacher and Whisper there
SISA_DISK = 5e9                                              # bytes to leave free there
SKRIP = "/opt/recipe/scripts/"
PATH_SISTEM = "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
BAGIAN = {"latih": "train", "validasi": "validation", "uji": "test"}

spec = importlib.util.spec_from_file_location("resep", RESEP / "recipe.py")
resep = importlib.util.module_from_spec(spec)
spec.loader.exec_module(resep)
resep.STAGES[resep.STAGES.index("align"):resep.STAGES.index("align")] = ["vokal"]
resep.STAGES[resep.STAGES.index("train"):resep.STAGES.index("train")] = ["overfit"]
resep.STAGES[resep.STAGES.index("listen"):resep.STAGES.index("listen")] = ["sulit"]
resep.RUN_STAGES.add("sulit")


def variabel_layanan():
    """The ENV lines of the recipe's Dockerfiles and the environment blocks of its compose.yaml."""
    utas = os.environ.get("OMP_NUM_THREADS", "8")
    pin = json.loads((SINI.parent / "config" / "pin.json").read_text())
    lokal = lambda nama, volume: str(MODEL / nama) if (MODEL / nama).exists() else volume
    guru = {"HOME": "/opt/voxcpm/home", "HF_HOME": "/opt/voxcpm/hf", "HF_HUB_OFFLINE": "1", "NUMBA_CACHE_DIR": "/tmp/numba",
            "VOXCPM_MODEL": pin["guru"]["model"], "VOXCPM_REVISION": pin["guru"]["revision"],
            "VOXCPM_PATH": lokal("VoxCPM2", "/opt/voxcpm/VoxCPM2")}
    return {
        "engine": ("engine", {"HOME": "/tmp/home-engine", "HF_HOME": "/opt/hf", "HF_HUB_OFFLINE": "1", "NUMBA_CACHE_DIR": "/tmp/numba",
                              "OMP_NUM_THREADS": utas, "MKL_NUM_THREADS": utas}),
        "teacher": ("teacher", guru),
        # The container downloads Whisper at first use. Here siapkan.sh fetched the pinned revision, so offline is enough.
        "whisper": ("teacher", {**guru, "HF_HOME": lokal("whisper", "/state/shared/hf"), "HF_HUB_OFFLINE": "1"}),
        "quality": ("quality", {"HOME": "/opt/quality/home", "TORCH_HOME": "/opt/quality/torch", "HF_HOME": "/opt/quality/hf",
                                "NUMBA_CACHE_DIR": "/tmp/numba", "OMP_NUM_THREADS": utas}),
    }


GURU = ("teacher_voxcpm.py", "voice_design.py")
TANDA_TERMUAT = (b"Warm up VoxCPMModel", b'{"id": ')      # printed once the weights are on the GPU, or with the first clip


def ram_gb():
    """The container's own limit; /proc/meminfo shows the whole host."""
    try:
        return int(Path("/sys/fs/cgroup/memory.max").read_text()) / 1e9
    except (OSError, ValueError):
        return None


def terbunuh_oom():
    try:
        return int(Path("/sys/fs/cgroup/memory.events").read_text().split("oom_kill ")[1].split()[0])
    except (OSError, IndexError, ValueError):
        return 0


def ikut_mati():
    """In the child: receive SIGTERM when the parent dies, even if the parent was killed."""
    ctypes.CDLL("libc.so.6", use_errno=True).prctl(1, signal.SIGTERM)


def rapikan_jsonl(path):
    """Cut a half-written last line. Whole lines are kept as they are. True if something was cut."""
    data = path.read_bytes()
    if not data:
        return False
    akhir = len(data)
    if not data.endswith(b"\n"):
        akhir = data.rfind(b"\n") + 1
    else:
        awal = data.rfind(b"\n", 0, len(data) - 1) + 1
        try:
            json.loads(data[awal:])
        except ValueError:
            akhir = awal
    if akhir == len(data):
        return False
    with path.open("r+b") as f:
        f.truncate(akhir)
    return True


def salin_ke_lokal(daftar, tujuan=None):
    """Copies every file named in a training list to the Pod's own disk and returns the path of a list that points there.
    The vocoder opens 32 to 54 small files per step, and the network volume reads those up to a hundred times slower.
    Files already copied are kept. Without enough room the original list is returned and training reads the volume."""
    daftar, tujuan = Path(daftar), Path(tujuan or LOKAL)
    baris = [json.loads(x) for x in daftar.read_text(encoding="utf-8").splitlines() if x.strip()]
    pasangan = {}
    for b in baris:
        for k in ("path", "pair"):
            if k in b:
                asal = (daftar.parent / b[k]).resolve()
                pasangan[asal] = tujuan / asal.relative_to("/")
                b[k] = str(pasangan[asal])

    def ukuran(path):
        try:
            return path.stat().st_size
        except FileNotFoundError:
            return -1
    with ThreadPoolExecutor(32) as kolam:
        besar = dict(zip(pasangan, kolam.map(ukuran, pasangan)))
        kurang = [a for a, ada in zip(pasangan, kolam.map(ukuran, pasangan.values())) if ada != besar[a]]
        tujuan.mkdir(parents=True, exist_ok=True)
        perlu = sum(besar[a] for a in kurang)
        if perlu > shutil.disk_usage(tujuan).free - SISA_DISK:
            resep.log(f"disk Pod tidak muat {perlu / 1e9:.1f} GB lagi: {daftar} dibaca langsung dari volume, lebih lambat")
            return daftar

        def salin(asal):
            hasil = pasangan[asal]
            hasil.parent.mkdir(parents=True, exist_ok=True)
            sementara = hasil.with_name(hasil.name + ".tmp")
            shutil.copyfile(asal, sementara)
            sementara.replace(hasil)
        mulai = time.time()
        list(kolam.map(salin, kurang))
    baru = tujuan / "daftar" / (hashlib.sha256(str(daftar).encode()).hexdigest()[:12] + ".jsonl")
    baru.parent.mkdir(exist_ok=True)
    baru.write_text("".join(json.dumps(b, ensure_ascii=False) + "\n" for b in baris), encoding="utf-8")
    resep.log(f"{daftar}: {len(kurang)} dari {len(pasangan)} berkas ({perlu / 1e9:.2f} GB) disalin ke disk Pod dalam {time.time() - mulai:.0f} detik")
    return baru


def hilang_atau_berulang(acuan, terdengar):
    """Places where Whisper heard fewer or more words than the text has. Words only written apart or together do not count."""
    a, b = acuan.split(), terdengar.split()
    hasil = []
    for jenis, i, j, k, l in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        kiri, kanan = "".join(a[i:j]), "".join(b[k:l])
        if jenis != "equal" and j - i != l - k and difflib.SequenceMatcher(None, kiri, kanan, autojunk=False).ratio() < 0.7:
            hasil.append(f"{' '.join(a[i:j]) or '(tidak ada)'} > {' '.join(b[k:l]) or '(tidak ada)'}")
    return hasil


class Penjalan(resep.Recipe):
    def __init__(self, config_path, baca_saja=False):
        asal = json.loads(Path(config_path).read_text(encoding="utf-8"))
        self.proyek = asal["proyek"]
        rumah = VOLUME / "state" / self.proyek
        rumah.mkdir(parents=True, exist_ok=True)
        (VOLUME / "shared").mkdir(exist_ok=True)
        if not (rumah / "shared").exists():
            (rumah / "shared").symlink_to(VOLUME / "shared")     # model cache, common to every project
        self.kunci = (rumah / "kunci").open("a")
        if not baca_saja:
            try:
                fcntl.flock(self.kunci, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise SystemExit(f"proyek {self.proyek} masih berjalan (atau anak prosesnya belum berhenti)")
        if STATE.is_symlink() or not STATE.exists():
            sementara = STATE.with_name(STATE.name + ".baru")
            sementara.unlink(missing_ok=True)
            sementara.symlink_to(rumah)
            sementara.replace(STATE)
        elif STATE.resolve() != rumah.resolve():
            raise SystemExit(f"{STATE} bukan tautan; tidak saya ubah")
        os.environ["STATE_ROOT"] = str(STATE)
        os.environ.setdefault("INPUTS_ROOT", str(VOLUME / "inputs"))
        os.environ.setdefault("WORKERS", str(min(32, int(os.environ.get("RUNPOD_CPU_COUNT") or os.cpu_count() or 8))))   # os.cpu_count() is the whole host's
        self.layanan = variabel_layanan()
        self.anak = []
        self.memuat = None
        super().__init__(config_path)
        if self.c["extras"].get("neural_vocoder") is None:
            raise SystemExit("tulis extras.neural_vocoder di config: bawaan resep tidak konsisten")
        if baca_saja:
            return
        for sinyal in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            signal.signal(sinyal, self.berhenti)
        for pola in ("**/clips.jsonl", "**/candidates.jsonl", "**/asr*.jsonl", "**/pairs.jsonl"):
            for path in self.h.glob(pola):
                if rapikan_jsonl(path):
                    resep.log(f"memotong baris yang belum selesai di {path}")

    def berhenti(self, sinyal, _):
        for proses in self.anak:
            if proses.poll() is None:
                try:
                    os.killpg(proses.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
        raise SystemExit(f"dihentikan oleh sinyal {sinyal}")

    # ------------------------------------------------------------------------------------------------ the one replaced method
    def sesuaikan(self, service, command):
        """The command as we run it, after the fixes listed at the top."""
        command = [str(x) for x in command]
        if service == "whisper":
            return ["python", str(SINI / "bungkus_whisper.py"), *command[1:]]
        if SKRIP + "quality.py" in command:
            return ["python", str(SINI / "bungkus_mutu.py"), *command[1:]]
        if any(x == "tiny_voca.train_vocoder" or x.endswith("train_vocoder_smooth.py") for x in command):
            bendera = None
            for i, x in enumerate(command):
                if x.startswith("--"):
                    bendera = x
                elif bendera in ("--manifests", "--validation", "--pairs"):
                    command[i] = str(salin_ke_lokal(x))
            return command
        if "tiny_voca.annotate" in command:
            keluar = self.host(command[command.index("--output") + 1])
            if (keluar / "annotations.json").exists():
                command.append("--resume")
        if any(x in (SKRIP + "make_dataset.py", SKRIP + "trim_edges.py") for x in command):
            i = command.index("--output") + 1
            tujuan = self.host(command[i])
            if tujuan.exists() and any(tujuan.iterdir()):
                raise SystemExit(f"{tujuan} sudah lengkap. Pindahkan dulu kalau memang mau dibuat ulang")
            sementara = command[i] + ".tmp"
            command[i] = sementara
            sama = SKRIP + "make_dataset.py" in command and self.c.get("dataset", {}).get("match_voice_level")
            return ["sh", "-c", 'rm -rf "$1" && t="$1" && d="$2" && k="$3" && shift 3 && "$@" && { [ -z "$k" ] || python "$k" "$t"; } '
                                '&& { [ ! -d "$d" ] || rmdir "$d"; } && mv "$t" "$d"',
                    "atomik", str(self.host(sementara)), str(tujuan), str(SINI / "samakan_keras.py") if sama else "", *command]
        return command

    def start(self, service, command, gpu=None, name="job", env=None):
        lingkungan, variabel = self.layanan[service]
        penuh = {"PATH": f"{ENV / lingkungan / 'bin'}:{PATH_SISTEM}", "LANG": "C.UTF-8", "PYTHONUNBUFFERED": "1", **variabel,
                 "CUDA_VISIBLE_DEVICES": "" if gpu is None else str(gpu), "TVID_FRONTEND": str(self.frontend())}
        if service == "engine" and (self.h / "profile.json").exists():
            penuh["TV_PROFILE"] = f"{self.v}/profile.json"
        penuh.update({k: str(v) for k, v in (env or {}).items()})
        Path(penuh["HOME"]).mkdir(parents=True, exist_ok=True)
        command = self.sesuaikan(service, command)
        guru = any(x.endswith(GURU) for x in command)
        if guru:
            self.tunggu_giliran()
        with (self.h / "logs" / f"{name}.log").open("a", encoding="utf-8") as catatan:
            catatan.write(f"\n== {resep.now()} {service} gpu={gpu} {' '.join(command)}\n")
            catatan.flush()
            awal = catatan.tell()
            # The lock is inherited on purpose: a job that outlives this process keeps the project locked.
            proses = subprocess.Popen(command, stdout=catatan, stderr=subprocess.STDOUT, env=penuh, cwd=STATE, start_new_session=True,
                                      preexec_fn=ikut_mati, pass_fds=(self.kunci.fileno(),))
        self.anak.append(proses)
        if guru:
            self.memuat = (proses, Path(catatan.name), awal)
        return proses, name

    def tunggu_giliran(self, batas=300):
        """Loading the teacher needs far more memory than running it, so the next one starts once the last has loaded."""
        if self.memuat is None:
            return
        proses, path, awal = self.memuat
        akhir = time.monotonic() + batas
        while proses.poll() is None and time.monotonic() < akhir:
            with path.open("rb") as f:
                f.seek(awal)
                catatan = f.read()
                if any(tanda in catatan for tanda in TANDA_TERMUAT):
                    return
            time.sleep(0.5)

    def streams(self):
        """The recipe counts GPU memory only. A Pod can have little RAM next to a large GPU."""
        slot = super().streams()
        ram = ram_gb()
        muat = max(1, int(ram // self.c["teacher"].get("gb_ram_per_stream", 7))) if ram else len(slot)
        if muat < len(slot):
            resep.log(f"RAM {ram:.0f} GB: {muat} aliran guru, bukan {len(slot)}")
            slot = sorted(slot, key=lambda s: s[1])[:muat]       # spread over the GPUs first
        return slot

    def wait(self, *jobs):
        sebelum = terbunuh_oom()
        try:
            super().wait(*jobs)
        except SystemExit as galat:
            n = terbunuh_oom() - sebelum
            raise SystemExit(f"{galat}. Kehabisan RAM: kernel menghentikan {n} proses") if n else galat

    # ------------------------------------------------------------------------------------------------ stages of our own
    def frontend(self):
        return self.c["frontend"]["module"]

    def texts(self):
        """Our frozen corpus, with its own splits. The recipe would drop every sentence that has digits."""
        k = self.c["texts"]
        asal = Path(k["corpus"])
        jumlah = hashlib.sha256(asal.read_bytes()).hexdigest()
        if jumlah != k["sha256"]:
            raise SystemExit(f"{asal}: sha256 {jumlah}, padahal config menulis {k['sha256']}")
        baris = self.jsonl(asal)
        lain = {b["split"] for b in baris} - {*BAGIAN, "sulit"}
        if lain:
            raise SystemExit(f"bagian tidak dikenal: {lain}")
        tujuan = self.h / "texts"
        tujuan.mkdir(exist_ok=True)
        tulis = lambda nama, isi: (tujuan / nama).write_text(
            "".join(json.dumps({x: b[x] for x in ("id", "text", "source", "license")}, ensure_ascii=False) + "\n" for b in isi), encoding="utf-8")
        tulis("texts.jsonl", [b for b in baris if b["split"] != "sulit"])
        tulis("sulit.jsonl", [b for b in baris if b["split"] == "sulit"])     # the hard set is never rendered for training
        pisah = {BAGIAN[s]: [b["id"] for b in baris if b["split"] == s] for s in ("validasi", "uji")}
        (tujuan / "splits.json").write_text(json.dumps(pisah, indent=1))
        ringkas = {"kept": sum(b["split"] != "sulit" for b in baris), "corpus_sha256": jumlah, "hard": sum(b["split"] == "sulit" for b in baris),
                   **{s: len(v) for s, v in pisah.items()}}
        (tujuan / "summary.json").write_text(json.dumps(ringkas))
        resep.log(f"texts: {ringkas}")

    def bagian_suara(self, voice_id):
        """The training sentences one voice reads, plus every held-out one. With `texts.voices_per_sentence` below the number of
        voices, each combination of voices takes its turn, over sentences sorted by length, so all voices get equal shares.
        `texts.extra_long` adds to these."""
        semua = self.jsonl(self.h / "texts" / "texts.jsonl")
        n = self.c["texts"].get("voices_per_sentence", len(self.voices))
        kelompok = list(itertools.combinations(self.voices, n))
        ditahan = {i for ids in json.loads((self.h / "texts" / "splits.json").read_text()).values() for i in ids}
        latih = sorted((b for b in semua if b["id"] not in ditahan), key=lambda b: (len(b["text"].split()), b["id"]))
        milik = {b["id"] for i, b in enumerate(latih) if voice_id in kelompok[i % len(kelompok)]} | ditahan
        lain = sorted((b for b in latih if b["id"] not in milik), key=lambda b: (-len(b["text"]), b["id"]))
        milik |= {b["id"] for b in lain[:self.c["texts"].get("extra_long", {}).get(voice_id, 0)]}
        return [b for b in semua if b["id"] in milik]

    def teacher_job(self, sentences, output, voice_id, gpu, name, extra=()):
        if str(sentences) == f"{self.v}/texts/texts.jsonl":
            sentences = f"{self.v}/texts/suara-{voice_id}.jsonl"
            self.host(sentences).write_text("".join(json.dumps(b, ensure_ascii=False) + "\n" for b in self.bagian_suara(voice_id)), encoding="utf-8")
        return super().teacher_job(sentences, output, voice_id, gpu, name, extra)

    def train(self):
        """The engine refuses a folder that is not empty unless it can resume, so a run stopped before its first checkpoint
        would never start again."""
        folder = self.rh / "voice"
        if folder.exists() and any(folder.iterdir()) and not (folder / "last.pt").exists():
            baru = folder.with_name(f"voice.batal-{time.strftime('%Y%m%dT%H%M%S', time.gmtime())}")
            folder.rename(baru)
            resep.log(f"train: belum ada checkpoint, folder lama dipindah ke {baru}")
        (folder / "STOP").unlink(missing_ok=True)
        super().train()

    def vokal(self):
        """Compares the e of every clip with the lexicon. vokal/kata.tsv lists the words the teacher keeps reading the other way: fix those
        in lexicon/, rerun `profile`, then this stage. Clips that still contradict their labels move to dataset/raw/dibuang.jsonl. The test
        sentences stay as they are."""
        data, h, alat = self.h / "dataset" / "raw", self.h / "vokal", str(SINI.parent / "scripts" / "periksa_e.py")
        h.mkdir(exist_ok=True)
        sidik = hashlib.sha256(Path(self.frontend()).read_bytes()).hexdigest()
        if not (h / "leksikon.sha256").exists() or (h / "leksikon.sha256").read_text() != sidik:
            (h / "bukti.jsonl").unlink(missing_ok=True)
            (h / "leksikon.sha256").write_text(sidik)
        sisih, bagian = data / "dibuang.jsonl", ("train", "validation")

        def tulis(path, baris):
            sementara = path.with_name(path.name + ".tmp")
            sementara.write_text("".join(json.dumps(b, ensure_ascii=False) + "\n" for b in baris), encoding="utf-8")
            sementara.replace(path)
        semua = {b["id"]: b for p in (sisih, *(data / f"{s}.jsonl" for s in bagian)) if p.exists() for b in self.jsonl(p)}
        semua = sorted(semua.values(), key=lambda b: (self.voices.index(b["voice_id"]), b["text_id"]))
        for s in bagian:
            tulis(data / f"{s}.jsonl", [b for b in semua if b["split"] == s])
        self.tv([alat, "ukur", "--klip", *(f"{self.v}/dataset/raw/{s}.jsonl" for s in bagian), "--keluar", f"{self.v}/vokal/bukti.jsonl"],
                self.need_gpu("vokal")[0], "vokal")
        self.run("engine", ["python", alat, "laporan", f"{self.v}/vokal/bukti.jsonl", "--keluar", f"{self.v}/vokal/kata.tsv",
                            "--buang", f"{self.v}/vokal/klip.tsv"], name="vokal")
        buang = {x.split("\t")[0] for x in (h / "klip.tsv").read_text(encoding="utf-8").splitlines()}
        tulis(sisih, [b for b in semua if b["id"] in buang])
        for s in bagian:
            tulis(data / f"{s}.jsonl", [b for b in semua if b["split"] == s and b["id"] not in buang])
        jam = {v: round(sum(b["duration_seconds"] for b in semua if b["voice_id"] == v and b["id"] not in buang) / 3600, 2) for v in self.voices}
        persiapan = json.loads((data / "preparation.json").read_text(encoding="utf-8"))
        persiapan["vowel_check"] = {"dropped": len(buang), "of": len(semua), "hours_left": jam, "frontend_sha256": sidik}
        (data / "preparation.json").write_text(json.dumps(persiapan, indent=2, ensure_ascii=False), encoding="utf-8")
        resep.log(f"vokal: {len(buang)} dari {len(semua)} klip disisihkan. Sisa jam: {jam}, jumlah {sum(jam.values()):.2f}")

    def overfit(self):
        o = {"clips": 16, "steps": 3000, "max_cer": 0.2, **self.c["train"].get("overfit", {})}
        anotasi, v, h = f"{self.v}/align/annotations", f"{self.v}/overfit", self.h / "overfit"
        gpu = self.need_gpu("overfit")[0]
        if not (h / "selesai").exists():
            shutil.rmtree(h, ignore_errors=True)
            self.tv(["-m", "tiny_voca.train", "--train", f"{anotasi}/train.jsonl", "--validation", f"{anotasi}/validation.jsonl",
                     "--config", f"{self.v}/config.json", "--output", f"{v}/voice", "--device", "cuda", "--steps", o["steps"], "--subset", o["clips"],
                     "--gan-start", o["steps"] + 1, "--teacher-hold", o["steps"] // 3, "--teacher-ramp", o["steps"] // 3, "--teacher-final", 0,
                     "--save-every", o["steps"], "--max-seconds", "inf"], gpu, "overfit")
            (h / "selesai").touch()
        self.tv(["-m", "tiny_voca.evaluate", "--checkpoint", f"{v}/voice/inference.pt", "--annotations", anotasi, "--output", f"{v}/dengar",
                 "--tag", "overfit", "--splits", "train", "--train-subset", o["clips"], "--per-voice", o["clips"], "--novel", 0, "--no-asr",
                 "--device", "cuda"], gpu, "overfit")
        contoh = json.loads((h / "dengar" / "report.json").read_text(encoding="utf-8"))["samples"]
        for jenis in ("generated", "reference"):
            (h / "dengar" / f"{jenis}.jsonl").write_text("".join(json.dumps(
                {"id": c["id"], "text": c["text"], "audio": f"audio/{c[jenis]}"}, ensure_ascii=False) + "\n" for c in contoh), encoding="utf-8")
        self.run("whisper", ["python", f"{SKRIP}whisper_score.py", "--out", f"{v}/asr.json", *self.whisper_args(),
                             "--group", f"model={v}/dengar/generated.jsonl", "--group", f"guru={v}/dengar/reference.jsonl"], gpu, "overfit")
        nilai = json.loads((h / "asr.json").read_text(encoding="utf-8"))["groups"]
        resep.log(f"overfit: {len(contoh)} klip, CER model {nilai['model']['cer']:.1%}, guru {nilai['guru']['cer']:.1%}")
        if nilai["model"]["cer"] > o["max_cer"]:
            raise SystemExit(f"model tidak bisa menghafal {len(contoh)} klip (batas CER {o['max_cer']:.0%}). Periksa data sebelum melatih")

    def sulit(self):
        """The recipe's eval has already spoken the hard set with the model. Here the teacher reads it as well, unfiltered, and
        Whisper scores everyone per category. Also lists the clips in which a word seems to be missing or repeated."""
        soal, gpu = self.c["eval"]["probes"], self.need_gpu("sulit")[0]
        for vid in self.voices:
            if not (self.h / "corpus-sulit" / vid / "render.json").exists():
                self.wait(self.teacher_job(soal, f"{self.v}/corpus-sulit/{vid}", vid, gpu, f"sulit-{vid}", ["--subtype", "PCM_16"]))
        sistem = [s for s in ("model", "baseline") if (self.rh / "eval" / self.voices[0] / f"{s}-probes").exists()]
        kelompok = [f"{vid} guru={self.v}/corpus-sulit/{vid}/render.json:wav" for vid in self.voices]
        kelompok += [f"{vid} {s}={self.rv}/eval/{vid}/{s}-probes/render.json:wav" for vid in self.voices for s in sistem]
        self.run("whisper", ["python", f"{SKRIP}whisper_score.py", "--out", f"{self.rv}/eval/asr-sulit.json", *self.whisper_args(),
                             *(x for k in kelompok for x in ("--group", k))], gpu, "sulit")
        nilai = json.loads((self.rh / "eval" / "asr-sulit.json").read_text(encoding="utf-8"))["groups"]
        jenis = {b["id"]: b["category"] for b in self.jsonl(self.c["texts"]["corpus"]) if b["split"] == "sulit"}
        kategori = sorted(set(jenis.values()))
        laporan = [f"| suara, sistem | semua | {' | '.join(kategori)} |", "|---" * (len(kategori) + 2) + "|"]

        def cer(baris):
            salah = sum(b["cer"] * max(1, len(b["reference"])) for b in baris)
            return f"{salah / max(1, sum(len(b['reference']) for b in baris)):.1%}"
        for nama, isi in nilai.items():
            laporan.append(f"| {nama} | {cer(isi['rows'])} | " + " | ".join(cer([b for b in isi["rows"] if jenis[b["id"]] == k]) for k in kategori) + " |")
        laporan += ["", "Kata yang mungkin hilang atau berulang (acuan > terdengar), perlu didengarkan:", ""]
        for berkas in ("asr.json", "asr-sulit.json"):
            for nama, isi in json.loads((self.rh / "eval" / berkas).read_text(encoding="utf-8"))["groups"].items():
                temuan = [(b["id"], t) for b in isi["rows"] if (t := hilang_atau_berulang(b["reference"], b["hypothesis"]))]
                laporan.append(f"- {berkas} {nama}: {len(temuan)} dari {isi['clips']} klip")
                laporan += [f"  - {i}: {'; '.join(t)}" for i, t in temuan]
        (self.rh / "eval" / "sulit.md").write_text("\n".join(laporan) + "\n", encoding="utf-8")
        print("\n".join(laporan), flush=True)

    def export(self):
        """Besides the recipe's files: the same model with tiny-voca's built-in waveform generator, in bawaan/, and of both a file with
        the weights stored in 16 bits. That one is half the size and computes in 32 bits, so it sounds the same."""
        super().export()
        folder = [f"{self.rv}/export"]
        if self.extras["neural_vocoder"]:
            folder.append(f"{self.rv}/export/bawaan")
            (self.rh / "export" / "bawaan").mkdir(exist_ok=True)
            self.tv(["-m", "tiny_voca.export", "--checkpoint", f"{self.rv}/voice/inference.pt", "--output", f"{folder[1]}/model.onnx"], None, "export")
        self.run("engine", ["python", "-c", "import sys; sys.path.insert(0, sys.argv[1]); import onnx; from quantize_onnx import fp16_weights\n"
                            "for d in sys.argv[2:]: onnx.save(fp16_weights(onnx.load(d + '/model.onnx')), d + '/model-fp16.onnx')",
                            f"{MESIN}/scripts", *folder], None, "export")

    def stage(self, name):
        sudah = self.marker(name).exists()
        mulai = time.time()
        hasil = "gagal"
        try:
            super().stage(name)
            hasil = "selesai"
        finally:
            if not sudah:
                with (self.h / "waktu.jsonl").open("a") as f:
                    f.write(json.dumps({"tahap": name, "run": self.run_name, "mulai": round(mulai), "detik": round(time.time() - mulai, 1),
                                        "hasil": hasil}) + "\n")


def matikan_pod():
    """Stop this Pod. Everything worth keeping is on the network volume. RunPod images carry runpodctl 1.x (`stop pod`),
    newer ones turned the words around, and the API is the last resort. A stop that works kills this process too."""
    pod, kunci = os.environ.get("RUNPOD_POD_ID"), os.environ.get("RUNPOD_API_KEY")
    if not pod:
        return resep.log("ini bukan Pod RunPod, tidak ada yang dimatikan")
    resep.log(f"mematikan Pod {pod}")
    galat = []
    for perintah in (["runpodctl", "stop", "pod", pod], ["runpodctl", "pod", "stop", pod]):
        try:
            hasil = subprocess.run(perintah, capture_output=True, text=True, timeout=60)
        except (OSError, subprocess.TimeoutExpired) as g:
            galat.append(type(g).__name__)
            continue
        if hasil.returncode == 0:
            return resep.log(f"permintaan berhenti diterima ({' '.join(perintah[:3])})")
        galat.append(f"{' '.join(perintah[:3])}: kode {hasil.returncode}")
    if kunci:
        permintaan = urllib.request.Request(f"https://api.runpod.io/v2/pods/{pod}/action", method="POST", data=b'{"action": "stop"}',
                                            headers={"Authorization": f"Bearer {kunci}", "Content-Type": "application/json", "User-Agent": "tiny-voca-id"})
        try:
            with urllib.request.urlopen(permintaan, timeout=60):
                return resep.log("permintaan berhenti diterima (API)")
        except OSError as g:
            galat.append(f"API: {g}")
    resep.log(f"POD MASIH BERJALAN DAN BERBIAYA. Matikan dengan runpod/down. Yang dicoba: {'; '.join(galat)}")


def main():
    argumen = [a for a in sys.argv[1:] if a != "--matikan"]
    if len(argumen) < 2:
        raise SystemExit(__doc__)
    if argumen[1] == "status":
        return Penjalan(argumen[0], baca_saja=True).status()
    tahap = resep.STAGES if argumen[1:] == ["all"] else argumen[1:]
    asing = [t for t in tahap if t not in resep.STAGES]
    if argumen[1] != "choose" and asing:
        raise SystemExit(f"tahap tidak dikenal: {asing}. Pilihan: {' '.join(resep.STAGES)}")
    p = Penjalan(argumen[0])      # fails here when another run holds the lock, before anything could switch the Pod off
    if argumen[1] == "choose":
        return p.choose(argumen[2], argumen[3])
    try:
        for nama in tahap:
            p.stage(nama)
        resep.log("semua tahap yang diminta selesai")
    finally:
        if "--matikan" in sys.argv:
            matikan_pod()


if __name__ == "__main__":
    main()
