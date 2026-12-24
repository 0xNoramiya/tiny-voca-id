// Normalised text to the numbers the model reads. Mirror of frontend/python/tiny_voca_id/tokenisasi.py.
export const TANDA = new Set(",.?!;:\"'()—…");
export const PANJANG = 160;
const KUTIP = { "‘": "'", "’": "'", "‚": "'", "‛": "'", "`": "'", "´": "'", "“": '"', "”": '"', "„": '"', "‟": '"', "«": '"', "»": '"', "–": "—", "―": "—", "[": "(", "{": "(", "]": ")", "}": ")" };
const HURUF = /^\p{L}$/u, ANGKA = /^\p{Nd}$/u, ALNUM = /^[\p{L}\p{N}]$/u;

export function rapikan(teks) {
  return teks.normalize("NFKC").replace(/[‘’‚‛`´“”„‟«»–―[{\]}]/g, (c) => KUTIP[c]).replace(/\.{3,}/g, "…").replace(/-{2,}|\s-\s/g, "—").replace(/\s+/g, " ").trim();
}

export function potongan(teks) {
  const out = [], c = [...teks];
  let isi = "";
  const simpan = () => { if (isi.trim()) out.push([false, isi.trim()]); isi = ""; };
  c.forEach((x, i) => {
    const kiri = c[i - 1] || "", kanan = c[i + 1] || "";
    if (!TANDA.has(x) || (x === "'" && ALNUM.test(kiri) && ALNUM.test(kanan)) || (".,:".includes(x) && ANGKA.test(kiri) && ANGKA.test(kanan))
        || (x === "." && HURUF.test(kiri) && HURUF.test(kanan))) { isi += x; return; }
    simpan();
    out.push([true, x]);
  });
  simpan();
  return out;
}

export function token(teks, kata, simbol) {
  const nomor = new Map(simbol.map((s, i) => [s, i]));
  const urut = ["<bos>"], tekanan = [0];
  let bunyi = false;
  const akhir = () => urut[urut.length - 1];
  for (const [tanda, isi] of potongan(rapikan(teks))) {
    if (tanda) {
      if (akhir() !== isi) { urut.push(isi); tekanan.push(0); }
      continue;
    }
    for (const w of kata(isi)) {
      if (!TANDA.has(akhir()) && akhir() !== "<bos>") { urut.push("<sp>"); tekanan.push(0); }
      for (const [fonem, t] of w) { urut.push(nomor.has(fonem) ? fonem : "<unk>"); tekanan.push(t); bunyi = true; }
    }
  }
  return bunyi ? [[...urut, "<eos>"].map((s) => nomor.get(s)), [...tekanan, 0]] : [[], []];
}

export function kalimat(teks) {
  const out = [];
  for (let isi of teks.split(/(?<=[.?!…])["')]*\s+/)) {
    isi = isi.trim();
    while (isi.length > PANJANG) {
      const depan = isi.slice(0, PANJANG);
      const batas = Math.max(...[", ", "; ", ": ", " — "].map((x) => depan.lastIndexOf(x) + 1)) || depan.lastIndexOf(" ") + 1 || PANJANG;
      out.push(isi.slice(0, batas).trim());
      isi = isi.slice(batas).trim();
    }
    if (isi) out.push(isi);
  }
  return out;
}
