// Runs the model off the main thread. In: {jenis: "muat"} or {jenis: "ucap", nomor, ids, tekanan, suara, kecepatan}.
import * as ort from "./ort/ort.wasm.min.mjs";

ort.env.wasm.wasmPaths = new URL("./ort/", import.meta.url).href;
ort.env.wasm.numThreads = 1;      // more threads need headers that simple static hosts do not send
let sesi;

async function ambil(url, lapor) {
  const jawaban = await fetch(url);
  if (!jawaban.ok) throw new Error(`${url}: ${jawaban.status}`);
  const total = Number(jawaban.headers.get("x-ukuran") || jawaban.headers.get("content-length")) || 0;
  const pembaca = jawaban.body.getReader(), potongan = [];
  let sudah = 0;
  for (;;) {
    const { done, value } = await pembaca.read();
    if (done) break;
    potongan.push(value);
    sudah += value.length;
    if (total) lapor(Math.min(1, sudah / total));
  }
  return new Uint8Array(await new Blob(potongan).arrayBuffer());
}

function muat() {
  sesi ||= ambil("model.onnx", (bagian) => postMessage({ jenis: "unduh", bagian }))
    .then((isi) => ort.InferenceSession.create(isi, { executionProviders: ["wasm"] }))
    .catch((galat) => { sesi = undefined; throw galat; });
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
