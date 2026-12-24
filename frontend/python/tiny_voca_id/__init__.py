"""tiny-voca-id front end: Indonesian text to the words that are read, then to phones."""
import json
from pathlib import Path

from .normal import Normal
from .ucap import FONEM, VOKAL_FONEM, Ucap

VERSI = "0.1.0"


def muat(jalur=None):
    """The compiled data (rules plus lexicon) that ``scripts/bangun.py`` writes."""
    jalur = Path(jalur) if jalur else Path(__file__).resolve().parents[2] / "dist" / "data.json"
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
