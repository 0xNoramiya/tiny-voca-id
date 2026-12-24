// tiny-voca-id front end for the browser and Node. No dependencies, no network.
//   import { Frontend } from "./index.mjs";
//   const f = new Frontend();  f.normalkan("Rp12.500");  f.kata("dua belas ribu");
import data from "../dist/data.mjs";
import { Normal } from "./normal.mjs";
import { Ucap } from "./ucap.mjs";

export { kalimat, token } from "./tokenisasi.mjs";

export class Frontend {
  constructor(isi = data) {
    this.normal = new Normal(isi);
    this.ucap = new Ucap(isi);
  }

  normalkan(teks) {
    return this.normal.normalkan(teks);
  }

  kata(potongan) {
    return this.ucap.kata(potongan);
  }

  // Read `kata` as `baca` from now on, written as in the lexicon: é as in enak, ê as in besar.
  ajari(kata, baca) {
    if (!/^[a-dfi-zghéêK.' ]+$/.test(baca)) throw new Error("Huruf kecil saja, dan setiap e ditulis é (enak) atau ê (besar).");
    const u = this.ucap, k = u.bersih(kata);
    const tanpa = (o, x) => Object.fromEntries(Object.entries(o).filter(([y]) => y !== x));
    u.homograf = tanpa(u.homograf, k);
    u.huruf = tanpa(u.huruf, k);
    u.akronim = tanpa(u.akronim, k.toUpperCase());
    u.leksikon = { ...u.leksikon, [k]: baca };
    u.cache.clear();
    u.ingat.clear();
  }
}
