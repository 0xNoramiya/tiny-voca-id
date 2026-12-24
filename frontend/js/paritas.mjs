// Reads sentences from stdin, one per line, and prints one JSON line each: [normalised, words]. Used by tests/test_paritas.py.
import { readFileSync } from "node:fs";
import { Frontend } from "./index.mjs";

const f = new Frontend();
const out = [];
for (const baris of readFileSync(0, "utf8").split("\n")) {
  if (!baris) continue;
  const teks = f.normalkan(baris);
  out.push(JSON.stringify([teks, f.kata(teks)]));
}
process.stdout.write(out.join("\n") + "\n");
