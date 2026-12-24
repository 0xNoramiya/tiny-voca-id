"""tiny-voca-id front end: Indonesian text to the words that are read, then to phones."""
import json
import re
from pathlib import Path

from .normal import Normal
from .suara import Suara
from .ucap import FONEM, VOKAL_FONEM, Ucap

VERSI = "0.1.0"


def muat(jalur=None):
    """The compiled data (rules plus lexicon) that ``scripts/bangun.py`` writes."""
    jalur = Path(jalur) if jalur else Path(__file__).with_name("data.json")
    return json.loads(jalur.read_text(encoding="utf-8"))


class Frontend:
    def __init__(self, data=None):
        self.data = data or muat()
        self.normal = Normal(self.data)
        self.ucap = Ucap(self.data)

    def normalkan(self, teks):
        return self.normal(teks)

    def kata(self, potongan):
        return self.ucap.kata(potongan)

    def ajari(self, kata, baca):
        """Read `kata` as `baca` from now on, written as in the lexicon: é as in enak, ê as in besar."""
        if not re.fullmatch("[a-dfi-zghéêK.' ]+", baca):
            raise ValueError(f"cara baca {baca!r}: huruf kecil saja, dan setiap e ditulis é (enak) atau ê (besar)")
        u, k = self.ucap, self.ucap._bersih(kata)
        for tabel in (u.homograf, u.huruf):
            tabel.pop(k, None)
        u.akronim.pop(k.upper(), None)
        u.leksikon[k] = baca
        u._cache.clear()
        u._ingat.clear()
