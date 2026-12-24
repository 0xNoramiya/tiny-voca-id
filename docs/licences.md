# Lisensi dan sumber

Diperiksa 24 Desember 2026. Tabel ini memuat semua yang kami pakai atau rencanakan. Sumber baru tidak boleh dipakai sebelum masuk tabel ini. [English below](#english).

## Keluaran proyek ini

| Bagian | Lisensi | Catatan |
|---|---|---|
| Kode, leksikon, bobot model | Apache-2.0 | Leksikon ditulis sendiri, tidak disalin dari kamus |
| Dataset audio dan metadata | CC BY 4.0 | Teks tiap baris mempertahankan lisensi sumbernya, dicatat per baris. Audio diberi label sintetis |

## Teks

| Sumber | Lisensi | Status | Kewajiban |
|---|---|---|---|
| [Common Voice, `server/data/id`](https://github.com/common-voice/common-voice/tree/fd631f449fd48e6aa502b9068154c8c27d74fc4c/server/data/id) @ `fd631f4` | CC0 1.0 menurut README dan `server/data/LICENSE` | Dipakai | Tidak ada. Kami tetap menyebut sumbernya |
| [Tatoeba](https://tatoeba.org) bahasa Indonesia | CC BY 2.0 FR | Dipakai, versi 19 Desember 2026 | Atribusi: nama kontributor dan tautan kalimat, per baris dataset |
| Kalimat buatan sendiri, ditulis untuk proyek ini oleh Claude (asisten AI) | CC BY 4.0 | Dipakai, di `korpus/tulis` dan `korpus/sulit.tsv` | Tidak ada |

**Tumpang tindih.** 4.228 dari 6.222 kalimat unik Common Voice Indonesia (68%) sama persis dengan kalimat Tatoeba setelah huruf besar dan tanda baca diabaikan. Dua sumber itu memberi lisensi berbeda untuk kalimat yang sama, dan kami tidak tahu siapa menyalin dari siapa. Kami memakai syarat yang lebih ketat: kalimat yang sama dianggap CC BY 2.0 FR dan diberi atribusi Tatoeba.

## Model dan kode

| Sumber | Lisensi | Dipakai untuk | Kewajiban |
|---|---|---|---|
| [n4ze3m/tiny-voca](https://github.com/n4ze3m/tiny-voca) @ `f553349` | Apache-2.0 | Arsitektur asli | Sertakan lisensi, sebut sumber, tandai perubahan |
| [go-wombat/tiny-voca-any-language](https://github.com/go-wombat/tiny-voca-any-language) @ `2ee1d94` | Apache-2.0 | Resep pelatihan | Sama |
| [carbogninalberto/tiny-voca-it](https://github.com/carbogninalberto/tiny-voca-it) @ `3af29ad` | Apache-2.0 | Mesin pelatihan multibahasa | Sama |
| [openbmb/VoxCPM2](https://huggingface.co/openbmb/VoxCPM2) @ `7936080` | Apache-2.0 | Suara guru | Lihat catatan di bawah |
| [openai/whisper-large-v3](https://huggingface.co/openai/whisper-large-v3) @ `06f233f` | Apache-2.0 (kode Whisper: MIT) | Menyaring audio, menghitung CER | Tidak ikut dirilis |
| [facebook/wav2vec2-lv-60-espeak-cv-ft](https://huggingface.co/facebook/wav2vec2-lv-60-espeak-cv-ft) @ `ae45363` | Apache-2.0 | Penyelarasan fonem | Tidak ikut dirilis |
| [Vocos](https://github.com/gemelo-ai/vocos) @ `0feb3fd` | MIT | Guru untuk vokoder saraf | Sertakan pemberitahuan bila kodenya ikut dirilis |
| [SpeechMOS (UTMOS22)](https://github.com/tarepan/SpeechMOS) v1.2.0 | MIT | Angka relatif | Tidak ikut dirilis |
| [DNSMOS](https://github.com/microsoft/DNS-Challenge) | CC BY 4.0 | Angka relatif | Sebut sumber. Tidak ikut dirilis |
| [panphon](https://github.com/dmort27/panphon) | MIT | Ciri fonem saat membuat profil | Tidak ikut dirilis |
| [ONNX Runtime](https://github.com/microsoft/onnxruntime) | MIT | Menjalankan model | Sertakan pemberitahuan di demo |
| [Plus Jakarta Sans](https://github.com/tokotype/PlusJakartaSans) | OFL-1.1 | Huruf di halaman demo | Sertakan lisensi di demo |
| [num2words](https://github.com/savoirfairelinux/num2words) | LGPL-2.1 | Terpasang di lingkungan resep, tidak dipakai normalisasi kami | Tidak ikut dirilis |
| [eSpeak NG](https://github.com/espeak-ng/espeak-ng) | GPL-3.0 | Pembanding saat pengembangan. Mesin latih memanggil `espeak-ng --version` untuk catatan | Tidak boleh ada di paket model atau demo |

**Melatih model lain dari keluaran VoxCPM2.** Kartu model menyatakan Apache-2.0 dan bebas dipakai untuk tujuan komersial. Kami tidak menemukan larangan melatih model lain dari keluarannya. Kartu itu melarang peniruan identitas, penipuan, dan disinformasi, serta meminta konten buatan AI diberi label. Karena itu suara kami rekaan dan semua audio dilabeli sintetis.

## Tidak dipakai

| Sumber | Alasan |
|---|---|
| KBBI daring | Syaratnya tidak jelas mengizinkan pengambilan dan penerbitan ulang |
| Wiktionary | CC BY-SA. Berbagi serupa tidak cocok dengan leksikon Apache-2.0 |
| Kamus dan korpus lain tanpa lisensi jelas | Aturan proyek: tidak jelas berarti tidak dipakai |

---

# English

Checked 2026-12-24. Nothing may be used before it is listed here.

- **Our output:** code, lexicon and weights are Apache-2.0. The dataset is CC BY 4.0, with the text of each row keeping the licence of its source, recorded per row. Audio is labelled synthetic. The lexicon is written by us and not copied from a dictionary.
- **Text:** About 2,000 sentences were written for this project by Claude, an AI assistant, and are CC BY 4.0. Common Voice Indonesian at `fd631f4` is CC0 1.0. Tatoeba Indonesian is CC BY 2.0 FR and needs per-sentence attribution. Of 6,222 distinct Common Voice sentences, 4,228 (68%) are the same as a Tatoeba sentence once case and punctuation are ignored. We do not know who copied whom, so those rows follow the stricter terms and credit Tatoeba.
- **Models and code:** tiny-voca, the recipe, the engine, VoxCPM2, Whisper large-v3 and the aligner are Apache-2.0. Vocos, SpeechMOS, panphon and ONNX Runtime are MIT. Plus Jakarta Sans, the demo typeface, is OFL-1.1. DNSMOS is CC BY 4.0. num2words is LGPL-2.1 and not used by our normaliser. eSpeak NG is GPL-3.0, used only during development, and must never be in the model package or the demo.
- **Training on VoxCPM2 output:** the model card says Apache-2.0 and free for commercial use. We found no clause against training another model on its output. It forbids impersonation, fraud and disinformation and asks that AI-generated content be labelled. Our voices are invented and labelled.
- **Not used:** KBBI online (terms do not clearly allow reuse), Wiktionary (share-alike), and any source without a clear licence.
