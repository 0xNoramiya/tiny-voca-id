// tiny-voca-id front end for the browser and Node. No dependencies, no network.
//   import { Frontend } from "./index.mjs";
//   const f = new Frontend();  f.normalkan("Rp12.500");  f.kata("dua belas ribu");
import data from "../dist/data.mjs";
import { Normal } from "./normal.mjs";
import { Ucap } from "./ucap.mjs";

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
}
