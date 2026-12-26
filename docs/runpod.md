# Running the recipe on RunPod

RunPod Pods cannot run Docker or Compose, so the recipe's containers become Python environments on one Pod. The recipe stays at its pinned commit and is not edited.

## Commands

Set `RUNPOD_API_KEY` in your environment first. Nothing here prints or stores it.

| Command | Does |
|---|---|
| `runpod/up` | Reads the live price and stock, shows the cost, asks, then creates the volume and the Pod and prepares them. If the GPU is out of stock it keeps trying for `--tunggu` minutes (15) |
| `runpod/run config/uji.json all` | Copies this repository to the Pod and starts the stages there, detached. A finished stage is skipped |
| `runpod/status` | Finished stages, clips and steps per hour, and everything on the account that costs money |
| `runpod/down` | Copies results back to `state/hasil`, then deletes the Pod. The volume stays |
| `runpod/down --hapus-volume` | Also deletes the volume, after a second question |

`runpod/run ... --matikan` stops the Pod when the stages end, also when one fails.

**Three things keep a forgotten Pod from costing money:** RunPod stops it at the `stopAt` time given at creation (`--hours`), `--matikan` stops it when the work ends, and `runpod/status` lists what is still billing. The network volume bills until you delete it.

## How it hooks in

`recipe.py` starts every job through one method, `Recipe.start(service, command, gpu, name, env)`. `runpod/penjalan.py` subclasses `Recipe` and replaces that method. It starts the service's own Python with the variables its container would have.

| Service | Environment | Main pins |
|---|---|---|
| engine | `engine` | torch 2.8.0 cu128, transformers 4.57.1, numpy 2.3.5 |
| teacher | `teacher` | torch 2.8.0 cu128, voxcpm 2.0.3, transformers 5.24.1 |
| whisper | `teacher`, with its own model cache | same |
| quality | `quality` | torch 2.8.0 CPU, torchmetrics 1.9.0 |

The recipe's Dockerfiles pin only the main packages. `runpod/env/*.lock` pins every package with its hash.

`/state`, `/inputs`, `/opt/hf`, `/opt/voxcpm` and `/opt/quality` are links to the network volume, so all paths match the containers. Each project has its own state folder on the volume, and `/state` points to the one that is running.

## Storage

| Where | What | Lost when |
|---|---|---|
| Network volume, `/workspace` | State, audio, features, checkpoints, models, packed environments | You delete it |
| Pod disk | Unpacked environments, the two pinned repositories, a copy of the features while the vocoder trains | The Pod stops |

`runpod/siapkan.sh` prepares a new Pod. The first time it builds the environments and downloads the models. After that it only unpacks them.

## What the runner fixes

| Gap in the recipe | Fix |
|---|---|
| `annotate` is started without `--resume`, so a second start fails | Added when its folder already holds a run |
| `make_dataset` and `trim_edges` refuse a folder that is not empty | They write to `<folder>.tmp`, renamed when complete |
| Training refuses a folder without a checkpoint | The folder is moved aside |
| A clip list can end in half a line after a crash | The half line is cut off at the next start |
| Jobs could outlive the runner and write twice | They stop with it, and a lock allows one runner per project |
| `texts` drops sentences with digits and draws its own test set | Our stage copies the frozen corpus and checks its sha256 |
| Whisper is scored with num2words | `runpod/bungkus_whisper.py` uses our normaliser on both sides |
| `quality.py` scores one clip at a time and starts a thread for every core of the host | `runpod/bungkus_mutu.py` runs several groups at once, two threads each |
| `neural_vocoder` has three different defaults | The runner refuses a config that does not set it |
| The number of teacher processes follows GPU memory only. Four of them loading at once used up a Pod with 30 GB of RAM and the kernel killed them | They load one after another, and RAM limits how many there are |
| The vocoder opens 32 to 54 small files per step, which the network volume reads slowly | The files are copied to the Pod disk first |

`frontend.numbers` is null and `frontend.module` is the single file `frontend/dist/frontend_id.py`. That file also installs our normaliser, because the recipe calls a custom front end only after splitting at punctuation.

## Stages we added

| Stage | Runs before | Does |
|---|---|---|
| `vokal` | `align` | Checks whether the teacher says the e that the lexicon says. `vokal/kata.tsv` lists the words to fix, and clips that contradict their labels leave the training list. After a lexicon fix, remove the `profile` and `vokal` markers in `/state/id/.done` and run both again |
| `overfit` | `train` | Trains on 16 clips first and stops if the model cannot learn them by heart |
| `sulit` | `listen` | Lets the teacher read the hard sentences too, scores both per category, and lists clips with missing or repeated words |

## Settings we added

| Setting | Does |
|---|---|
| `texts.voices_per_sentence` | Each training sentence is read by this many voices instead of all of them |
| `texts.extra_long` | Gives a voice that many of the longest sentences it does not read yet. To add hours later, raise it, move `dataset` and `align` in `/state/id` aside, remove the markers from `render` to `align`, and run those stages again. Clips that exist are kept |
| `dataset.match_voice_level` | One gain per voice, so that all voices are equally loud |
| `train.overfit` | Clips, steps and the highest CER of the `overfit` stage |

Count hours after trimming. Silence at both ends was 4.6% of our audio, and the alignment stage only shows the trimmed total at its very end.

## Measured in the test run, 2026-12-24

One RTX PRO 4500 (32 GB) at $0.72 per hour in EU-RO-1, 50 sentences read by two voices, 600 training steps.

| What | Result |
|---|---|
| Teacher audio, 1 / 2 / 3 / 4 processes | 1,872 / 1,728 / 1,872 / 1,944 clips per hour, clips of 3.39 s on average. One 50 second window each, so differences this small mean nothing. The GPU is at 99% with one process: use one |
| Voice training | 22.7 steps per second, 3.12 once the adversarial loss is on |
| Vocoder training with critics | 5.23 steps per second |
| Whisper large-v3 | 183 clips in 30 seconds, including loading the model |
| First setup on an empty volume | 83 seconds |
| Setup on another machine with a filled volume | 61 seconds after the first SSH login, plus 82 seconds for the image |
| Runner killed during rendering | Resumed. The 15 clips already made were unchanged, byte for byte |
| Runner killed at training step 580 | Resumed from the checkpoint at 500 and finished |
| `stopAt` with a GPU job running | The Pod went off between 55 and 95 seconds after the time given |
| `--matikan` | The Pod stopped by itself |
| Two runners on one project | The second is refused, also on the network volume |
| Small files on the volume | 166 written and 272 read per second. On the Pod disk: 777 and 27,296 |

In the full run, alignment and features took 100 minutes for 20,000 clips, and copying 7.7 GB of features to the Pod disk for the vocoder took 20 seconds. Not measured: other GPU types.

RAM and CPUs differ between Pods of the same GPU type: we saw 30 GB with 8 CPUs, and 62 GB with 32. A stopped Pod can lose its GPU to someone else and then cannot start again, so everything needed to continue is on the volume, never on the Pod.

## What the full run cost

`config/utama.json` on one RTX PRO 4500 at $0.72 per hour, 24 to 26 December 2026: four voices, 5,200 to 5,320 clips per voice, 104,000 voice steps and a separate vocoder with 120,000 steps.

| Stage | Hours |
|---|---|
| Voice candidates and quality gate | 0.2 |
| Teacher audio: 21,100 clips, 19.9 hours of sound, 10 teacher steps | 9.7 |
| Whisper check | 0.8 |
| Data set and vowel check | 0.5 |
| Alignment and features, run twice | 2.9 |
| Overfit test | 0.1 |
| Voice training | 8.6 |
| Vocoder | 7.3 |
| Evaluation, hard set, export | 1.3 |
| Setup, waiting, copying the results | 1.1 |
| **Total** | **32.5, or $23.43** |

Storage and two short test Pods before it added $0.71. A run without our mistakes would save about 2 hours: we aligned twice because the first audio fell short of 17 hours, and the quality scores first ran with far too many threads.

Keep the volume until you are happy with the model, then delete it. It costs about $9 per month.

## Ringkasan dalam bahasa Indonesia

1. Isi saldo RunPod sekitar $30, lalu pasang `RUNPOD_API_KEY` di lingkunganmu. Jangan pernah menaruhnya di berkas proyek.
2. `runpod/up --hours 36` menampilkan harga, bertanya dulu, lalu membuat penyimpanan dan Pod.
3. Coba dulu dengan `runpod/run config/uji.json all`, sekitar satu jam. Kalau lancar, jalankan `runpod/run config/utama.json all --matikan`.
4. `runpod/status` menunjukkan tahap yang selesai dan semua yang masih menagih. Kalau terputus, jalankan perintah yang sama lagi. Tahap yang sudah selesai dilewati.
5. `runpod/down` menyalin hasil ke `state/hasil` dan menghapus Pod. Penyimpanan tetap menagih sampai kamu menjalankan `runpod/down --hapus-volume`.

Sebelum pelatihan panjang, dengarkan dulu contoh dari tahap `gate`. Suara guru yang buruk tidak bisa diperbaiki dengan pelatihan lebih lama.
