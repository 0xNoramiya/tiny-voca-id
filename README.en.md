# tiny-voca-id

A small, open Indonesian voice for everyone. [Bahasa Indonesia](README.md)

tiny-voca-id turns text into speech on your own device, without internet and without a graphics card. The model has about 4.5 million parameters and four voices: a woman, a man, a girl and a boy. All voices are invented and none imitates a real person. The model, the training data, the pronunciation rules and the training recipe are open.

**Status: preview.** Native speakers have not rated its naturalness yet. [Help rate it](https://kudaliar-tiny-voca-id.static.hf.space/dengar/) (in Indonesian), about five minutes, no sign-up.

- [Try it in the browser](https://kudaliar-tiny-voca-id.static.hf.space/)
- [Model](https://huggingface.co/kudaliar/tiny-voca-id)
- [Dataset](https://huggingface.co/datasets/kudaliar/tiny-voca-id)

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

The first use downloads the model (14.6 MB) and checks its SHA-256. After that it works offline. The package also turns off the usage reports that ONNX Runtime sends to Microsoft. If your program imports `onnxruntime` first, set `ORT_DISABLE_TELEMETRY=1` yourself. `oleh` picks the voice: `perempuan` (woman), `laki-laki` (man), `anak perempuan` (girl) or `anak laki-laki` (boy). `kecepatan=1.2` speaks faster. `suara.ucap(...)` returns a numpy array. `Suara(ringan=True)` uses the smaller and faster version.

## Heard a wrong word?

Select it on the demo page and press **Laporkan pengucapan**. To fix it yourself, add one line to `lexicon/kata.tsv`. See [KONTRIBUSI.md](KONTRIBUSI.md) (in Indonesian).

For your own use, teach it directly:

```python
suara.depan.ajari("Wereng", "wéréng")     # é as in enak, ê (schwa) as in besar
```

## How it works

1. **The text front end** turns `Rp12.500` into "dua belas ribu lima ratus rupiah" and every word into phones. Python and JavaScript share one data file of rules. See [docs/bunyi.md](docs/bunyi.md) (in Indonesian).
2. **The model** turns phones into durations, pitch and 24 kHz audio. The architecture is [tiny-voca](https://github.com/n4ze3m/tiny-voca), trained from scratch.
3. **The training data** is computer-made: 19,463 clips (17.3 hours) read by the teacher model VoxCPM2 in invented voices, then filtered with Whisper and a phone aligner.

Retraining on RunPod costs about $24. The steps are in [docs/runpod.md](docs/runpod.md).

## Measurements

Measured on 26 December 2026. "Vocoder" is the standard version. "Built-in" is the light one, with tiny-voca's own waveform generator.

| | Teacher | Vocoder | Built-in |
|---|---|---|---|
| Characters Whisper heard wrong, 480 test clips | 0.27% | 0.28% | 0.29% |
| Words Whisper heard wrong, same clips | 1.8% | 2.0% | 2.0% |
| Characters wrong on difficult sentences, 800 clips | see note | 0.7% | 0.7% |
| 16-bit file size | | 14.6 MB | 9.8 MB |
| Speed on a laptop (Ryzen 5 6600H) | | 33 times real time | 72 times |
| Speed in the browser, same laptop | | 5 times | 12 times |
| Memory on the laptop | | 150 MB | 125 MB |

The difficult sentences hold numbers, money, times, abbreviations, names, words with e, and mixed English. The teacher read the raw text and our model got processed text, so the teacher's 6.9% is not comparable. The teacher's test clips had also passed the Whisper filter, which makes its numbers slightly too good.

The built-in version is smaller and faster, but its man's voice gets a much lower automatic score (UTMOS 2.5 against 3.4). For the other three voices the two are nearly equal. UTMOS was not made for Indonesian, so we use it only to compare our own versions.

An int8 file (9.2 MB) is available too. One listener heard no difference in 8 sentences, but the built-in version is almost as small and faster.

**Not measured:** naturalness as judged by native speakers, speed on phones, and Safari. One listener, the owner of this project, compared 30 sentences without knowing which was the teacher and heard no clear difference.

## Limitations

- Words missing from the lexicon are guessed. Of 3,023 words hidden on purpose, 76% came out fully right. Names of people and places and foreign words go wrong most often.
- One speaker checked the e (é or ê) in the 500 most common words. Most other readings were written with AI help and then compared with the teacher's audio.
- Homographs such as *apel* are guessed from the three words around them, so they can be wrong.
- Accent and rhythm follow the teacher model. There are no regional accents and no control over emotion.
- The boy's voice is slightly higher than the girl's.

## Use it responsibly

- Say that the voice is computer-made when you share it.
- Do not make it the only channel for medicine doses or emergency instructions. It can misread numbers and drug names.
- Do not use it to deceive people or to pose as someone else.

## Thanks

This project stands on [tiny-voca](https://github.com/n4ze3m/tiny-voca) by Muhammed Nazeem (architecture), [tiny-voca-any-language](https://github.com/go-wombat/tiny-voca-any-language) by go-wombat (recipe), [tiny-voca-it](https://github.com/carbogninalberto/tiny-voca-it) by carbogninalberto (training engine), [VoxCPM2](https://huggingface.co/openbmb/VoxCPM2) by OpenBMB (teacher voice), [Vocos](https://github.com/gemelo-ai/vocos), Whisper, and the people who gave sentences to [Common Voice](https://commonvoice.mozilla.org/id) and [Tatoeba](https://tatoeba.org). The full list is in [docs/licences.md](docs/licences.md).

## Licence

Code, lexicon and model weights: Apache-2.0. Dataset: CC BY 4.0, with the text of each row under the licence of its source (CC0, CC BY 2.0 FR or CC BY 4.0).
