// Keeps every file of the page on the device, so that it works without a network after the first visit.
// VERSI and BERKAS are filled in by scripts/bangun_web.py. A new version replaces the old files at once.
const VERSI = "__VERSI__", BERKAS = __BERKAS__;

self.addEventListener("install", (e) => e.waitUntil(caches.open(VERSI).then((c) => c.addAll(BERKAS)).then(() => self.skipWaiting())));
self.addEventListener("activate", (e) => e.waitUntil(caches.keys()
  .then((semua) => Promise.all(semua.filter((k) => k !== VERSI).map((k) => caches.delete(k)))).then(() => self.clients.claim())));
self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.origin !== location.origin || url.pathname.includes("/dengar/")) return;
  e.respondWith(caches.open(VERSI).then(async (c) => {
    const ada = await c.match(e.request, { ignoreSearch: true });
    if (ada) return ada;
    const jawaban = await fetch(e.request);
    if (jawaban.ok) e.waitUntil(c.put(e.request, jawaban.clone()));
    return jawaban;
  }));
});
