# tiny-voca-id

A small, open Indonesian voice for everyone. [Bahasa Indonesia](README.md)

tiny-voca-id will be a text-to-speech model of about 4.5 million parameters that runs offline, on a laptop or in the browser. The dataset, the pronunciation rules and the training recipe are open.

**Status: early.** There is no usable model yet. What exists is a text corpus (10,200 sentences, in `korpus/`) and the text front end: it turns written Indonesian into the words a reader says, and then into sounds.

## Try the front end

Needs Python 3.10 or later and no extra packages.

```bash
python scripts/bangun.py
cd frontend/python
python -c "from tiny_voca_id import Frontend; print(Frontend().normalkan('Rapat pukul 08.15, biaya Rp12.500'))"
```

## Fix a mispronounced word

Add one line to `lexicon/kata.tsv`: the word, a TAB, its reading. Write é for the e in *enak* and ê for the e in *besar*. See [docs/bunyi.md](docs/bunyi.md).

## Tests

`uv run --no-project --with pytest python -m pytest tests`. Run `bangun.py` first. The Python and JavaScript comparison needs Node, and the RunPod tests need the [original recipe](https://github.com/go-wombat/tiny-voca-any-language) in the folder named by `RESEP_DIR`.

## Current limits

- No audio yet, and no voice quality numbers.
- One reviewer checked the "e" in the 500 most frequent words and corrected none. Most other readings were written with the help of AI and have not been checked by a native speaker.
- Homographs are decided from three words on each side and can be wrong.
- Foreign words and names outside the lexicon are often wrong.

## Thanks

Built on [tiny-voca](https://github.com/n4ze3m/tiny-voca) (architecture), [tiny-voca-any-language](https://github.com/go-wombat/tiny-voca-any-language) (recipe), [tiny-voca-it](https://github.com/carbogninalberto/tiny-voca-it) (training engine), VoxCPM2 by OpenBMB, and the people who contributed sentences to Common Voice and Tatoeba. Full list: [docs/licences.md](docs/licences.md).

## Licence

Code, lexicon and weights: Apache-2.0. Sentences in `korpus/` keep the licence of their source (CC0, CC BY 2.0 FR or CC BY 4.0), recorded on every row.
