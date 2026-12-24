import { Frontend, kalimat, token } from "./depan/js/index.mjs";
import { potongan, rapikan } from "./depan/js/tokenisasi.mjs";

const REPO = "https://github.com/0xNoramiya/tiny-voca-id";
const SUARA = [["PR1", "Perempuan"], ["LK1", "Laki-laki"], ["AP1", "Anak perempuan"], ["AL1", "Anak laki-laki"]];
const JEDA = 0.2;                 // seconds between two sentences
const $ = (id) => document.getElementById(id);
const info = await (await fetch("model.json")).json();
const depan = new Frontend();
const pekerja = new Worker("pekerja.mjs", { type: "module" });

let bacaan = [];                  // sentences: { ids, tekanan, awal: [index of a word's first token], tombol: [button of that word] }
let pilihan = null;               // the word that is being corrected
let putar = null;                 // the current playback
let nomor = 0;
let model = "belum";

// ------------------------------------------------------------------------------------------------- the reading
function susun() {
  const wadah = $("kata"), isi = [];
  bacaan = [];
  for (const baris of $("teks").value.split("\n")) {
    for (const k of kalimat(depan.normalkan(baris))) {
      const [ids, tekanan] = token(k, (p) => depan.kata(p), info.symbols);
      if (!ids.length) continue;
      const tombol = [];
      for (const [tanda, p] of potongan(rapikan(k))) {
        if (tanda) { isi.push(p); continue; }
        if (isi.length && !/[("'—]$/.test(isi.at(-1).textContent ?? isi.at(-1))) isi.push(" ");
        let letak = 0;
        for (const [kata, baca, sumber, bagian] of depan.ucap.jelaskan(p)) {
          const di = p.indexOf(kata, letak);
          isi.push(p.slice(letak, di));
          letak = di + kata.length;
          const b = document.createElement("button");
          b.type = "button";
          b.textContent = kata;
          b.tabIndex = -1;
          b.dataset.baca = baca.replaceAll("+", "");
          b.setAttribute("aria-expanded", "false");
          b.setAttribute("aria-controls", "perbaiki");
          if (sumber === "tebakan") b.className = "tebakan";
          isi.push(b);
          bagian.filter((f) => f.length).forEach(() => tombol.push(b));
        }
        isi.push(p.slice(letak));
      }
      isi.push(" ");
      const awal = [];            // a word starts at the first sound after an edge, a space or a punctuation mark
      ids.forEach((id, i) => {
        const bunyi = (x) => x > info.symbols.indexOf("…");
        if (bunyi(id) && !bunyi(ids[i - 1])) awal.push(i);
      });
      bacaan.push({ ids, tekanan, awal, tombol });
    }
  }
  wadah.replaceChildren(...isi);
  const semua = wadah.querySelectorAll("button");
  wadah.classList.toggle("panjang", semua.length > 28);
  if (semua.length) semua[0].tabIndex = 0;
  else wadah.textContent = "Belum ada tulisan yang bisa dibaca.";
  $("ucapkan").disabled = !semua.length;
}

$("kata").addEventListener("keydown", (e) => {        // one tab stop, arrow keys inside
  const semua = [...$("kata").querySelectorAll("button")], di = semua.indexOf(document.activeElement);
  const ke = { ArrowRight: di + 1, ArrowDown: di + 1, ArrowLeft: di - 1, ArrowUp: di - 1, Home: 0, End: semua.length - 1 }[e.key];
  if (di < 0 || ke === undefined || !semua[ke]) return;
  e.preventDefault();
  semua[di].tabIndex = -1;
  semua[ke].tabIndex = 0;
  semua[ke].focus();
});

// ------------------------------------------------------------------------------------------------- speaking
function status(teks, salah = false) {
  $("status").textContent = teks;
  $("status").classList.toggle("salah", salah);
}

function berhenti() {
  if (!putar) return;
  putar.sumber.forEach((s) => { s.onended = null; try { s.stop(); } catch { /* not started yet */ } });
  cancelAnimationFrame(putar.bingkai);
  document.querySelector("#kata .bunyi")?.classList.remove("bunyi");
  putar.konteks.close();
  putar = null;
  $("ucapkan").textContent = "Ucapkan";
}

function ucapkan(isi, selesai) {
  berhenti();
  const konteks = new AudioContext({ sampleRate: info.sample_rate });
  konteks.resume();               // inside the tap, or phones stay silent
  const kecepatan = Number($("kecepatan").value), suara = info.voices.indexOf(document.querySelector("[name=suara]:checked").value);
  putar = { nomor: ++nomor, isi, konteks, sumber: [], kata: [], audio: [], berikut: 0, mulai: 0, selesai, kirim(urutan) {
    pekerja.postMessage({ jenis: "ucap", nomor: this.nomor, urutan, ids: isi[urutan].ids, tekanan: isi[urutan].tekanan, suara, kecepatan });
  } };
  $("ucapkan").textContent = "Berhenti";
  $("simpan").disabled = true;
  status(model === "siap" ? "Menyiapkan suara" : "Memuat model");
  putar.kirim(0);
}

function sorot() {
  if (!putar) return;
  const kini = putar.konteks.currentTime;
  const aktif = putar.kata.find((k) => kini >= k.dari && kini < k.sampai)?.tombol;
  const lama = document.querySelector("#kata .bunyi");
  if (lama !== aktif) {
    lama?.classList.remove("bunyi");
    if (aktif?.isConnected) aktif.classList.add("bunyi");
  }
  putar.bingkai = requestAnimationFrame(sorot);
}

function terima({ urutan, suara, durasi }) {
  const p = putar, { konteks } = p, { awal, tombol } = p.isi[urutan];
  const penyangga = konteks.createBuffer(1, suara.length, info.sample_rate);
  penyangga.copyToChannel(suara, 0);
  const sumber = konteks.createBufferSource();
  sumber.buffer = penyangga;
  sumber.connect(konteks.destination);
  const dari = Math.max(p.berikut, konteks.currentTime + 0.05);
  sumber.start(dari);
  p.sumber.push(sumber);
  p.audio.push(suara);
  p.berikut = dari + penyangga.duration + JEDA;
  const waktu = [0];
  durasi.forEach((d) => waktu.push(waktu.at(-1) + d * info.hop / info.sample_rate));
  awal.forEach((t, i) => {
    let akhir = t;
    while (akhir < p.isi[urutan].ids.length && p.isi[urutan].ids[akhir] > info.symbols.indexOf("…")) akhir++;
    p.kata.push({ dari: dari + waktu[t], sampai: dari + waktu[akhir], tombol: tombol[i] });
  });
  if (urutan === 0) { status("Berbicara"); sorot(); }
  if (urutan + 1 < p.isi.length) return p.kirim(urutan + 1);
  sumber.onended = () => {
    const { audio, selesai } = p;
    berhenti();
    status("Selesai");
    selesai?.(audio);
  };
}

pekerja.onmessage = ({ data }) => {
  if (data.jenis === "unduh") {
    if (putar) status(data.bagian < 1 ? `Mengunduh model, ${Math.floor(data.bagian * 10) * 10}%` : "Menyiapkan model");
  } else if (data.jenis === "galat") {
    if (putar?.nomor !== data.nomor) return;
    berhenti();
    console.error(data.pesan);
    status(navigator.onLine ? "Suara gagal dibuat. Muat ulang halaman ini, lalu coba lagi." : "Model belum tersimpan di perangkat ini. Sambungkan internet sekali, lalu coba lagi.", true);
  } else if (data.jenis === "audio") {
    model = "siap";
    if (putar?.nomor === data.nomor) terima(data);
  }
};

// ------------------------------------------------------------------------------------------------- the form
let rekaman = null;
$("formulir").addEventListener("submit", (e) => {
  e.preventDefault();
  if (putar) { berhenti(); return status("Dihentikan"); }
  susun();
  if (bacaan.length) ucapkan(bacaan, (audio) => { rekaman = audio; $("simpan").disabled = false; });
});
$("teks").addEventListener("input", () => { berhenti(); tutup(); susun(); status(""); $("simpan").disabled = true; });
$("teks").addEventListener("keydown", (e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) $("formulir").requestSubmit(); });
$("kecepatan").addEventListener("input", (e) => { $("nilai").textContent = `${Number(e.target.value).toLocaleString("id")}×`; });
$("simpan").addEventListener("click", () => {
  const jeda = Math.round(JEDA * info.sample_rate), panjang = rekaman.reduce((n, a) => n + a.length + jeda, -jeda);
  const isi = new DataView(new ArrayBuffer(44 + 2 * panjang)), tulis = (di, s) => [...s].forEach((c, i) => isi.setUint8(di + i, c.charCodeAt(0)));
  tulis(0, "RIFF"); isi.setUint32(4, 36 + 2 * panjang, true); tulis(8, "WAVEfmt "); isi.setUint32(16, 16, true); isi.setUint16(20, 1, true); isi.setUint16(22, 1, true);
  isi.setUint32(24, info.sample_rate, true); isi.setUint32(28, 2 * info.sample_rate, true); isi.setUint16(32, 2, true); isi.setUint16(34, 16, true);
  tulis(36, "data"); isi.setUint32(40, 2 * panjang, true);
  let di = 44;
  for (const a of rekaman) {
    for (const x of a) { isi.setInt16(di, Math.max(-1, Math.min(1, x)) * 32767, true); di += 2; }
    di += 2 * jeda;
  }
  const tautan = document.createElement("a");
  tautan.href = URL.createObjectURL(new Blob([isi], { type: "audio/wav" }));
  tautan.download = "tiny-voca-id.wav";
  tautan.click();
  setTimeout(() => URL.revokeObjectURL(tautan.href), 10000);
});

// ------------------------------------------------------------------------------------------------- correcting a word
function tutup() {
  pilihan?.setAttribute("aria-expanded", "false");
  pilihan = null;
  $("perbaiki").hidden = true;
}

function perbarui() {
  const kata = pilihan.textContent, seharusnya = $("seharusnya").value.trim();
  $("laporkan").href = `${REPO}/issues/new?` + new URLSearchParams({
    template: "kata-salah.yml", title: `Salah baca: ${kata.toLowerCase()}`, kata: kata.toLowerCase(), dibaca: pilihan.dataset.baca, seharusnya,
  });
}

$("kata").addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  if (b === pilihan) return tutup();
  tutup();
  pilihan = b;
  b.setAttribute("aria-expanded", "true");
  $("kata-pilihan").textContent = `“${b.textContent}” sekarang dibaca “${b.dataset.baca}”`;
  $("seharusnya").value = b.dataset.baca;
  $("salah").textContent = "";
  $("perbaiki").hidden = false;
  perbarui();
  $("kata-pilihan").focus();
});
$("seharusnya").addEventListener("input", () => { $("salah").textContent = ""; perbarui(); });
for (const b of document.querySelectorAll("[data-sisip]")) {
  b.addEventListener("click", () => {
    const m = $("seharusnya");
    m.setRangeText(b.dataset.sisip, m.selectionStart, m.selectionEnd, "end");
    m.focus();
    perbarui();
  });
}
$("perbaiki").addEventListener("submit", (e) => {
  e.preventDefault();
  const kata = pilihan.textContent, asal = pilihan.dataset.baca, urutan = [...$("kata").querySelectorAll("button")].indexOf(pilihan);
  try {
    depan.ajari(kata, $("seharusnya").value.trim());
  } catch (galat) {
    return void ($("salah").textContent = galat.message);
  }
  susun();
  pilihan = $("kata").querySelectorAll("button")[urutan];
  pilihan.dataset.baca = asal;             // the report names the reading we ship, not the one just tried
  pilihan.setAttribute("aria-expanded", "true");
  const satu = new Set([pilihan]);
  const [ids, tekanan] = token(kata, (p) => depan.kata(p), info.symbols);
  ucapkan([{ ids, tekanan, awal: [1], tombol: [...satu] }]);
});
$("tutup").addEventListener("click", () => { const b = pilihan; tutup(); b.focus(); });

// ------------------------------------------------------------------------------------------------- start
const ada = info.voices.map((v) => SUARA.find(([id]) => id === v) || [v, v]);
$("suara").innerHTML = ada.map(([id, nama], i) => `<label><input type="radio" name="suara" value="${id}"${i ? "" : " checked"}>${nama}</label>`).join("");
susun();
if (info.unduhan) status(`Pertama kali, sekitar ${info.unduhan} MB diunduh. Setelah itu bisa tanpa internet.`);
if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js");
