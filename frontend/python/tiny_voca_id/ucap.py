"""Grapheme to phoneme: one Indonesian word to phones with stress.

Order: homograph table, lexicon, affix analysis on a lexicon root, then letter rules with a documented guess for
"e". The internal respelling is the one contributors write in ``lexicon/``: é = e, ê = schwa, K = k that stays k,
' = glottal stop, . = two separate vowels. ``+`` marks a suffix boundary. ``frontend/js/ucap.mjs`` mirrors this file.
"""
import re
import unicodedata

VOKAL = "aiueoéê"
_POLOS = str.maketrans("éê", "ee")
_DUA = {"ng": "ŋ", "ny": "ɲ", "sy": "ʃ", "kh": "x"}
_DIFTONG = {"ai": "aɪ", "au": "aʊ", "oi": "oɪ", "éi": "eɪ"}
_SATU = {"a": "a", "i": "i", "u": "u", "o": "o", "é": "e", "ê": "ə", "b": "b", "c": "tʃ", "d": "d", "f": "f", "g": "ɡ", "h": "h",
         "j": "dʒ", "k": "k", "K": "k", "l": "l", "m": "m", "n": "n", "p": "p", "q": "k", "r": "r", "s": "s", "t": "t", "v": "v",
         "w": "w", "y": "j", "z": "z", "'": "ʔ"}
VOKAL_FONEM = frozenset(("a", "i", "u", "o", "e", "ə", "aɪ", "aʊ", "oɪ", "eɪ"))
FONEM = tuple(sorted({*_SATU.values(), *_DUA.values(), *_DIFTONG.values()}))

# prefix spelling, respelling, first letters allowed after it, letter that the prefix swallowed
_NASAL = (("meng", "mêng"), ("peng", "pêng"))
AWALAN = []
for _m, _r in (("me", "mê"), ("pe", "pê")):
    AWALAN += [(_m + "nge", _r + "ngê", "bcdglpstrwh", ""), (_m + "ng", _r + "ng", "aiueoghkx", ""), (_m + "ng", _r + "ng", "aiueo", "k"),
               (_m + "ny", _r + "ny", "aiueo", "s"), (_m + "mper", _r + "mpêr", "", ""), (_m + "m", _r + "m", "bfpv", ""),
               (_m + "m", _r + "m", "aiueo", "p"), (_m + "n", _r + "n", "cdjtsz", ""), (_m + "n", _r + "n", "aiueo", "t"),
               (_m, _r, "lmnrwy" if _m == "me" else "", "")]
AWALAN += [("diper", "dipêr", "", ""), ("keber", "kêbêr", "", ""), ("keter", "kêtêr", "", ""), ("kese", "kêsê", "", ""),
           ("ber", "bêr", "", ""), ("ter", "têr", "", ""), ("per", "pêr", "", ""), ("be", "bê", "r", ""), ("te", "tê", "r", ""),
           ("di", "di", "", ""), ("ke", "kê", "", ""), ("se", "sê", "", ""), ("nge", "ngê", "bcdglpstrwh", ""), ("ng", "ng", "aiueo", ""),
           ("ng", "ng", "aiueo", "k"), ("ny", "ny", "aiueo", "s"), ("ku", "ku", "", ""), ("kau", "kau", "", ""), ("maha", "maha", "", ""),
           ("pasca", "pasca", "", ""), ("antar", "antar", "", ""), ("non", "non", "", ""), ("pra", "pra", "", ""), ("anti", "anti", "", ""),
           ("multi", "multi", "", ""), ("super", "supêr", "", ""), ("sub", "sub", "", ""), ("inter", "intêr", "", ""),
           ("tuna", "tuna", "", ""), ("eks", "éks", "", ""), ("re", "ré", "", ""), ("pel", "pêl", "a", "")]
AKHIRAN = ("kan", "an", "i", "nya", "ku", "mu", "lah", "kah", "pun", "in", "wan", "wati", "isme", "isasi", "tah")
_AKHIR = {"isme": "ismê"}
_JARANG = ("in", "wan", "wati", "isme", "isasi", "tah")
_LAZIM_AWALAN = (("memper", "mêmpêr"), ("diper", "dipêr"), ("diber", "dibêr"), ("keber", "kêbêr"), ("keter", "kêtêr"), ("berke", "bêrkê"),
                 ("pember", "pêmbêr"), ("member", "mêmbêr"), ("meng", "mêng"), ("meny", "mêny"), ("mem", "mêm"), ("men", "mên"), ("me", "mê"), ("peng", "pêng"), ("peny", "pêny"),
                 ("pem", "pêm"), ("pen", "pên"), ("per", "pêr"), ("pe", "pê"), ("ber", "bêr"), ("ter", "têr"), ("ke", "kê"), ("se", "sê"))


class Ucap:
    def __init__(self, data):
        self.leksikon, self.akar, self.homograf = data["leksikon"], set(data["akar"]), data["homograf"]
        self.akronim, self.huruf = data["akronim"], data["huruf_baca"]
        self.fungsi = set(data["aturan"]["fungsi"])
        self._cache, self._ingat = {}, {}

    # --- spelling to respelling ------------------------------------------------------------------------------------
    def _bersih(self, kata):
        """Lower case, only letters a-z, é, ê and apostrophe. è is an e as in 'enak'."""
        out = []
        for c in unicodedata.normalize("NFC", kata.lower()):
            if c in "éê" or "a" <= c <= "z" or c == "'":
                out.append(c)
            elif c == "è":
                out.append("é")
            else:
                out.append("".join(x for x in unicodedata.normalize("NFD", c) if "a" <= x <= "z"))
        return "".join(out).strip("'")

    def _dasar(self, kata):
        """Respelling of a known root, or None."""
        if kata in self.leksikon:
            return self.leksikon[kata]
        if kata in self.homograf:
            return self.homograf[kata][-1][0]
        return self._ejaan(kata) if kata in self.akar else None

    def _ejaan(self, kata, berawalan=False):
        """Letter rules for a spelling without e: vowel pairs are two vowels, except ai, au, oi at the end of a word of two
        or more syllables. Foreign letter groups are simplified."""
        for a, b in (("sch", "s"), ("ph", "f"), ("th", "t"), ("ck", "K"), ("ch", "c"), ("qu", "ku"), ("sh", "sy"), ("ee", "i"), ("oo", "u")):
            kata = kata.replace(a, b)
        inti = re.findall("ai|au|oi|[" + VOKAL + "]", kata)
        out, i = "", 0
        while i < len(kata):
            dua = kata[i:i + 2]
            if dua in ("ai", "au", "oi"):
                akhir = i + 2 == len(kata) and (len(inti) > 1 or berawalan)
                out += dua if akhir else dua[0] + "." + dua[1]
                i += 2
            else:
                out += kata[i]
                i += 1
        return out

    def _imbuhan(self, kata, dalam=0):
        """All (cost, respelling) readings of ``kata`` as affixes around a known root."""
        if (kata, dalam) in self._ingat:
            return self._ingat[kata, dalam]
        self._ingat[kata, dalam] = hasil = []
        dasar = self._dasar(kata)
        if dasar is not None:
            hasil.append((0, dasar))
        if dalam >= 4 or len(kata) < 4:
            return hasil
        for akhiran in AKHIRAN:
            if kata.endswith(akhiran) and len(kata) - len(akhiran) >= 2:
                for biaya, r in self._imbuhan(kata[:-len(akhiran)], dalam + 1):
                    hasil.append((biaya + (20 if akhiran in _JARANG else 10), r + "+" + _AKHIR.get(akhiran, akhiran)))
        for tulis, baca, boleh, luluh in AWALAN:
            if not kata.startswith(tulis) or len(kata) - len(tulis) < 2:
                continue
            sisa = kata[len(tulis):]
            if boleh and sisa[0] not in boleh:
                continue
            for biaya, r in self._imbuhan(luluh + sisa, dalam + 1):
                hasil.append((biaya + (11 if luluh else 10), baca + (r[1:] if luluh else r)))
        return hasil

    def _tebak(self, kata):
        """(respelling, source) of a word whose root is unknown. Documented in docs/bunyi.md."""
        depan = ""
        for tulis, baca in _LAZIM_AWALAN:
            sisa = kata[len(tulis):]
            if kata.startswith(tulis) and len(re.findall("[" + VOKAL + "e]", sisa)) >= 2:
                depan, kata = baca, sisa
                break
        akhir = ""
        for a in ("nya", "kan", "lah", "kah"):
            if kata.endswith(a) and len(re.findall("[" + VOKAL + "e]", kata[:-3])) >= 2:
                kata, akhir = kata[:-3], "+" + a
                break
        polos = kata
        if "e" not in kata:                           # the only e was in a prefix, where it is always a schwa
            return depan + self._ejaan(kata, bool(depan)) + akhir, "imbuhan"
        posisi = [i for i, c in enumerate(kata) if c in VOKAL + "e"]
        out = list(kata)
        for n in range(len(posisi) - 1, -1, -1):
            i = posisi[n]
            if kata[i] != "e":
                continue
            berikut = out[posisi[n + 1]] if n + 1 < len(posisi) else None
            if berikut is None and polos.endswith("isme"):
                out[i] = "ê"
            elif berikut is None:                     # last vowel
                sebelum = kata[posisi[n - 1]] if n else None
                if kata.endswith("er") and len(posisi) > 1 and sebelum != "e":
                    out[i] = "ê"
                else:
                    out[i] = "é"
            elif posisi[n + 1] == i + 1:              # e before another vowel: real, ide
                out[i] = "é"
            elif berikut in "éo" and n + 2 == len(posisi):
                out[i] = "é"                          # bebek, besok: the two vowels agree
            else:
                out[i] = "ê"
        return depan + self._ejaan("".join(out), bool(depan)) + akhir, "tebakan"

    def cara_baca(self, kata, kiri=(), kanan=(), besar=False, akronim=False):
        """(respelling, source) of one word. source: tanda, homograf, leksikon, imbuhan, aturan, tebakan, akronim, huruf."""
        k = self._bersih(kata)
        if not k:
            return "", "kosong"
        if akronim and k.upper() in self.akronim and self.akronim[k.upper()] not in ("eja", "kata"):
            return self.akronim[k.upper()], "akronim"
        if k in self.huruf:
            return self.huruf[k], "huruf"
        if re.search("[éê]", k):
            return self._ejaan(re.sub("e", "ê", k)), "tanda"
        if k in self.homograf:
            for baca, daftar_kiri, daftar_kanan in self.homograf[k]:
                if not daftar_kiri and not daftar_kanan:
                    return baca, "homograf"
                if any(x in daftar_kiri for x in kiri) or any(x in daftar_kanan for x in kanan) or (besar and "^" in daftar_kiri):
                    return baca, "homograf"
        if k in self._cache:
            return self._cache[k]
        self._cache[k] = hasil = self._cari(k)
        return hasil

    def _cari(self, k):
        if k in self.leksikon:
            return self.leksikon[k], "leksikon"
        polos = k.replace("'", "")
        if polos in self.leksikon:
            return self.leksikon[polos], "leksikon"
        # fewest affixes first; on a tie the reading with more schwas, because prefixes carry them (melarikan: lari, not melar)
        bacaan = sorted(self._imbuhan(polos), key=lambda x: (x[0], -x[1].count("ê"), x[1]))
        if bacaan:
            return bacaan[0][1], "imbuhan" if bacaan[0][0] else "leksikon"
        # reduplication written as one word is not split; unknown root
        if "e" in polos:
            return self._tebak(polos)
        return self._ejaan(k), "aturan"

    # --- respelling to phones --------------------------------------------------------------------------------------
    def fonem(self, baca, kata=""):
        """Respelling to [(phone, stress)]."""
        out, i = [], 0
        s = baca
        while i < len(s):
            c, dua = s[i], s[i:i + 2]
            berikut = s[i + 1] if i + 1 < len(s) else ""
            if c in ".+":
                if c == "+" and i and berikut and s[i - 1] + berikut in ("ai", "au", "oi"):
                    i += 1
                    out.append(_SATU[berikut])
                i += 1
                continue
            if dua in _DIFTONG:
                out.append(_DIFTONG[dua])
                i += 2
                continue
            if dua in _DUA:
                out.append(_DUA[dua])
                i += 2
                continue
            if c == "x":
                out += ["k", "s"] if i else ["s"]
            elif c == "n" and berikut in ("k", "K", "g") and berikut:
                out.append("ŋ")
            elif c == "k" and i and s[i - 1] in VOKAL and (berikut == "" or (berikut == "+" and s[i + 2:i + 3] not in tuple(VOKAL))):
                out.append("ʔ")
            elif c in _SATU:
                if not (berikut == c and c not in VOKAL):   # doubled consonants are one sound
                    out.append(_SATU[c])
            i += 1
        rapi = []
        for p in out:
            if rapi and p in VOKAL_FONEM and ((rapi[-1] == "ə") or (rapi[-1] == "a" and p in ("a", "aɪ", "aʊ"))):
                rapi.append("ʔ")
            if rapi and p == rapi[-1] and p not in VOKAL_FONEM:
                continue
            rapi.append(p)
        inti = [j for j, p in enumerate(rapi) if p in VOKAL_FONEM]
        tekanan = -1
        if len(inti) == 1:
            tekanan = -1 if kata in self.fungsi or rapi[inti[0]] == "ə" else inti[0]
        elif inti:
            tekanan = inti[-2] if rapi[inti[-2]] != "ə" else inti[-1]
        return [(p, 1 if j == tekanan else 0) for j, p in enumerate(rapi)]

    def potong(self, teks):
        """Words of a text piece. A hyphen separates words (anak-anak)."""
        return re.findall("[A-Za-zÀ-ÖØ-öø-ÿ']+", teks)

    def jelaskan(self, teks):
        """[(word, respelling, source, phones)] for one text piece without punctuation."""
        kata = [k for k in self.potong(teks) if self._bersih(k)]
        rendah = [self._bersih(k) for k in kata]
        out = []
        for i, k in enumerate(kata):
            baca, sumber = self.cara_baca(k, rendah[max(0, i - 3):i], rendah[i + 1:i + 4], besar=bool(i) and k[0].isupper(),
                                          akronim=len(k) > 1 and k.isupper())
            fonem = [x for bagian in baca.split(" ") for x in [self.fonem(bagian, rendah[i])]]
            out.append((k, baca, sumber, fonem))
        return out

    def kata(self, teks):
        return [f for _, _, _, bagian in self.jelaskan(teks) for f in bagian if f]
