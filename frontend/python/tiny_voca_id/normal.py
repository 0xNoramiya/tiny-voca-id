"""Normaliser: written Indonesian to the words a reader says.

The same function serves teacher text, training tokens, Whisper scoring and inference. Every rule is a pattern
from data (``frontend/data/aturan.json``) or a table from ``lexicon/``; ``frontend/js/normal.mjs`` is the same code
in JavaScript and must return the same string. Patterns use explicit ASCII classes, never \\b, \\w or \\d, because
those differ between the two languages.
"""
import re
import unicodedata

HURUF = "A-Za-zÀ-ÖØ-öø-ÿ"
_KUTIP = {"‘": "'", "’": "'", "‚": "'", "‛": "'", "`": "'", "´": "'", "ʼ": "'", "“": '"', "”": '"', "„": '"', "«": '"', "»": '"',
          "‐": "-", "‑": "-", "‒": "–", "―": "—", "−": "-", "[": "(", "{": "(", "]": ")", "}": ")"}
_PECAHAN = {"½": "1/2", "¼": "1/4", "¾": "3/4", "⅓": "1/3", "⅔": "2/3", "⅕": "1/5", "⅛": "1/8"}
_ROMAWI = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}


def _romawi(teks):
    """Value of a well-formed roman numeral, else 0."""
    if not re.fullmatch(r"C{0,3}(?:XC|XL|L?X{0,3})(?:IX|IV|V?I{0,3})", teks) or not teks:
        return 0
    total = 0
    for i, huruf in enumerate(teks):
        nilai = _ROMAWI[huruf]
        total += -nilai if i + 1 < len(teks) and _ROMAWI[teks[i + 1]] > nilai else nilai
    return total


class Normal:
    def __init__(self, data):
        self.a = a = data["aturan"]
        self.satuan, self.gaul, self.akronim = data["satuan"], data["gaul"], data["akronim"]
        self.dikenal = data["dikenal"]
        esc = lambda items: "|".join(re.sub(r"([.$/°])", r"\\\1", x) for x in sorted(items, key=lambda x: (-len(x), x)))
        self.u = "(?:" + esc(self.satuan) + ")"
        self.uang = "(?:" + esc(a["mata_uang"]) + ")"
        self.singkatan = []
        for kunci, isi, syarat in data["singkatan"]:
            peka = kunci.startswith("=")
            pola = re.sub(r"([.])", r"\\\1", kunci.lstrip("="))
            ekor = {"selalu": "", "nama": "(?= ?[A-Z])", "angka": "(?= ?[0-9])"}[syarat]
            if not pola.endswith("\\."):
                ekor = "(?![A-Za-z])" + ekor
            self.singkatan.append((re.compile("(?<![A-Za-z.])" + pola + ekor, 0 if peka else re.I), isi))
        self._cache = {}

    # --- helpers -------------------------------------------------------------------------------------------------
    def p(self, pola, i=False):
        kunci = (pola, i)
        if kunci not in self._cache:
            penuh = pola
            for nama, isi in self.a["makro"].items():
                penuh = penuh.replace("{" + nama + "}", isi)
            penuh = penuh.replace("{U}", self.u).replace("{UANG}", self.uang).replace("{L}", HURUF)
            self._cache[kunci] = re.compile(penuh, re.I if i else 0)
        return self._cache[kunci]

    def ganti(self, pola, fungsi, teks, i=False):
        return self.p(pola, i).sub(fungsi, teks)

    def kiri(self, m, n=3):
        """The last n words before a match, lower case, in the same sentence."""
        lalu = re.split(r"[.?!;] ", m.string[:m.start()])[-1]
        return re.findall("[" + HURUF + "0-9]+", lalu.lower())[-n:]

    def dekat(self, m, daftar, n=3):
        return any(k in self.a[daftar] for k in self.kiri(m, n))

    def eja(self, teks):
        return " ".join(self.a["huruf"].get(c, self.digit(c) if c in "0123456789" else c) for c in teks.lower())

    def digit(self, teks):
        return " ".join(self.a["digit"][int(c)] for c in teks)

    def _ratusan(self, n):
        d = self.a["digit"]
        kata = []
        if n >= 100:
            kata.append("seratus" if n < 200 else d[n // 100] + " ratus")
            n %= 100
        if n >= 20:
            kata.append(d[n // 10] + " puluh")
            n %= 10
        if n >= 12:
            kata.append(d[n - 10] + " belas")
        elif n >= 10:
            kata.append("sepuluh" if n == 10 else "sebelas")
        elif n:
            kata.append(d[n])
        return " ".join(kata)

    def bulat(self, teks):
        """Cardinal of a digit string. Long strings are read digit by digit."""
        teks = teks.lstrip("0") or "0"
        if teks == "0":
            return "nol"
        if len(teks) > 18:
            return self.digit(teks)
        kelompok = []
        while teks:
            kelompok.append(int(teks[-3:]))
            teks = teks[:-3]
        kata = []
        for i in range(len(kelompok) - 1, -1, -1):
            if kelompok[i]:
                kata.append("seribu" if i == 1 and kelompok[i] == 1 else
                            (self._ratusan(kelompok[i]) + " " + self.a["ribuan"][i]).strip())
        return " ".join(kata)

    def angka(self, teks):
        """A number in Indonesian notation: 12.500 or 3,14 or 007."""
        utuh, _, desimal = teks.partition(",")
        polos = utuh.replace(".", "")
        if len(polos) > 1 and polos[0] == "0" and "." not in utuh:
            kata = self.digit(polos)
        elif len(polos) >= 10 and "." not in utuh:
            kata = self.digit(polos)
        else:
            kata = self.bulat(polos)
        return kata + (" koma " + self.digit(desimal) if desimal else "")

    def skala(self, teks):
        return self.a["skala"].get(teks, teks.lower())

    def urut(self, n):
        return "ke" + self.bulat(str(n))

    def tahun(self, teks):
        return self.digit(teks) if len(teks) == 2 and teks[0] == "0" else self.bulat(teks)

    def kelompok_digit(self, teks):
        """Phone-style grouping. Digits already grouped by the writer keep the writer's groups."""
        bagian = [b for b in re.split(r"[^0-9]+", teks) if b]
        if len(bagian) == 1:
            s = bagian[0]
            bagian = [s] if len(s) <= 5 else [s[i:i + 4] for i in range(0, len(s), 4)]
            if len(bagian) > 1 and len(bagian[-1]) == 1:
                bagian[-2:] = [bagian[-2] + bagian[-1]]
        return ", ".join(self.digit(b) for b in bagian)

    # --- stages --------------------------------------------------------------------------------------------------
    def pra(self, t):
        for a, b in _PECAHAN.items():
            t = re.sub("([0-9]) ?" + a, r"\1 " + b, t).replace(a, b)
        t = t.replace("⁄", "/").replace("℃", "°C").replace("º", "°").replace("μ", "µ")
        t = "".join(c if c in "µ…²³" else unicodedata.normalize("NFKC", c) for c in unicodedata.normalize("NFC", t))
        t = t.replace("²", "2").replace("³", "3").replace("μ", "µ")
        t = "".join(_KUTIP.get(c, c) for c in t)
        t = re.sub("[\u00ad\u200b-\u200f\u2060\ufeff]", "", t)
        t = re.sub(r"\.{3,}", "…", t)
        return re.sub("[ \t\r\n\u00a0]+", " ", t).strip()

    def alamat_kata(self, teks):
        kata = []
        for b in re.findall(r"[A-Za-z]+|[0-9]+|[._/@-]", teks):
            if b == ".":
                kata.append("titik")
            elif b == "@":
                kata.append("at")
            elif b == "/":
                kata.append("garis miring")
            elif b == "-":
                kata.append("strip")
            elif b == "_":
                kata.append("garis bawah")
            elif b[0] in "0123456789":
                kata.append(self.digit(b) if len(b) > 3 or b[0] == "0" else self.bulat(b))
            elif b.lower() in self.a["domain"]:
                kata.append(self.a["domain"][b.lower()])
            elif len(b) == 1 or not re.search("[aiueoAIUEO]", b):
                kata.append(self.eja(b))
            else:
                kata.append(b.lower())
        return " ".join(kata)

    def alamat(self, t):
        t = self.ganti(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}", lambda m: self.alamat_kata(m[0]), t)

        def url(m):
            isi = re.sub(r"^https?://", "", m[0], flags=re.I)
            ekor = re.search(r"[.,;:!?)]*$", isi)[0]
            isi = re.sub(r"[?#].*$", "", isi[:len(isi) - len(ekor)])
            return self.alamat_kata(isi.rstrip("/")) + ekor
        t = self.ganti(r"(?:https?://|www\.)[^ ]+", url, t, True)
        t = self.ganti(r"{B}[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.(?:com|co\.id|id|net|org|go\.id|ac\.id|sch\.id|or\.id|io|gov|edu)(?:/[A-Za-z0-9_/-]*)?{E}", url, t)
        t = self.ganti(r"(?<![A-Za-z0-9])#([A-Za-z][A-Za-z0-9_]*)", lambda m: "tagar " + re.sub(r"(?<=[a-z])(?=[A-Z])|_", " ", m[1]), t)
        return self.ganti(r"(?<![A-Za-z0-9])@([A-Za-z][A-Za-z0-9_.]*[A-Za-z0-9_])", lambda m: "at " + self.alamat_kata(m[1]), t)

    def singkat(self, t):
        t = self.ganti(r"{B}s/d{E}", lambda m: "sampai dengan", t, True)
        t = self.ganti(r"{B}d/a{E}", lambda m: "dengan alamat", t, True)
        t = self.ganti(r"{B}a/n{E}", lambda m: "atas nama", t, True)
        for pola, isi in self.singkatan:
            def isi_dengan_akhir(m, isi=isi):
                sisa = m.string[m.end():]
                titik = "." if m[0].endswith(".") and not sisa.strip(" \"')") else ""
                besar = m.start() == 0 and m[0][0].isupper()
                return (isi[0].upper() + isi[1:] if besar else isi) + titik + (" " if sisa and sisa[0] not in " ,.;:!?)\"'-/" else "")
            t = pola.sub(isi_dengan_akhir, t)
        t = self.ganti(r"(?<![A-Za-z.])(?:[A-Z]\.){2,}(?![A-Za-z])", lambda m: self.eja(m[0].replace(".", "")) + ("." if not m.string[m.end():].strip() else ""), t)
        return self.ganti(r"((?:^|[A-Z][a-z]+ ))([A-Z])\. (?=[A-Z][a-z])", lambda m: m[1] + self.eja(m[2]) + " ", t)

    def telepon(self, t):
        def baca(m):
            s = m[0]
            if s.startswith("+"):
                kode = re.match(r"\+([0-9]{1,3})[ -]?", s)
                sisa = s[kode.end():]
                return "plus " + self.digit(kode[1]) + (", " + self.kelompok_digit(sisa) if sisa else "")
            return self.kelompok_digit(s)
        t = self.ganti(r"(?<![0-9A-Za-z])\+62[ -]?[0-9]{2,4}(?:[ -]?[0-9]{3,5}){1,3}{E}", baca, t)
        t = self.ganti(r"\((0[0-9]{2,3})\) ?([0-9]{3,4}(?:[ -]?[0-9]{3,4}){1,2}){E}", baca, t)
        t = self.ganti(r"{B}08[0-9]{1,2}(?:[ .-]?[0-9]{3,5}){2,3}{E}", baca, t)
        t = self.ganti(r"{B}0[0-9]{2,3}[ -][0-9]{3,4}(?:[ -]?[0-9]{3,4}){1,2}{E}", baca, t)
        t = self.ganti(r"{B}1[45]00[ -]?[0-9]{3}{E}", baca, t)
        return self.ganti(r"{B}[0-9]{3,16}{E}(?![.,/:-][0-9])",
                          lambda m: self.kelompok_digit(m[0]) if self.dekat(m, "konteks_digit", 2) else m[0], t)

    def uangkan(self, t):
        def jumlah(angka, skala):
            utuh, _, sen = angka.partition(",")
            if not skala and len(sen) == 2:
                return self.angka(utuh), ("" if sen == "00" else " " + self.bulat(sen) + " sen")
            return self.angka(angka) + (" " + self.skala(skala) if skala else ""), ""

        def rentang(m):
            a, _ = jumlah(m[2], m[3])
            b, _ = jumlah(m[4], m[5])
            nama = " " + self.a["mata_uang"][m[1]]
            return a + (nama if m[3] or not m[5] else "") + " sampai " + b + nama

        def satu(m):
            a, sen = jumlah(m[2], m[3])
            return a + " " + self.a["mata_uang"][m[1]] + sen + (" per " + self.satuan.get(m[4], m[4]) if m[4] else "")
        t = self.ganti(r"(?<![A-Za-z])Rp\. ?(?=[0-9])", lambda m: "Rp", t)
        t = self.ganti(r"(?<![A-Za-z$])({UANG}) ?({N})(?: ?({S}){E})? ?(?:-|–|s\.d\.|sampai dengan) ?(?:{UANG} ?)?({N})(?: ?({S}){E})?(?:,-)?", rentang, t)
        t = self.ganti(r"(?<![A-Za-z$])({UANG}) ?({N})(?: ?({S}){E})?(?:,-)?(?:/([A-Za-z][A-Za-z0-9]*))?", satu, t)
        return self.ganti(r"{B}({N}) ?(USD|IDR|SGD|EUR|MYR){E}", lambda m: self.angka(m[1]) + " " + self.a["mata_uang"][m[2]], t)

    def tanggal(self, t):
        bulan = self.a["bulan"]

        def dmy(m):
            return self.bulat(m[1]) + " " + bulan[int(m[2]) - 1] + " " + self.tahun(m[3])
        t = self.ganti(r"{B}((?:19|20)[0-9]{2})-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01]){E}",
                       lambda m: self.bulat(m[3]) + " " + bulan[int(m[2]) - 1] + " " + self.bulat(m[1]), t)
        t = self.ganti(r"{B}({D})[/-]({O})[/-]((?:1[0-9]|20)[0-9]{2}|[0-9]{2}){E}", dmy, t)
        t = self.ganti(r"{B}({D})\.({O})\.((?:19|20)[0-9]{2}){E}", dmy, t)
        t = self.ganti(r"{B}({D})/({O}){E}(?!/)",
                       lambda m: self.bulat(m[1]) + " " + bulan[int(m[2]) - 1] if self.dekat(m, "konteks_tanggal", 2) else m[0], t)
        t = self.ganti(r"{B}({D}) ?(?:-|–) ?({D}) ({BLN}){E}",
                       lambda m: self.bulat(m[1]) + " sampai " + self.bulat(m[2]) + " " + self.a["bulan_singkat"].get(m[3], m[3]), t)

        def hari_bulan(m):
            singkat = m[2] in self.a["bulan_singkat"]
            teks = self.bulat(m[1]) + " " + self.a["bulan_singkat"].get(m[2], m[2])
            if m[4]:
                return teks + " " + self.tahun(m[4].replace("'", ""))
            return teks + (m[3] if not singkat or not m.string[m.end():].strip() else "")      # "Jan." keeps its dot only at the very end
        return self.ganti(r"{B}({D})[ -]({BLN}){E}(\.?)(?:[ -]([0-9]{4}|'?[0-9]{2}){E})?", hari_bulan, t)

    def jam_kata(self, j, m, d=None):
        teks = "nol nol" if int(j) == 0 and int(m) == 0 else self.bulat(j)
        if int(m):
            teks += " lewat " + self.bulat(m)
        return teks + (" menit " + self.bulat(d) + " detik" if d else "")

    def jam(self, t):
        W = r"({J})[.:]([0-5][0-9])"
        ekor = r"(?![0-9]|[.,:][0-9])"
        sela = r" ?(?:-|–|—|s\.d\.|sampai dengan|sampai|hingga) ?"
        t = self.ganti(r"(?:pukul|jam|pkl) " + W + r"(?:(?:,? (?:dan|atau|serta)|,) " + W + ")+" + ekor,
                       lambda m: re.sub(r"([0-9]{1,2})[.:]([0-5][0-9])", lambda k: self.jam_kata(k[1], k[2]), m[0]), t, True)
        t = self.ganti(r"((?:pukul|jam|pkl) )" + W + ekor + sela + W + ekor,
                       lambda m: m[1] + self.jam_kata(m[2], m[3]) + " sampai " + self.jam_kata(m[4], m[5]), t, True)
        t = self.ganti(r"((?:pukul|jam|pkl) )({J}) ?(?:-|–) ?({J})(?![0-9]|[.,:/][0-9])",
                       lambda m: m[1] + self.bulat(m[2]) + " sampai " + self.bulat(m[3]), t, True)
        t = self.ganti(r"((?:pukul|jam|pkl) )" + W + r"(?:[.:]([0-5][0-9]))?" + ekor,
                       lambda m: m[1] + self.jam_kata(m[2], m[3], m[4]), t, True)
        t = self.ganti(r"{B}([0-2][0-9])[.:]([0-5][0-9])" + ekor + sela + r"([0-2][0-9])[.:]([0-5][0-9])" + ekor,
                       lambda m: self.jam_kata(m[1], m[2]) + " sampai " + self.jam_kata(m[3], m[4]), t)
        t = self.ganti(r"{B}" + W + r"(?= ?(?:WIB|WITA|WIT){E})", lambda m: self.jam_kata(m[1], m[2]), t)
        t = self.ganti(r"{B}(0[0-9])\.([0-5][0-9])" + ekor, lambda m: self.jam_kata(m[1], m[2]), t)
        return self.ganti(r"{B}({J}):([0-5][0-9])(?::([0-5][0-9]))?" + ekor,
                          lambda m: m[0] if self.dekat(m, "konteks_rasio") else self.jam_kata(m[1], m[2], m[3]), t)

    def banding(self, t):
        t = self.ganti(r"{B}([0-9]{1,3}) ?(?:-|–|:) ?([0-9]{1,3}){E}(?!-an)",
                       lambda m: self.bulat(m[1]) + " " + self.bulat(m[2]) if self.dekat(m, "konteks_skor", 4) else m[0], t)
        t = self.ganti(r"{B}({N}) ?: ?({N}){E}", lambda m: self.angka(m[1]) + " banding " + self.angka(m[2]), t)
        t = self.ganti(r"{B}([0-9]{2,3})/([0-9]{2,3})(?= ?mmHg)", lambda m: self.bulat(m[1]) + " per " + m[2], t)
        t = self.ganti(r"{B}([0-9]{2,3})/([0-9]{2,3}){E}",
                       lambda m: self.bulat(m[1]) + " per " + self.bulat(m[2]) if self.dekat(m, "konteks_tensi", 4) else m[0], t)
        return self.ganti(r"{B}24/7{E}", lambda m: "dua puluh empat jam tujuh hari", t)

    def urutan(self, t):
        t = self.ganti(r"{B}([Kk])e-?([0-9]+)(?:-|–)([0-9]+){E}",
                       lambda m: m[1] + self.urut(m[2])[1:] + " sampai " + self.urut(m[3]), t)
        t = self.ganti(r"{B}([Kk])e-?([0-9]{1,3}(?:\.[0-9]{3})+|[0-9]+)(?![0-9A-Za-z]|[.,][0-9])",
                       lambda m: m[1] + self.urut(m[2].replace(".", ""))[1:], t)
        t = self.ganti(r"{B}([Kk])e-([IVXLC]+){E}", lambda m: m[1] + self.urut(_romawi(m[2]))[1:] if _romawi(m[2]) else m[0], t)

        def romawi(m):
            nilai, kiri = _romawi(m[2]), m[1].lower()
            if not nilai or (len(m[2]) == 1 and kiri not in self.a["romawi_satu"]):
                return m[0]
            if kiri not in self.a["romawi_satu"] and kiri not in self.a["romawi_urut"] and re.search("[LC]", m[2]):
                return m[0]
            pakai_urut = any(k in self.a["romawi_urut"] for k in [kiri] + self.kiri(m, 2))
            return m[1] + " " + (self.urut(nilai) if pakai_urut else self.bulat(str(nilai)))
        t = self.ganti(r"{B}([{L}]*[a-z]) ([IVXLC]+){E}(?!\.[A-Z])", romawi, t)
        t = self.ganti(r"{B}(sembilan|dua|satu|tiga|empat|lima|enam|tujuh|delapan|belas|puluh)(?:-|–)([IVX]+){E}",
                       lambda m: m[1] + " sampai " + self.bulat(str(_romawi(m[2]))) if _romawi(m[2]) else m[0], t)

        def dekade(m):
            n = m[1].replace(".", "")
            depan, akhir = n[:-2], n[-2:]
            if n[-1] != "0":
                return self.bulat(n) + "-an"
            if akhir == "00" or len(n) == 1:
                return self.bulat(n) + "an"
            return ((self.bulat(depan + "00") + " ") if depan else "") + self.bulat(akhir) + "an"
        t = self.ganti(r"{B}([0-9]{1,3}(?:\.[0-9]{3})+|[0-9]+)-?an{E}", dekade, t)
        t = self.ganti(r"{B}([Bb]er|[Kk]e)-?([2-9]|1[0-9]){E}", lambda m: m[1] + self.bulat(m[2]), t)
        return self.ganti(r"{B}([0-9]+)-?nya{E}", lambda m: self.bulat(m[1]) + "nya", t)

    def ulang(self, t):
        def baca(m):
            awal, akhir = m[1], m[2] or ""
            if not re.search("[aiueo]", awal) or awal.lower() + "2" in self.satuan:
                return m[0]
            return self.ulangi(awal, akhir)
        return self.ganti(r"{B}([A-Za-z][a-z]{2,})(?:2|²)-?(nya|an|annya|kan|lah|i|ku|mu|in)?{E}", baca, t)

    def ulangi(self, awal, akhir):
        """anak2 -> anak-anak, mudah2an -> mudah-mudahan, berjalan2 -> berjalan-jalan."""
        rendah = awal[0].lower() + awal[1:]
        dasar = rendah
        if rendah not in self.dikenal:
            for depan in ("ber", "ter", "se", "ke", "di", "me", "pe"):
                sisa = rendah[len(depan):]
                if rendah.startswith(depan) and sisa in self.dikenal:
                    dasar = sisa
                    break
        return awal + "-" + dasar + akhir

    def pecahan(self, t):
        def kata(a, b):
            if b == 2 and a == 1:
                return "setengah"
            if b == 4 and a == 1:
                return "seperempat"
            return ("seper" if a == 1 else self.bulat(str(a)) + " per") + self.bulat(str(b))

        def baca(m):
            a, b = int(m[2]), int(m[3])
            if a >= b or not (b <= 10 or b in (12, 16, 100, 1000)) or m[2][0] == "0":
                return m[0]
            return (self.bulat(m[1].strip()) + " " if m[1] else "") + kata(a, b)
        return self.ganti(r"{B}([0-9]+ )?([0-9]{1,3})/([0-9]{1,4}){E}(?![/-][0-9A-Za-z])", baca, t)

    def rentang(self, t):
        t = self.ganti(r"{B}({N}(?: ?(?:%|{U}))?) ?– ?({N})(?![0-9A-Za-z]*-)", lambda m: m[1] + " sampai " + m[2], t)
        return self.ganti(r"(?<![0-9A-Za-z-])({N}(?:%| ?{U})?) ?- ?({N})(?![0-9-]|[.,][0-9])", lambda m: m[1] + " sampai " + m[2], t)

    def ukuran(self, t):
        nama = self.satuan

        def baca(m):
            if len(m[3]) == 1 and self.dekat(m, "konteks_kode", 1):
                return m[0]
            minus = "minus " if m[1] else ""
            per = "".join(" per " + (nama[b] if b in nama else b) for b in m[4].split("/")[1:]) if m[4] else ""
            return minus + self.angka(m[2]) + " " + nama[m[3]] + per
        t = self.ganti(r"(?<![0-9A-Za-z.,])(-)?({N}) ?(°C|°F)", lambda m: ("minus " if m[1] else "") + self.angka(m[2]) + " " + nama[m[3]], t)
        t = self.ganti(r"{B}({N}) ?({S})(?={E})(?!/)(?! ?(?:persen|%))",
                       lambda m: self.angka(m[1]) + " " + self.skala(m[2]) if m[2] not in ("K", "M", "T") or m[0][-2] != " " else m[0], t)
        t = self.ganti(r"(?<![0-9A-Za-z.,])(-)?({N}) ?({U})((?:/[A-Za-z0-9]+)*){E}", baca, t)
        t = self.ganti(r"{B}({N}) ?[x×] ?({N})(?: ?[x×] ?({N}))?{E}",
                       lambda m: self.angka(m[1]) + " kali " + self.angka(m[2]) + (" kali " + self.angka(m[3]) if m[3] else ""), t)
        t = self.ganti(r"{B}({N}) ?[xX×]{E}", lambda m: self.angka(m[1]) + " kali", t)
        t = self.ganti(r"([0-9] ?%) ?\+ ?(?=[0-9])", lambda m: m[1] + " tambah ", t)
        t = self.ganti(r"(?<![0-9A-Za-z.,])(-)?({N}) ?%", lambda m: ("minus " if m[1] else "") + self.angka(m[2]) + " persen", t)
        # units after a number that is already in words ("seratus dua puluh per 80 mmHg" is handled above)
        return self.ganti(r"(?<=[a-z])/(kg|g|gr|km|m|m2|cm|jam|menit|hari|bulan|tahun|orang|liter|l|L|ml|mL|dl|dL|kgBB|pcs|bungkus|malam|bln|thn|org|bh){E}",
                          lambda m: " per " + nama.get(m[1], m[1]), t)

    def matematika(self, t):
        for pola, kata in (("≥ ?(?=[0-9])", "lebih dari atau sama dengan "), ("≤ ?(?=[0-9])", "kurang dari atau sama dengan "),
                           ("> ?(?=[0-9])", "lebih dari "), ("< ?(?=[0-9])", "kurang dari "), ("± ?(?=[0-9])", "kurang lebih "),
                           ("~ ?(?=[0-9])", "sekitar ")):
            t = self.ganti(pola, lambda m, kata=kata: kata, t)
        t = self.ganti(r"([0-9]) ?\+ ?(?=[0-9])", lambda m: m[1] + " tambah ", t)
        t = self.ganti(r"([0-9])\+{E}", lambda m: m[1] + " lebih", t)
        t = self.ganti(r"([0-9A-Za-z]) ?= ?(?=[0-9A-Za-z])", lambda m: m[1] + " sama dengan ", t)
        return self.ganti(r" ?& ?", lambda m: " dan ", t)

    def campuran(self, t):
        """Letters and digits in one token: A4, COVID-19, H1N1, 3B, and document numbers with slashes."""
        t = self.ganti(r"{B}(RT ?[0-9]+) ?/ ?(?=RW)", lambda m: m[1] + ", ", t, True)
        t = self.ganti(r"(?<=[0-9A-Z])/(?=[0-9A-Z])", lambda m: " garis miring ", t)
        t = self.ganti(r"{B}([0-9]+(?:\.[0-9]+){2,}){E}",
                       lambda m: " titik ".join(self.angka(b) for b in m[1].split(".")) if not self.p("^{N}$").search(m[1]) else m[0], t)
        t = self.ganti(r"(?<=[A-Za-z])-(?=[0-9])", lambda m: " ", t)
        t = self.ganti(r"(?<=[0-9])-(?=[A-Za-z])", lambda m: " ", t)
        t = self.ganti(r"(?<=[A-Za-z])(?=[0-9])", lambda m: " ", t)
        return self.ganti(r"(?<=[0-9])(?=[A-Za-z])", lambda m: " ", t)

    def bilangan(self, t):
        t = self.ganti(r"(^|[ (])-(?=[0-9])", lambda m: m[1] + "minus ", t)
        t = self.ganti(r"{B}[0-9]{1,3}(?:,[0-9]{3}){2,}{E}", lambda m: self.bulat(m[0].replace(",", "")), t)
        t = self.ganti(r"{B}(?<![0-9]\.){N}(?![0-9]|\.[0-9])", lambda m: self.angka(m[0]), t)
        t = self.ganti(r"{B}([0-9]+)\.([0-9]+)(?![0-9])", lambda m: self.angka(m[1]) + " koma " + self.digit(m[2]), t)
        return self.ganti(r"[0-9]+", lambda m: " " + self.angka(m[0]) + " ", t)

    def huruf_besar(self, t):
        kata = re.findall("[" + HURUF + "]+", t)
        besar = [k for k in kata if k == k.upper()]
        teriak = len(kata) >= 3 and sum(map(len, besar)) >= 0.7 * sum(map(len, kata))

        def baca(m):
            s = m[0]
            cara = self.akronim.get(s)
            if cara == "eja":
                return self.eja(s)
            if cara:
                return s
            if s.lower() in self.dikenal:
                return s.lower() if teriak or len(s) > 3 else (self.eja(s) if len(s) < 3 else s.lower())
            vokal = re.search("[AIUEO]", s)
            if teriak and vokal:
                return s.lower()
            if len(s) <= 3 or not vokal or re.search("[^AIUEO]{4}|^[^AIUEO]{3}|[^AIUEO]{3}$", s):
                return self.eja(s)
            return s
        t = self.ganti(r"(?<![{L}'])[A-Z]{2,}(?![{L}])", baca, t)
        t = self.ganti(r"{B}pH{E}", lambda m: "pe ha", t)
        return self.ganti(r"(?<![{L}'0-9])([B-HJ-Zb-hj-z])(?![{L}'0-9])", lambda m: self.eja(m[1]), t)

    def percakapan(self, t):
        def baca(m):
            s = m[0]
            isi = self.gaul.get(s) or (self.gaul.get(s[0].lower() + s[1:]) if s[0].isupper() else None)
            if not isi:
                return s
            return isi[0].upper() + isi[1:] if s[0].isupper() else isi
        t = self.ganti(r"(?<![{L}'.])[A-Za-z][a-z]*(?![{L}])", baca, t)
        return self.ganti(r"{B}[Ww][Kk](?:[Ww][Kk]?)+{E}", lambda m: "wekaweka", t)

    def bersih(self, t):
        t = self.ganti(r"{B}dan/atau{E}", lambda m: "dan atau", t, True)
        t = self.ganti(r"(?<=[A-Za-z]) ?/ ?(?=[A-Za-z])", lambda m: " atau ", t).replace("–", "—")
        # "pohon - pohon", "berlomba - lomba", "anak - anaknya": a doubled word typed with spaces, not a pause
        t = re.sub("([A-Za-z]{3,}) - ([A-Za-z]{3,})(?![A-Za-z])", lambda m: m[1] + "-" + m[2]
                   if m[1].lower().endswith(m[2].lower()) or m[2].lower().startswith(m[1].lower()) else m[0], t)
        t = re.sub(" -{1,2} |--+", "—", t)
        t = re.sub(r"([{L}])-(?![{L}])|(?<![{L}])-".replace("{L}", HURUF), lambda m: (m[1] or "") + " ", t)
        t = "".join(c if re.match("[" + HURUF + " ,.?!;:\"'()—…-]", c) else " " for c in t)
        t = re.sub(r" +([,.?!;:)…])", r"\1", re.sub(" +", " ", t))
        t = re.sub(r"\( +", "(", t)
        t = re.sub(r" ?— ?", "—", t)
        t = re.sub(r"\( ?\)|\"\"", "", t)
        t = re.sub(r"([,;:])(?:[,;:])+", r"\1", t)
        return re.sub(" +", " ", t).strip()

    def __call__(self, teks):
        t = self.pra(teks)
        for tahap in (self.alamat, self.singkat, self.telepon, self.uangkan, self.tanggal, self.jam, self.banding, self.urutan,
                      self.ulang, self.pecahan, self.rentang, self.matematika, self.ukuran, self.campuran, self.bilangan,
                      self.percakapan, self.huruf_besar, self.bersih):
            t = tahap(t)
        return t
