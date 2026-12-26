// Keeps the small files of the page on the device, so that it works without a network after the first visit. pekerja.mjs keeps the
// model and the engine, and deletes their old copies: a page of the old version may still need them. The constants are filled in by
// scripts/bangun_web.py. A new version replaces the small files at once.
const VERSI = "__VERSI__", BERKAS = __BERKAS__;

self.addEventListener("install", (e) => e.waitUntil(caches.open(VERSI).then((c) => c.addAll(BERKAS.map((b) => new Request(b, { cache: "no-cache" })))).then(() => self.skipWaiting())));
self.addEventListener("activate", (e) => e.waitUntil(caches.keys()
  .then((semua) => Promise.all(semua.filter((k) => k !== VERSI && !k.startsWith("besar-")).map((k) => caches.delete(k)))).then(() => self.clients.claim())));
self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.origin !== location.origin || url.pathname.includes("/dengar/")) return;
  // ignoreVary: with "Vary: Origin" from the host, Chromium would not find the scripts and the font
  e.respondWith(caches.open(VERSI).then((c) => c.match(e.request, { ignoreSearch: true, ignoreVary: true })).then((ada) => ada || fetch(e.request)));
});
