// Reads sentences from stdin, one per line, and prints one JSON line each: [normalised, words, sentences, tokens]. Used by tests/test_paritas.py.
import { readFileSync } from "node:fs";
import { Frontend, kalimat, token } from "./index.mjs";

const simbol = JSON.parse(process.argv[2]);
const f = new Frontend();
const out = [];
for (const baris of readFileSync(0, "utf8").split("\n")) {
  if (!baris) continue;
  const teks = f.normalkan(baris);
  out.push(JSON.stringify([teks, f.kata(teks), kalimat(teks), token(teks, (p) => f.kata(p), simbol)]));
}
process.stdout.write(out.join("\n") + "\n");
