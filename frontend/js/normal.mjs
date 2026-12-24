// Normaliser: written Indonesian to the words a reader says. Mirror of frontend/python/tiny_voca_id/normal.py.
// The stages, their order and every pattern are the same. Change both files together; tests/test_paritas.py compares them.
import { HURUF } from "./ucap.mjs";

const KUTIP = {
  "‘": "'", "’": "'", "‚": "'", "‛": "'", "`": "'", "´": "'", "ʼ": "'", "“": '"', "”": '"', "„": '"', "«": '"', "»": '"',
  "‐": "-", "‑": "-", "‒": "–", "―": "—", "−": "-", "[": "(", "{": "(", "]": ")", "}": ")",
};
const PECAHAN = { "½": "1/2", "¼": "1/4", "¾": "3/4", "⅓": "1/3", "⅔": "2/3", "⅕": "1/5", "⅛": "1/8" };
const ROMAWI = { I: 1, V: 5, X: 10, L: 50, C: 100 };
const punya = (o, k) => Object.prototype.hasOwnProperty.call(o, k);

function romawi(teks) {
  if (!teks || !/^C{0,3}(?:XC|XL|L?X{0,3})(?:IX|IV|V?I{0,3})$/.test(teks)) return 0;
  let total = 0;
  for (let i = 0; i < teks.length; i++) {
    const nilai = ROMAWI[teks[i]];
    total += i + 1 < teks.length && ROMAWI[teks[i + 1]] > nilai ? -nilai : nilai;
  }
  return total;
}

export class Normal {
  constructor(data) {
    const a = this.a = data.aturan;
    this.satuan = data.satuan;
    this.gaul = data.gaul;
    this.akronim = data.akronim;
    this.dikenal = new Set(data.dikenal);
    const urutkan = (x, y) => y.length - x.length || (x < y ? -1 : x > y ? 1 : 0);
    const esc = (o) => Object.keys(o).sort(urutkan).map((x) => x.replace(/([.$/°])/g, "\\$1")).join("|");
    this.u = "(?:" + esc(this.satuan) + ")";
    this.uang = "(?:" + esc(a.mata_uang) + ")";
    this.singkatan = data.singkatan.map(([kunci, isi, syarat]) => {
      const peka = kunci.startsWith("=");
      const pola = kunci.replace(/^=/, "").replace(/\./g, "\\.");
      let ekor = { selalu: "", nama: "(?= ?[A-Z])", angka: "(?= ?[0-9])" }[syarat];
      if (!pola.endsWith("\\.")) ekor = "(?![A-Za-z])" + ekor;
      // Python applies IGNORECASE to the whole pattern, so "nama" is only a letter test there too.
      return [new RegExp("(?<![A-Za-z.])" + pola + ekor, peka ? "g" : "gi"), isi];
    });
    this.cache = new Map();
  }

  p(pola, i = false) {
    const kunci = pola + (i ? "\u0000i" : "");
    if (!this.cache.has(kunci)) {
      let penuh = pola;
      for (const [nama, isi] of Object.entries(this.a.makro)) penuh = penuh.split("{" + nama + "}").join(isi);
      penuh = penuh.split("{U}").join(this.u).split("{UANG}").join(this.uang).split("{L}").join(HURUF);
      this.cache.set(kunci, new RegExp(penuh, i ? "gi" : "g"));
    }
    return this.cache.get(kunci);
  }

  // f gets an object like Python's match: m[0], m[1] ..., m.awal, m.akhir, m.string
  ganti(pola, f, teks, i = false) {
    return this.sub(this.p(pola, i), f, teks);
  }

  sub(re, f, teks) {
    return teks.replace(re, (...arg) => {
      const n = arg.findIndex((x, j) => j > 0 && typeof x === "number");
      const m = arg.slice(0, n);
      m.awal = arg[n];
      m.akhir = arg[n] + arg[0].length;
      m.string = teks;
      return f(m);
    });
  }

  kiri(m, n = 3) {
    const lalu = m.string.slice(0, m.awal).split(/[.?!;] /).pop();
    return (lalu.toLowerCase().match(new RegExp("[" + HURUF + "0-9]+", "g")) || []).slice(-n);
  }

  dekat(m, daftar, n = 3) {
    return this.kiri(m, n).some((k) => this.a[daftar].includes(k));
  }

  eja(teks) {
    return [...teks.toLowerCase()].map((c) => (punya(this.a.huruf, c) ? this.a.huruf[c] : c >= "0" && c <= "9" ? this.digit(c) : c)).join(" ");
  }

  digit(teks) {
    return [...teks].map((c) => this.a.digit[+c]).join(" ");
  }

  ratusan(n) {
    const d = this.a.digit, kata = [];
    if (n >= 100) {
      kata.push(n < 200 ? "seratus" : d[Math.floor(n / 100)] + " ratus");
      n %= 100;
    }
    if (n >= 20) {
      kata.push(d[Math.floor(n / 10)] + " puluh");
      n %= 10;
    }
    if (n >= 12) kata.push(d[n - 10] + " belas");
    else if (n >= 10) kata.push(n === 10 ? "sepuluh" : "sebelas");
    else if (n) kata.push(d[n]);
    return kata.join(" ");
  }

  bulat(teks) {
    teks = String(teks).replace(/^0+/, "") || "0";
    if (teks === "0") return "nol";
    if (teks.length > 18) return this.digit(teks);
    const kelompok = [];
    while (teks) {
      kelompok.push(+teks.slice(-3));
      teks = teks.slice(0, -3);
    }
    const kata = [];
    for (let i = kelompok.length - 1; i >= 0; i--) {
      if (kelompok[i]) kata.push(i === 1 && kelompok[i] === 1 ? "seribu" : (this.ratusan(kelompok[i]) + " " + this.a.ribuan[i]).trim());
    }
    return kata.join(" ");
  }

  angka(teks) {
    const koma = teks.indexOf(",");
    const utuh = koma < 0 ? teks : teks.slice(0, koma), desimal = koma < 0 ? "" : teks.slice(koma + 1);
    const polos = utuh.split(".").join("");
    const titik = utuh.includes(".");
    const kata = (polos.length > 1 && polos[0] === "0" && !titik) || (polos.length >= 10 && !titik) ? this.digit(polos) : this.bulat(polos);
    return kata + (desimal ? " koma " + this.digit(desimal) : "");
  }

  skala(teks) {
    return punya(this.a.skala, teks) ? this.a.skala[teks] : teks.toLowerCase();
  }

  urut(n) {
    return "ke" + this.bulat(n);
  }

  tahun(teks) {
    return teks.length === 2 && teks[0] === "0" ? this.digit(teks) : this.bulat(teks);
  }

  kelompokDigit(teks) {
    let bagian = teks.split(/[^0-9]+/).filter(Boolean);
    if (bagian.length === 1) {
      const s = bagian[0];
      bagian = s.length <= 5 ? [s] : s.match(/.{1,4}/g);
      if (bagian.length > 1 && bagian[bagian.length - 1].length === 1) {
        const akhir = bagian.pop();
        bagian[bagian.length - 1] += akhir;
      }
    }
    return bagian.map((b) => this.digit(b)).join(", ");
  }

  pra(t) {
    for (const [a, b] of Object.entries(PECAHAN)) t = t.replace(new RegExp("([0-9]) ?" + a, "g"), "$1 " + b).split(a).join(b);
    t = t.split("⁄").join("/").split("℃").join("°C").split("º").join("°").split("μ").join("µ");
    t = [...t.normalize("NFC")].map((c) => ("µ…²³".includes(c) ? c : c.normalize("NFKC"))).join("");
    t = t.split("²").join("2").split("³").join("3").split("μ").join("µ");
    t = [...t].map((c) => (punya(KUTIP, c) ? KUTIP[c] : c)).join("");
    t = t.replace(/[\u00ad\u200b-\u200f\u2060\ufeff]/g, "").replace(/\.{3,}/g, "…");
    return t.replace(/[ \t\r\n\u00a0]+/g, " ").trim();
  }

  alamatKata(teks) {
    const tanda = { ".": "titik", "@": "at", "/": "garis miring", "-": "strip", _: "garis bawah" };
    return (teks.match(/[A-Za-z]+|[0-9]+|[._/@-]/g) || []).map((b) => {
      if (punya(tanda, b)) return tanda[b];
      if (b[0] >= "0" && b[0] <= "9") return b.length > 3 || b[0] === "0" ? this.digit(b) : this.bulat(b);
      const kecil = b.toLowerCase();
      if (punya(this.a.domain, kecil)) return this.a.domain[kecil];
      return b.length === 1 || !/[aiueoAIUEO]/.test(b) ? this.eja(b) : kecil;
    }).join(" ");
  }

  alamat(t) {
    t = this.ganti("[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\\.[A-Za-z0-9-]+)*\\.[A-Za-z]{2,}", (m) => this.alamatKata(m[0]), t);
    const url = (m) => {
      let isi = m[0].replace(/^https?:\/\//i, "");
      const ekor = isi.match(/[.,;:!?)]*$/)[0];
      isi = isi.slice(0, isi.length - ekor.length).replace(/[?#].*$/, "");
      return this.alamatKata(isi.replace(/\/+$/, "")) + ekor;
    };
    t = this.ganti("(?:https?://|www\\.)[^ ]+", url, t, true);
    t = this.ganti("{B}[A-Za-z0-9-]+(?:\\.[A-Za-z0-9-]+)*\\.(?:com|co\\.id|id|net|org|go\\.id|ac\\.id|sch\\.id|or\\.id|io|gov|edu)(?:/[A-Za-z0-9_/-]*)?{E}", url, t);
    t = this.ganti("(?<![A-Za-z0-9])#([A-Za-z][A-Za-z0-9_]*)", (m) => "tagar " + m[1].replace(/(?<=[a-z])(?=[A-Z])|_/g, " "), t);
    return this.ganti("(?<![A-Za-z0-9])@([A-Za-z][A-Za-z0-9_.]*[A-Za-z0-9_])", (m) => "at " + this.alamatKata(m[1]), t);
  }

  singkat(t) {
    t = this.ganti("{B}s/d{E}", () => "sampai dengan", t, true);
    t = this.ganti("{B}d/a{E}", () => "dengan alamat", t, true);
    t = this.ganti("{B}a/n{E}", () => "atas nama", t, true);
    for (const [pola, isi] of this.singkatan) {
      t = this.sub(pola, (m) => {
        const sisa = m.string.slice(m.akhir);
        const titik = m[0].endsWith(".") && !sisa.replace(/^[ "')]+|[ "')]+$/g, "") ? "." : "";
        const c = m[0][0];
        const besar = m.awal === 0 && c === c.toUpperCase() && c !== c.toLowerCase();
        return (besar ? isi[0].toUpperCase() + isi.slice(1) : isi) + titik + (sisa && !" ,.;:!?)\"'-/".includes(sisa[0]) ? " " : "");
      }, t);
    }
    t = this.ganti("(?<![A-Za-z.])(?:[A-Z]\\.){2,}(?![A-Za-z])", (m) => this.eja(m[0].split(".").join("")) + (m.string.slice(m.akhir).trim() ? "" : "."), t);
    return this.ganti("((?:^|[A-Z][a-z]+ ))([A-Z])\\. (?=[A-Z][a-z])", (m) => m[1] + this.eja(m[2]) + " ", t);
  }

  telepon(t) {
    const baca = (m) => {
      const s = m[0];
      if (s[0] === "+") {
        const kode = s.match(/^\+([0-9]{1,3})[ -]?/);
        const sisa = s.slice(kode[0].length);
        return "plus " + this.digit(kode[1]) + (sisa ? ", " + this.kelompokDigit(sisa) : "");
      }
      return this.kelompokDigit(s);
    };
    t = this.ganti("(?<![0-9A-Za-z])\\+62[ -]?[0-9]{2,4}(?:[ -]?[0-9]{3,5}){1,3}{E}", baca, t);
    t = this.ganti("\\((0[0-9]{2,3})\\) ?([0-9]{3,4}(?:[ -]?[0-9]{3,4}){1,2}){E}", baca, t);
    t = this.ganti("{B}08[0-9]{1,2}(?:[ .-]?[0-9]{3,5}){2,3}{E}", baca, t);
    t = this.ganti("{B}0[0-9]{2,3}[ -][0-9]{3,4}(?:[ -]?[0-9]{3,4}){1,2}{E}", baca, t);
    t = this.ganti("{B}1[45]00[ -]?[0-9]{3}{E}", baca, t);
    return this.ganti("{B}[0-9]{3,16}{E}(?![.,/:-][0-9])", (m) => (this.dekat(m, "konteks_digit", 2) ? this.kelompokDigit(m[0]) : m[0]), t);
  }

  uangkan(t) {
    const uang = this.a.mata_uang;
    const jumlah = (angka, skala) => {
      const koma = angka.indexOf(",");
      const utuh = koma < 0 ? angka : angka.slice(0, koma), sen = koma < 0 ? "" : angka.slice(koma + 1);
      if (!skala && sen.length === 2) return [this.angka(utuh), sen === "00" ? "" : " " + this.bulat(sen) + " sen"];
      return [this.angka(angka) + (skala ? " " + this.skala(skala) : ""), ""];
    };
    t = this.ganti("(?<![A-Za-z])Rp\\. ?(?=[0-9])", () => "Rp", t);
    t = this.ganti("(?<![A-Za-z$])({UANG}) ?({N})(?: ?({S}){E})? ?(?:-|–|s\\.d\\.|sampai dengan) ?(?:{UANG} ?)?({N})(?: ?({S}){E})?(?:,-)?", (m) => {
      const nama = " " + uang[m[1]];
      return jumlah(m[2], m[3])[0] + (m[3] || !m[5] ? nama : "") + " sampai " + jumlah(m[4], m[5])[0] + nama;
    }, t);
    t = this.ganti("(?<![A-Za-z$])({UANG}) ?({N})(?: ?({S}){E})?(?:,-)?(?:/([A-Za-z][A-Za-z0-9]*))?", (m) => {
      const [a, sen] = jumlah(m[2], m[3]);
      return a + " " + uang[m[1]] + sen + (m[4] ? " per " + (punya(this.satuan, m[4]) ? this.satuan[m[4]] : m[4]) : "");
    }, t);
    return this.ganti("{B}({N}) ?(USD|IDR|SGD|EUR|MYR){E}", (m) => this.angka(m[1]) + " " + uang[m[2]], t);
  }

  tanggal(t) {
    const { bulan, bulan_singkat: singkat } = this.a;
    const nama = (b) => (punya(singkat, b) ? singkat[b] : b);
    const dmy = (m) => this.bulat(m[1]) + " " + bulan[+m[2] - 1] + " " + this.tahun(m[3]);
    t = this.ganti("{B}((?:19|20)[0-9]{2})-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01]){E}", (m) => this.bulat(m[3]) + " " + bulan[+m[2] - 1] + " " + this.bulat(m[1]), t);
    t = this.ganti("{B}({D})[/-]({O})[/-]((?:1[0-9]|20)[0-9]{2}|[0-9]{2}){E}", dmy, t);
    t = this.ganti("{B}({D})\\.({O})\\.((?:19|20)[0-9]{2}){E}", dmy, t);
    t = this.ganti("{B}({D})/({O}){E}(?!/)", (m) => (this.dekat(m, "konteks_tanggal", 2) ? this.bulat(m[1]) + " " + bulan[+m[2] - 1] : m[0]), t);
    t = this.ganti("{B}({D}) ?(?:-|–) ?({D}) ({BLN}){E}", (m) => this.bulat(m[1]) + " sampai " + this.bulat(m[2]) + " " + nama(m[3]), t);
    return this.ganti("{B}({D})[ -]({BLN}){E}(\\.?)(?:[ -]([0-9]{4}|'?[0-9]{2}){E})?", (m) => {
      const teks = this.bulat(m[1]) + " " + nama(m[2]);
      if (m[4]) return teks + " " + this.tahun(m[4].replace("'", ""));
      return teks + (!punya(singkat, m[2]) || !m.string.slice(m.akhir).trim() ? m[3] : "");
    }, t);
  }

  jamKata(j, m, d) {
    let teks = +j === 0 && +m === 0 ? "nol nol" : this.bulat(j);
    if (+m) teks += " lewat " + this.bulat(m);
    return teks + (d ? " menit " + this.bulat(d) + " detik" : "");
  }

  jam(t) {
    const W = "({J})[.:]([0-5][0-9])", ekor = "(?![0-9]|[.,:][0-9])", sela = " ?(?:-|–|—|s\\.d\\.|sampai dengan|sampai|hingga) ?";
    t = this.ganti("(?:pukul|jam|pkl) " + W + "(?:(?:,? (?:dan|atau|serta)|,) " + W + ")+" + ekor, (m) => m[0].replace(/([0-9]{1,2})[.:]([0-5][0-9])/g, (_, j, k) => this.jamKata(j, k)), t, true);
    t = this.ganti("((?:pukul|jam|pkl) )" + W + ekor + sela + W + ekor, (m) => m[1] + this.jamKata(m[2], m[3]) + " sampai " + this.jamKata(m[4], m[5]), t, true);
    t = this.ganti("((?:pukul|jam|pkl) )({J}) ?(?:-|–) ?({J})(?![0-9]|[.,:/][0-9])", (m) => m[1] + this.bulat(m[2]) + " sampai " + this.bulat(m[3]), t, true);
    t = this.ganti("((?:pukul|jam|pkl) )" + W + "(?:[.:]([0-5][0-9]))?" + ekor, (m) => m[1] + this.jamKata(m[2], m[3], m[4]), t, true);
    t = this.ganti("{B}([0-2][0-9])[.:]([0-5][0-9])" + ekor + sela + "([0-2][0-9])[.:]([0-5][0-9])" + ekor, (m) => this.jamKata(m[1], m[2]) + " sampai " + this.jamKata(m[3], m[4]), t);
    t = this.ganti("{B}" + W + "(?= ?(?:WIB|WITA|WIT){E})", (m) => this.jamKata(m[1], m[2]), t);
    t = this.ganti("{B}(0[0-9])\\.([0-5][0-9])" + ekor, (m) => this.jamKata(m[1], m[2]), t);
    return this.ganti("{B}({J}):([0-5][0-9])(?::([0-5][0-9]))?" + ekor, (m) => (this.dekat(m, "konteks_rasio") ? m[0] : this.jamKata(m[1], m[2], m[3])), t);
  }

  banding(t) {
    t = this.ganti("{B}([0-9]{1,3}) ?(?:-|–|:) ?([0-9]{1,3}){E}(?!-an)", (m) => (this.dekat(m, "konteks_skor", 4) ? this.bulat(m[1]) + " " + this.bulat(m[2]) : m[0]), t);
    t = this.ganti("{B}({N}) ?: ?({N}){E}", (m) => this.angka(m[1]) + " banding " + this.angka(m[2]), t);
    t = this.ganti("{B}([0-9]{2,3})/([0-9]{2,3})(?= ?mmHg)", (m) => this.bulat(m[1]) + " per " + m[2], t);
    t = this.ganti("{B}([0-9]{2,3})/([0-9]{2,3}){E}", (m) => (this.dekat(m, "konteks_tensi", 4) ? this.bulat(m[1]) + " per " + this.bulat(m[2]) : m[0]), t);
    return this.ganti("{B}24/7{E}", () => "dua puluh empat jam tujuh hari", t);
  }

  urutan(t) {
    const { romawi_satu: satu, romawi_urut: urut } = this.a;
    t = this.ganti("{B}([Kk])e-?([0-9]+)(?:-|–)([0-9]+){E}", (m) => m[1] + this.urut(m[2]).slice(1) + " sampai " + this.urut(m[3]), t);
    t = this.ganti("{B}([Kk])e-?([0-9]{1,3}(?:\\.[0-9]{3})+|[0-9]+)(?![0-9A-Za-z]|[.,][0-9])", (m) => m[1] + this.urut(m[2].split(".").join("")).slice(1), t);
    t = this.ganti("{B}([Kk])e-([IVXLC]+){E}", (m) => (romawi(m[2]) ? m[1] + this.urut(romawi(m[2])).slice(1) : m[0]), t);
    t = this.ganti("{B}([{L}]*[a-z]) ([IVXLC]+){E}(?!\\.[A-Z])", (m) => {
      const nilai = romawi(m[2]), kiri = m[1].toLowerCase();
      if (!nilai || (m[2].length === 1 && !satu.includes(kiri))) return m[0];
      if (!satu.includes(kiri) && !urut.includes(kiri) && /[LC]/.test(m[2])) return m[0];
      const pakai = [kiri, ...this.kiri(m, 2)].some((k) => urut.includes(k));
      return m[1] + " " + (pakai ? this.urut(nilai) : this.bulat(nilai));
    }, t);
    t = this.ganti("{B}(sembilan|dua|satu|tiga|empat|lima|enam|tujuh|delapan|belas|puluh)(?:-|–)([IVX]+){E}", (m) => (romawi(m[2]) ? m[1] + " sampai " + this.bulat(romawi(m[2])) : m[0]), t);
    t = this.ganti("{B}([0-9]{1,3}(?:\\.[0-9]{3})+|[0-9]+)-?an{E}", (m) => {
      const n = m[1].split(".").join(""), depan = n.slice(0, -2), akhir = n.slice(-2);
      if (n[n.length - 1] !== "0") return this.bulat(n) + "-an";
      if (akhir === "00" || n.length === 1) return this.bulat(n) + "an";
      return (depan ? this.bulat(depan + "00") + " " : "") + this.bulat(akhir) + "an";
    }, t);
    t = this.ganti("{B}([Bb]er|[Kk]e)-?([2-9]|1[0-9]){E}", (m) => m[1] + this.bulat(m[2]), t);
    return this.ganti("{B}([0-9]+)-?nya{E}", (m) => this.bulat(m[1]) + "nya", t);
  }

  ulang(t) {
    return this.ganti("{B}([A-Za-z][a-z]{2,})(?:2|²)-?(nya|an|annya|kan|lah|i|ku|mu|in)?{E}", (m) => {
      const awal = m[1];
      if (!/[aiueo]/.test(awal) || punya(this.satuan, awal.toLowerCase() + "2")) return m[0];
      const rendah = awal[0].toLowerCase() + awal.slice(1);
      let dasar = rendah;
      if (!this.dikenal.has(rendah)) {
        for (const depan of ["ber", "ter", "se", "ke", "di", "me", "pe"]) {
          const sisa = rendah.slice(depan.length);
          if (rendah.startsWith(depan) && this.dikenal.has(sisa)) {
            dasar = sisa;
            break;
          }
        }
      }
      return awal + "-" + dasar + (m[2] || "");
    }, t);
  }

  pecahan(t) {
    const kata = (a, b) => (b === 2 && a === 1 ? "setengah" : b === 4 && a === 1 ? "seperempat" : (a === 1 ? "seper" : this.bulat(a) + " per") + this.bulat(b));
    return this.ganti("{B}([0-9]+ )?([0-9]{1,3})/([0-9]{1,4}){E}(?![/-][0-9A-Za-z])", (m) => {
      const a = +m[2], b = +m[3];
      if (a >= b || !(b <= 10 || [12, 16, 100, 1000].includes(b)) || m[2][0] === "0") return m[0];
      return (m[1] ? this.bulat(m[1].trim()) + " " : "") + kata(a, b);
    }, t);
  }

  rentang(t) {
    t = this.ganti("{B}({N}(?: ?(?:%|{U}))?) ?– ?({N})(?![0-9A-Za-z]*-)", (m) => m[1] + " sampai " + m[2], t);
    return this.ganti("(?<![0-9A-Za-z-])({N}(?:%| ?{U})?) ?- ?({N})(?![0-9-]|[.,][0-9])", (m) => m[1] + " sampai " + m[2], t);
  }

  ukuran(t) {
    const nama = this.satuan;
    const min = (x) => (x ? "minus " : "");
    t = this.ganti("(?<![0-9A-Za-z.,])(-)?({N}) ?(°C|°F)", (m) => min(m[1]) + this.angka(m[2]) + " " + nama[m[3]], t);
    t = this.ganti("{B}({N}) ?({S})(?={E})(?!/)(?! ?(?:persen|%))", (m) => (!["K", "M", "T"].includes(m[2]) || m[0][m[0].length - 2] !== " " ? this.angka(m[1]) + " " + this.skala(m[2]) : m[0]), t);
    t = this.ganti("(?<![0-9A-Za-z.,])(-)?({N}) ?({U})((?:/[A-Za-z0-9]+)*){E}", (m) => {
      if (m[3].length === 1 && this.dekat(m, "konteks_kode", 1)) return m[0];
      const per = m[4] ? m[4].split("/").slice(1).map((b) => " per " + (punya(nama, b) ? nama[b] : b)).join("") : "";
      return min(m[1]) + this.angka(m[2]) + " " + nama[m[3]] + per;
    }, t);
    t = this.ganti("{B}({N}) ?[x×] ?({N})(?: ?[x×] ?({N}))?{E}", (m) => this.angka(m[1]) + " kali " + this.angka(m[2]) + (m[3] ? " kali " + this.angka(m[3]) : ""), t);
    t = this.ganti("{B}({N}) ?[xX×]{E}", (m) => this.angka(m[1]) + " kali", t);
    t = this.ganti("([0-9] ?%) ?\\+ ?(?=[0-9])", (m) => m[1] + " tambah ", t);
    t = this.ganti("(?<![0-9A-Za-z.,])(-)?({N}) ?%", (m) => min(m[1]) + this.angka(m[2]) + " persen", t);
    return this.ganti("(?<=[a-z])/(kg|g|gr|km|m|m2|cm|jam|menit|hari|bulan|tahun|orang|liter|l|L|ml|mL|dl|dL|kgBB|pcs|bungkus|malam|bln|thn|org|bh){E}", (m) => " per " + (punya(nama, m[1]) ? nama[m[1]] : m[1]), t);
  }

  matematika(t) {
    for (const [pola, kata] of [["≥ ?(?=[0-9])", "lebih dari atau sama dengan "], ["≤ ?(?=[0-9])", "kurang dari atau sama dengan "],
      ["> ?(?=[0-9])", "lebih dari "], ["< ?(?=[0-9])", "kurang dari "], ["± ?(?=[0-9])", "kurang lebih "], ["~ ?(?=[0-9])", "sekitar "]]) {
      t = this.ganti(pola, () => kata, t);
    }
    t = this.ganti("([0-9]) ?\\+ ?(?=[0-9])", (m) => m[1] + " tambah ", t);
    t = this.ganti("([0-9])\\+{E}", (m) => m[1] + " lebih", t);
    t = this.ganti("([0-9A-Za-z]) ?= ?(?=[0-9A-Za-z])", (m) => m[1] + " sama dengan ", t);
    return this.ganti(" ?& ?", () => " dan ", t);
  }

  campuran(t) {
    t = this.ganti("{B}(RT ?[0-9]+) ?/ ?(?=RW)", (m) => m[1] + ", ", t, true);
    t = this.ganti("(?<=[0-9A-Z])/(?=[0-9A-Z])", () => " garis miring ", t);
    t = this.ganti("{B}([0-9]+(?:\\.[0-9]+){2,}){E}", (m) => (m[1].match(this.p("^{N}$")) ? m[1] : m[1].split(".").map((b) => this.angka(b)).join(" titik ")), t);
    t = this.ganti("(?<=[A-Za-z])-(?=[0-9])", () => " ", t);
    t = this.ganti("(?<=[0-9])-(?=[A-Za-z])", () => " ", t);
    t = this.ganti("(?<=[A-Za-z])(?=[0-9])", () => " ", t);
    return this.ganti("(?<=[0-9])(?=[A-Za-z])", () => " ", t);
  }

  bilangan(t) {
    t = this.ganti("(^|[ (])-(?=[0-9])", (m) => m[1] + "minus ", t);
    t = this.ganti("{B}[0-9]{1,3}(?:,[0-9]{3}){2,}{E}", (m) => this.bulat(m[0].split(",").join("")), t);
    t = this.ganti("{B}(?<![0-9]\\.){N}(?![0-9]|\\.[0-9])", (m) => this.angka(m[0]), t);
    t = this.ganti("{B}([0-9]+)\\.([0-9]+)(?![0-9])", (m) => this.angka(m[1]) + " koma " + this.digit(m[2]), t);
    return this.ganti("[0-9]+", (m) => " " + this.angka(m[0]) + " ", t);
  }

  hurufBesar(t) {
    const kata = t.match(new RegExp("[" + HURUF + "]+", "g")) || [];
    const panjang = (daftar) => daftar.reduce((n, k) => n + k.length, 0);
    const teriak = kata.length >= 3 && panjang(kata.filter((k) => k === k.toUpperCase())) >= 0.7 * panjang(kata);
    t = this.ganti("(?<![{L}'])[A-Z]{2,}(?![{L}])", (m) => {
      const s = m[0], cara = punya(this.akronim, s) ? this.akronim[s] : null;
      if (cara === "eja") return this.eja(s);
      if (cara) return s;
      const kecil = s.toLowerCase();
      if (this.dikenal.has(kecil)) return !teriak && s.length < 3 ? this.eja(s) : kecil;
      const vokal = /[AIUEO]/.test(s);
      if (teriak && vokal) return kecil;
      if (s.length <= 3 || !vokal || /[^AIUEO]{4}|^[^AIUEO]{3}|[^AIUEO]{3}$/.test(s)) return this.eja(s);
      return s;
    }, t);
    t = this.ganti("{B}pH{E}", () => "pe ha", t);
    return this.ganti("(?<![{L}'0-9])([B-HJ-Zb-hj-z])(?![{L}'0-9])", (m) => this.eja(m[1]), t);
  }

  percakapan(t) {
    t = this.ganti("(?<![{L}'.])[A-Za-z][a-z]*(?![{L}])", (m) => {
      const s = m[0], besar = s[0] >= "A" && s[0] <= "Z", kecil = s[0].toLowerCase() + s.slice(1);
      const isi = punya(this.gaul, s) ? this.gaul[s] : besar && punya(this.gaul, kecil) ? this.gaul[kecil] : null;
      if (!isi) return s;
      return besar ? isi[0].toUpperCase() + isi.slice(1) : isi;
    }, t);
    return this.ganti("{B}[Ww][Kk](?:[Ww][Kk]?)+{E}", () => "wekaweka", t);
  }

  bersih(t) {
    t = this.ganti("{B}dan/atau{E}", () => "dan atau", t, true);
    t = this.ganti("(?<=[A-Za-z]) ?/ ?(?=[A-Za-z])", () => " atau ", t).split("–").join("—");
    t = t.replace(/([A-Za-z]{3,}) - ([A-Za-z]{3,})(?![A-Za-z])/g, (m, a, b) =>
      a.toLowerCase().endsWith(b.toLowerCase()) || b.toLowerCase().startsWith(a.toLowerCase()) ? a + "-" + b : m);
    t = t.replace(/ -{1,2} |--+/g, "—");
    t = this.ganti("([{L}])-(?![{L}])|(?<![{L}])-", (m) => (m[1] || "") + " ", t);
    const boleh = new RegExp("^[" + HURUF + " ,.?!;:\"'()—…-]$");
    t = [...t].map((c) => (boleh.test(c) ? c : " ")).join("");
    t = t.replace(/ +/g, " ").replace(/ +([,.?!;:)…])/g, "$1").replace(/\( +/g, "(").replace(/ ?— ?/g, "—");
    t = t.replace(/\( ?\)|""/g, "").replace(/([,;:])(?:[,;:])+/g, "$1");
    return t.replace(/ +/g, " ").trim();
  }

  normalkan(teks) {
    let t = this.pra(teks);
    for (const tahap of ["alamat", "singkat", "telepon", "uangkan", "tanggal", "jam", "banding", "urutan", "ulang", "pecahan", "rentang",
      "matematika", "ukuran", "campuran", "bilangan", "percakapan", "hurufBesar", "bersih"]) t = this[tahap](t);
    return t;
  }
}
