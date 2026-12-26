// Runs the model off the main thread. In: {jenis: "muat"} or {jenis: "ucap", nomor, ids, tekanan, suara, kecepatan}.
import * as ort from "./ort/ort.wasm.min.mjs";

ort.env.wasm.wasmPaths = new URL("./ort/", import.meta.url).href;
ort.env.wasm.numThreads = 1;      // more threads need headers that simple static hosts do not send
const BESAR = __BESAR__;           // {simpanan, berkas: {model: bytes, engine: bytes}}, filled in by scripts/bangun_web.py
let sesi;

// Kept here and not by sw.js: on a first visit this worker starts before the service worker, and some hosts forbid the normal cache.
async function ambil(nama, tambah) {
  const simpanan = await self.caches?.open(BESAR.simpanan).catch(() => null);
  const ada = await simpanan?.match(nama);
  if (ada) return ada.arrayBuffer();
  const jawaban = await fetch(nama, { cache: "no-cache" });
  if (!jawaban.ok) throw new Error(`${nama}: ${jawaban.status}`);
  const pembaca = jawaban.body.getReader(), potongan = [];
  for (;;) {
    const { done, value } = await pembaca.read();
    if (done) break;
    potongan.push(value);
    tambah(value.length);
  }
  const isi = await new Blob(potongan).arrayBuffer();
  if (isi.byteLength !== BESAR.berkas[nama]) throw new Error(`${nama}: unduhan terputus`);
  await simpanan?.put(nama, new Response(isi)).catch(() => {});      // a full disk only costs the next visit
  return isi;
}

async function siapkan() {
  const total = Object.values(BESAR.berkas).reduce((a, b) => a + b);
  let sudah = 0;
  const tambah = (n) => postMessage({ jenis: "unduh", bagian: (sudah += n) / total });
  const [model, mesin] = await Promise.all(Object.keys(BESAR.berkas).map((n) => ambil(n, tambah)));
  for (const k of await self.caches?.keys().catch(() => []) ?? []) if (k.startsWith("besar-") && k !== BESAR.simpanan) caches.delete(k);
  ort.env.wasm.wasmBinary = await new Response(new Blob([mesin]).stream().pipeThrough(new DecompressionStream("gzip"))).arrayBuffer();
  return ort.InferenceSession.create(new Uint8Array(model), { executionProviders: ["wasm"] });
}

function muat() {
  sesi ||= siapkan().catch((galat) => { sesi = undefined; throw galat; });
  return sesi;
}

onmessage = async ({ data }) => {
  try {
    const model = await muat();
    if (data.jenis === "muat") return postMessage({ jenis: "siap" });
    const bulat = (isi) => new ort.Tensor("int64", BigInt64Array.from(isi, BigInt), [1, isi.length]);
    const satu = (x) => new ort.Tensor("float32", Float32Array.of(x), [1]);
    const { audio, durations } = await model.run({
      tokens: bulat(data.ids), stress: bulat(data.tekanan), voice: new ort.Tensor("int64", BigInt64Array.of(BigInt(data.suara)), [1]),
      speed: satu(data.kecepatan), pitch_shift: satu(0), pitch_range: satu(1),
    });
    const suara = Float32Array.from(audio.data);
    postMessage({ jenis: "audio", nomor: data.nomor, urutan: data.urutan, suara, durasi: Array.from(durations.data, Number) }, [suara.buffer]);
  } catch (galat) {
    postMessage({ jenis: "galat", nomor: data.nomor, pesan: String(galat?.message || galat) });
  }
};
