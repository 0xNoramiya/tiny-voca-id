![A street food stall sign that says tiny-voca-id. A catfish says "lélé", a duck says "bébék".](.github/banner.jpg)

# tiny-voca-id

[![Tests](https://github.com/0xNoramiya/tiny-voca-id/actions/workflows/tes.yml/badge.svg)](https://github.com/0xNoramiya/tiny-voca-id/actions/workflows/tes.yml)
[![Model](https://img.shields.io/badge/Hugging_Face-model-ffd023)](https://huggingface.co/kudaliar/tiny-voca-id)
[![Dataset](https://img.shields.io/badge/Hugging_Face-dataset-ffd023)](https://huggingface.co/datasets/kudaliar/tiny-voca-id)
[![Licence](https://img.shields.io/badge/licence-Apache--2.0-0a4bd1)](LICENSE)

[Baca dalam bahasa Indonesia](README.md)

A small, open Indonesian voice. You write, and your laptop or browser reads it aloud, without internet and without a graphics card. The model is 7.1 MB with 4.5 million parameters. It has four voices: a woman, a man, a girl and a boy. All of them are invented, and none copies a real person.

**[Try it in the browser](https://kudaliar-tiny-voca-id.static.hf.space/)**

## Quick start

Needs Python 3.10 or newer.

```bash
pip install git+https://github.com/0xNoramiya/tiny-voca-id
```

```python
from tiny_voca_id import Suara

suara = Suara()
suara.simpan("Selamat pagi, apa kabar?", "halo.wav", oleh="perempuan")
```

The first use downloads the model and checks its SHA-256. After that it needs no internet.

| To get | Write |
|---|---|
| Another voice | `oleh="laki-laki"` (man), `"anak perempuan"` (girl) or `"anak laki-laki"` (boy) |
| Faster or slower speech | `kecepatan=1.2`, from 0.5 to 2 |
| A numpy array instead of a file | `suara.ucap("Halo")` |
| The model that is smaller and twice as fast | `Suara(ringan=True)` |
| Your own reading of a word | `suara.depan.ajari("Teteh", "tétéh")` |

ONNX Runtime normally sends usage reports to Microsoft. This package turns them off, unless your program imports `onnxruntime` first. In that case, set `ORT_DISABLE_TELEMETRY=1` yourself.

## Why a catfish and a duck?

*Pecel lele*, fried catfish with chilli sauce, is written with the same letter e four times but read *pêcêl lélé*, with two different sounds. Indonesian spelling does not show the difference, so somebody has to write it down. The lexicon here holds 3,946 readings, next to rules that turn `Rp12.500` into "dua belas ribu lima ratus rupiah" and `08.15` into "delapan lewat lima belas".

Heard a wrong word? Select it on the demo page and press **Laporkan pengucapan**. The fix is one line in `lexicon/kata.tsv`, and the model does not need retraining. [KONTRIBUSI.md](KONTRIBUSI.md#english) explains how.

## Model and training data

The architecture is [tiny-voca](https://github.com/n4ze3m/tiny-voca), trained from scratch on 19,463 clips (17.3 hours). All of those clips are computer-made: VoxCPM2 read the sentences, then Whisper and a phone aligner threw out the bad ones.

Training took 32.5 hours on one rented GPU and cost about $24. The scripts and settings are kept in [this repository's history](https://github.com/0xNoramiya/tiny-voca-id/tree/9a87a229115ce13e796abe49d5ce7091a849cda4/runpod).

## Measurements

Measured on 26 and 27 December 2026. "Light" is `Suara(ringan=True)`, "teacher" is VoxCPM2.

| | Teacher | Standard | Light |
|---|---|---|---|
| Characters Whisper heard wrong, 480 test clips | 0.27% | 0.28% | 0.29% |
| Words Whisper heard wrong, same clips | 1.8% | 2.0% | 2.0% |
| Characters wrong on difficult sentences, 800 clips | | 0.7% | 0.7% |
| File size | | 7.1 MB | 4.5 MB |
| Speed on a laptop (Ryzen 5 6600H) | | 32 times real time | 71 times |
| Speed in the browser, same laptop | | 5 times | 12 times |
| Memory on the laptop | | 150 MB | 115 MB |

The difficult sentences hold numbers, money, times, abbreviations, names and mixed English. The teacher has no score in that row because it read the raw text, while our model got processed text. The teacher's numbers in the first two rows are slightly too good, since its test clips had already passed the Whisper filter.

The first three rows were measured with 16-bit files (14.6 MB and 9.8 MB). The downloads are now the same models with their weights stored in 4 and 8 bits. On 120 clips, Whisper misheard 1.4% of the standard version's words (1.3% with the 16-bit file), and the UTMOS was the same. The light version was tested with the 220 sentences below. Whisper misheard 5.3% of its words on difficult sentences and 2.1% on news (5.1% and 2.3% with the 16-bit file), and the UTMOS fell from 2.79 to 2.78.

In the light version the man's voice sounds worse to an automatic judge (UTMOS 2.5, against 3.4 for the standard version). The other three voices are nearly equal. UTMOS was not made for Indonesian, so take its numbers as a rough guess.

Not measured: ratings by native speakers, speed on phones, and Safari. If you speak Indonesian and have five minutes, [help us rate the voices](https://kudaliar-tiny-voca-id.static.hf.space/dengar/). No sign-up.

### Comparison with other engines

Measured on 26 and 27 December 2026 with the same 220 sentences and the same laptop for every engine. We ran the test ourselves, and we make one of the engines. The scripts, versions, raw scores and confidence intervals are in the [Indonesian Tiny TTS Benchmark](https://github.com/0xNoramiya/indonesian-tiny-tts-benchmark), so that anyone can repeat it.

| Engine | Size | Words wrong, difficult | Words wrong, news | UTMOS | Phonemes unlike human | Speed, 1 thread | Memory | Voices |
|---|---|---|---|---|---|---|---|---|
| tiny-voca-id | 7.1 MB | 5.0% | 2.4% | 2.95 | 36% | 17 times | 174 MB | 4 |
| tiny-voca-id light | 4.5 MB | 5.3% | 2.1% | 2.78 | 35% | 34 times | 131 MB | 4 |
| [Tutur](https://huggingface.co/sansaks/tutur) | 8.0 MB | 94% | 88% | 1.26 | 65% | 39 times | 86 MB | 1 |
| [Piper](https://huggingface.co/rhasspy/piper-voices) `news_tts` | 63.2 MB | 8.7% | 3.3% | 2.57 | 36% | 8 times | 558 MB | 1 |
| [ArboTTS](https://github.com/ARBO-TEAM/arboTTS) Nano | 9.0 MB | 14.1% | 7.1% | 3.36 | 39% | 7 times | 297 MB | 1 |
| ArboTTS Nina v3 | 63.5 MB | 6.9% | 4.2% | 3.66 | 39% | 8 times | 502 MB | 1 |
| ArboTTS MCU | 1.6 MB | 24.1% | 15.4% | 1.42 | 50% | 5 times | not comparable | 1 |

- Words wrong are words that Whisper large-v3 heard differently. Our training data was filtered with Whisper, so we may have a slight advantage. Compared sentence by sentence, our standard version is about 2 points ahead of Nina. On news sentences, the gap to Piper is too small to be sure.
- UTMOS is a machine's guess of how natural a voice sounds, trained on other languages. By that guess Nina and Nano sound more natural than our voices. Ratings by people are not measured yet.
- Phonemes are compared with two people reading the same sentence. Those two differ from each other by about 38%, so values from 35 to 39% cannot be ranked.
- Tutur was run as its instructions say. The three samples on its model page get a UTMOS of 1.26 to 1.30, with 58 to 92% of words wrong.
- ArboTTS MCU is made for microcontrollers. Its own program cannot run because files it needs were not published, so we used the sanoTTS C code, without ArboTTS's hum filter. The real voice may sound better.
- Memory includes Python and its libraries. For ArboTTS MCU we could only measure the C program that makes the sound, 13 MB without the text processing, so it does not compare with the others. Speed and memory were measured the same way for every engine, so they differ slightly from the table above.

The sentences come from [ARBO-TTS-Bench-ID](https://github.com/ARBO-TEAM/arbo-tts-bench-id) (120, with many numbers and English terms) and [FLEURS](https://huggingface.co/datasets/google/fleurs) (100, without numbers).

## Limitations

- Words missing from the lexicon are guessed. Of 3,023 words hidden on purpose, 76% came out right. Names of people and places and foreign words go wrong most often.
- Only one speaker has checked the e sounds, and only in the 500 most common words. Most other readings were written with AI help and then compared with the teacher's audio.
- *Apel* can mean an apple or a roll call. The program guesses from the three words on either side and is sometimes wrong.
- Accent and rhythm follow the teacher model. There are no regional accents and no control over emotion.
- The boy's voice is slightly higher than the girl's.

## Use it responsibly

Say that the voice is computer-made when you share it. Do not use it to deceive people or to pose as someone else. Do not make it the only channel for medicine doses or emergency instructions either, because it can misread numbers and drug names.

## Thanks

This project stands on [tiny-voca](https://github.com/n4ze3m/tiny-voca) by Muhammed Nazeem, the [training recipe](https://github.com/go-wombat/tiny-voca-any-language) by go-wombat, the [multilingual engine](https://github.com/carbogninalberto/tiny-voca-it) by carbogninalberto, and [VoxCPM2](https://huggingface.co/openbmb/VoxCPM2) by OpenBMB. People at [Common Voice](https://commonvoice.mozilla.org/id) and [Tatoeba](https://tatoeba.org) gave the sentences. The full list is in [NOTICE](NOTICE).

## Licence

Code, lexicon and model weights are Apache-2.0. The dataset is CC BY 4.0, and the text of each row keeps the licence of its source.
