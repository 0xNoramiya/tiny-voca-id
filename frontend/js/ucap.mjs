// Grapheme to phoneme. Mirror of frontend/python/tiny_voca_id/ucap.py: same order, same rules, same output.
// tests/test_paritas.py compares both on every corpus sentence.
const VOKAL = "aiueoéê";
const DUA = { ng: "ŋ", ny: "ɲ", sy: "ʃ", kh: "x" };
const DIFTONG = { ai: "aɪ", au: "aʊ", oi: "oɪ", "éi": "eɪ" };
const SATU = {
  a: "a", i: "i", u: "u", o: "o", "é": "e", "ê": "ə", b: "b", c: "tʃ", d: "d", f: "f", g: "ɡ", h: "h", j: "dʒ", k: "k", K: "k",
  l: "l", m: "m", n: "n", p: "p", q: "k", r: "r", s: "s", t: "t", v: "v", w: "w", y: "j", z: "z", "'": "ʔ",
};
export const VOKAL_FONEM = new Set(["a", "i", "u", "o", "e", "ə", "aɪ", "aʊ", "oɪ", "eɪ"]);
export const HURUF = "A-Za-zÀ-ÖØ-öø-ÿ";

const AWALAN = [];
for (const [m, r] of [["me", "mê"], ["pe", "pê"]]) {
  AWALAN.push([m + "nge", r + "ngê", "bcdglpstrwh", ""], [m + "ng", r + "ng", "aiueoghkx", ""], [m + "ng", r + "ng", "aiueo", "k"],
    [m + "ny", r + "ny", "aiueo", "s"], [m + "mper", r + "mpêr", "", ""], [m + "m", r + "m", "bfpv", ""],
    [m + "m", r + "m", "aiueo", "p"], [m + "n", r + "n", "cdjtsz", ""], [m + "n", r + "n", "aiueo", "t"],
    [m, r, m === "me" ? "lmnrwy" : "", ""]);
}
AWALAN.push(["diper", "dipêr", "", ""], ["keber", "kêbêr", "", ""], ["keter", "kêtêr", "", ""], ["kese", "kêsê", "", ""],
  ["ber", "bêr", "", ""], ["ter", "têr", "", ""], ["per", "pêr", "", ""], ["be", "bê", "r", ""], ["te", "tê", "r", ""],
  ["di", "di", "", ""], ["ke", "kê", "", ""], ["se", "sê", "", ""], ["nge", "ngê", "bcdglpstrwh", ""], ["ng", "ng", "aiueo", ""],
  ["ng", "ng", "aiueo", "k"], ["ny", "ny", "aiueo", "s"], ["ku", "ku", "", ""], ["kau", "kau", "", ""], ["maha", "maha", "", ""],
  ["pasca", "pasca", "", ""], ["antar", "antar", "", ""], ["non", "non", "", ""], ["pra", "pra", "", ""], ["anti", "anti", "", ""],
  ["multi", "multi", "", ""], ["super", "supêr", "", ""], ["sub", "sub", "", ""], ["inter", "intêr", "", ""],
  ["tuna", "tuna", "", ""], ["eks", "éks", "", ""], ["re", "ré", "", ""], ["pel", "pêl", "a", ""]);
const AKHIRAN = ["kan", "an", "i", "nya", "ku", "mu", "lah", "kah", "pun", "in", "wan", "wati", "isme", "isasi", "tah"];
const AKHIR = { isme: "ismê" };
const JARANG = new Set(["in", "wan", "wati", "isme", "isasi", "tah"]);
const LAZIM_AWALAN = [["memper", "mêmpêr"], ["diper", "dipêr"], ["diber", "dibêr"], ["keber", "kêbêr"], ["keter", "kêtêr"], ["berke", "bêrkê"],
  ["pember", "pêmbêr"], ["member", "mêmbêr"], ["meng", "mêng"], ["meny", "mêny"], ["mem", "mêm"], ["men", "mên"], ["me", "mê"],
  ["peng", "pêng"], ["peny", "pêny"], ["pem", "pêm"], ["pen", "pên"], ["per", "pêr"], ["pe", "pê"], ["ber", "bêr"], ["ter", "têr"],
  ["ke", "kê"], ["se", "sê"]];
const GANTI = [["sch", "s"], ["ph", "f"], ["th", "t"], ["ck", "K"], ["ch", "c"], ["qu", "ku"], ["sh", "sy"], ["ee", "i"], ["oo", "u"]];

const punya = (o, k) => Object.prototype.hasOwnProperty.call(o, k);
const jumlahVokal = (s) => (s.match(/[aiueoéê]/g) || []).length;
const banding = (a, b) => (a < b ? -1 : a > b ? 1 : 0);

// What surrounds the e at position i, most specific first. The vowels to its right are already decided (é or ê).
function konteksE(huruf, i) {
  const kiri = "##" + huruf.slice(0, i).join(""), kanan = huruf.slice(i + 1).join("") + "###";
  const vokal = kanan.match(/[aiueoéê]/g) || [];
  const n = kanan.match(/^[^aiueoéê#]*/)[0].length, v = vokal[0] || "#", sisa = Math.min(vokal.length, 2);
  const [k1, k2, a2, a3] = [kiri.slice(-1), kiri.slice(-2), kanan.slice(0, 2), kanan.slice(0, 3)];
  return [`a${k2}|${a3}`, `b${k1}|${a3}`, `c${a3}`, `d${k2}|${a2}`, `e${k1}|${a2}`, `f${a2}|${sisa}`, `g${k1}|${n}${v}${sisa}`, `h${n}${v}${sisa}`,
    `i${k1}|${kanan[0]}`, `j${sisa}`];
}

export class Ucap {
  constructor(data) {
    this.leksikon = data.leksikon;
    this.akar = new Set(data.akar);
    this.homograf = data.homograf;
    this.akronim = data.akronim;
    this.huruf = data.huruf_baca;
    this.fungsi = new Set(data.aturan.fungsi);
    this.tebakan = new Map(data.tebakan.map((x, i) => [x.slice(0, -1), [i, x.slice(-1)]]));
    this.cache = new Map();
    this.ingat = new Map();
  }

  bersih(kata) {
    let out = "";
    for (const c of kata.toLowerCase().normalize("NFC")) {
      if (c === "é" || c === "ê" || (c >= "a" && c <= "z") || c === "'") out += c;
      else if (c === "è") out += "é";
      else for (const x of c.normalize("NFD")) if (x >= "a" && x <= "z") out += x;
    }
    return out.replace(/^'+|'+$/g, "");
  }

  dasar(kata) {
    if (punya(this.leksikon, kata)) return this.leksikon[kata];
    if (punya(this.homograf, kata)) return this.homograf[kata][this.homograf[kata].length - 1][0];
    return this.akar.has(kata) ? this.ejaan(kata) : null;
  }

  ejaan(kata, berawalan = false) {
    for (const [a, b] of GANTI) kata = kata.split(a).join(b);
    const inti = kata.match(/ai|au|oi|[aiueoéê]/g) || [];
    let out = "";
    for (let i = 0; i < kata.length;) {
      const dua = kata.slice(i, i + 2);
      if (dua === "ai" || dua === "au" || dua === "oi") {
        out += i + 2 === kata.length && (inti.length > 1 || berawalan) ? dua : dua[0] + "." + dua[1];
        i += 2;
      } else out += kata[i++];
    }
    return out;
  }

  imbuhan(kata, dalam = 0) {
    const kunci = kata + "/" + dalam;
    if (this.ingat.has(kunci)) return this.ingat.get(kunci);
    const hasil = [];
    this.ingat.set(kunci, hasil);
    const dasar = this.dasar(kata);
    if (dasar !== null) hasil.push([0, dasar]);
    if (dalam >= 4 || kata.length < 4) return hasil;
    for (const akhiran of AKHIRAN) {
      if (kata.endsWith(akhiran) && kata.length - akhiran.length >= 2) {
        for (const [biaya, r] of this.imbuhan(kata.slice(0, -akhiran.length), dalam + 1)) {
          hasil.push([biaya + (JARANG.has(akhiran) ? 20 : 10), r + "+" + (AKHIR[akhiran] || akhiran)]);
        }
      }
    }
    for (const [tulis, baca, boleh, luluh] of AWALAN) {
      if (!kata.startsWith(tulis) || kata.length - tulis.length < 2) continue;
      const sisa = kata.slice(tulis.length);
      if (boleh && !boleh.includes(sisa[0])) continue;
      for (const [biaya, r] of this.imbuhan(luluh + sisa, dalam + 1)) {
        hasil.push([biaya + (luluh ? 11 : 10), baca + (luluh ? r.slice(1) : r)]);
      }
    }
    return hasil;
  }

  tebak(kata) {
    let depan = "", akhir = "";
    for (const [tulis, baca] of LAZIM_AWALAN) {
      const sisa = kata.slice(tulis.length);
      if (kata.startsWith(tulis) && (sisa.match(/[aiueoéê]/g) || []).length >= 2) {
        depan = baca;
        kata = sisa;
        break;
      }
    }
    for (const a of ["nya", "kan", "lah", "kah"]) {
      if (kata.endsWith(a) && jumlahVokal(kata.slice(0, -3)) >= 2) {
        kata = kata.slice(0, -3);
        akhir = "+" + a;
        break;
      }
    }
    if (!kata.includes("e")) return [depan + this.ejaan(kata, !!depan) + akhir, "imbuhan"];
    const out = [...kata];
    for (let i = out.length - 1; i >= 0; i--) {
      if (out[i] !== "e") continue;
      const ada = konteksE(out, i).filter((k) => this.tebakan.has(k)).map((k) => this.tebakan.get(k));
      out[i] = ada.reduce((x, y) => (y[0] < x[0] ? y : x))[1];
    }
    return [depan + this.ejaan(out.join(""), !!depan) + akhir, "tebakan"];
  }

  caraBaca(kata, kiri = [], kanan = [], besar = false, akronim = false) {
    const k = this.bersih(kata);
    if (!k) return ["", "kosong"];
    const K = k.toUpperCase();
    if (akronim && punya(this.akronim, K) && this.akronim[K] !== "eja" && this.akronim[K] !== "kata") return [this.akronim[K], "akronim"];
    if (punya(this.huruf, k)) return [this.huruf[k], "huruf"];
    if (/[éê]/.test(k)) return [this.ejaan(k.replace(/e/g, "ê")), "tanda"];
    if (punya(this.homograf, k)) {
      for (const [baca, dKiri, dKanan] of this.homograf[k]) {
        if (!dKiri.length && !dKanan.length) return [baca, "homograf"];
        if (kiri.some((x) => dKiri.includes(x)) || kanan.some((x) => dKanan.includes(x)) || (besar && dKiri.includes("^"))) return [baca, "homograf"];
      }
    }
    if (!this.cache.has(k)) this.cache.set(k, this.cari(k));
    return this.cache.get(k);
  }

  cari(k) {
    if (punya(this.leksikon, k)) return [this.leksikon[k], "leksikon"];
    const polos = k.replace(/'/g, "");
    if (punya(this.leksikon, polos)) return [this.leksikon[polos], "leksikon"];
    const e = (s) => s.split("ê").length - 1;
    const bacaan = [...this.imbuhan(polos)].sort((a, b) => a[0] - b[0] || e(b[1]) - e(a[1]) || banding(a[1], b[1]));
    if (bacaan.length) return [bacaan[0][1], bacaan[0][0] ? "imbuhan" : "leksikon"];
    if (polos.includes("e")) return this.tebak(polos);
    return [this.ejaan(k), "aturan"];
  }

  fonem(s, kata = "") {
    const out = [];
    for (let i = 0; i < s.length;) {
      const c = s[i], dua = s.slice(i, i + 2), berikut = s[i + 1] || "";
      if (c === "." || c === "+") {
        if (c === "+" && i && berikut && ["ai", "au", "oi"].includes(s[i - 1] + berikut)) {
          i += 1;
          out.push(SATU[berikut]);
        }
        i += 1;
        continue;
      }
      if (punya(DIFTONG, dua)) { out.push(DIFTONG[dua]); i += 2; continue; }
      if (punya(DUA, dua)) { out.push(DUA[dua]); i += 2; continue; }
      if (c === "x") out.push(...(i ? ["k", "s"] : ["s"]));
      else if (c === "n" && berikut && "kKg".includes(berikut)) out.push("ŋ");
      else if (c === "k" && i && VOKAL.includes(s[i - 1]) && (berikut === "" || (berikut === "+" && !(s[i + 2] && VOKAL.includes(s[i + 2]))))) out.push("ʔ");
      else if (punya(SATU, c) && !(berikut === c && !VOKAL.includes(c))) out.push(SATU[c]);
      i += 1;
    }
    const rapi = [];
    for (const p of out) {
      const akhir = rapi[rapi.length - 1];
      const vokal = VOKAL_FONEM.has(p);
      if (rapi.length && vokal && (akhir === "ə" || (akhir === "a" && (p === "a" || p === "aɪ" || p === "aʊ")))) rapi.push("ʔ");
      if (rapi.length && p === rapi[rapi.length - 1] && !vokal) continue;
      rapi.push(p);
    }
    const inti = [];
    rapi.forEach((p, j) => { if (VOKAL_FONEM.has(p)) inti.push(j); });
    let tekanan = -1;
    if (inti.length === 1) tekanan = this.fungsi.has(kata) || rapi[inti[0]] === "ə" ? -1 : inti[0];
    else if (inti.length) tekanan = rapi[inti[inti.length - 2]] !== "ə" ? inti[inti.length - 2] : inti[inti.length - 1];
    return rapi.map((p, j) => [p, j === tekanan ? 1 : 0]);
  }

  potong(teks) {
    return teks.match(new RegExp("[" + HURUF + "']+", "g")) || [];
  }

  jelaskan(teks) {
    const kata = this.potong(teks).filter((k) => this.bersih(k));
    const rendah = kata.map((k) => this.bersih(k));
    return kata.map((k, i) => {
      const besar = i > 0 && k[0] === k[0].toUpperCase() && k[0] !== k[0].toLowerCase();
      const akronim = k.length > 1 && k === k.toUpperCase() && k !== k.toLowerCase();
      const [baca, sumber] = this.caraBaca(k, rendah.slice(Math.max(0, i - 3), i), rendah.slice(i + 1, i + 4), besar, akronim);
      return [k, baca, sumber, baca.split(" ").map((b) => this.fonem(b, rendah[i]))];
    });
  }

  kata(teks) {
    return this.jelaskan(teks).flatMap(([, , , bagian]) => bagian.filter((f) => f.length));
  }
}
