// Service worker: rende il sito installabile e leggibile senza rete.
// File del sito e lezioni: prima la rete (così gli aggiornamenti arrivano subito), poi la copia salvata.
// Immagini di Wikimedia: prima la copia salvata (non cambiano mai). Audio e GitHub: mai salvati.
const CACHE = "superhuman-v3", IMMAGINI = "superhuman-img-v1";
const BASE = ["./", "index.html", "app.js", "style.css", "manifest.webmanifest", "icona.svg",
  "dati/indice.json", "dati/flashcard.json", "dati/parole.json", "dati/config.json", "dati/quiz.json"];
// i dati personali (dati/utenti/<nome>/) si salvano la prima volta che il profilo apre il sito

self.addEventListener("install", e => {
  e.waitUntil(caches.open(CACHE).then(c => Promise.all(BASE.map(u => c.add(u).catch(() => {})))).then(() => self.skipWaiting()));
});
self.addEventListener("activate", e => {
  e.waitUntil(caches.keys().then(k => Promise.all(k.filter(n => n !== CACHE && n !== IMMAGINI).map(n => caches.delete(n))))
    .then(() => self.clients.claim()));
});

async function primaLaRete(req) {
  const cache = await caches.open(CACHE);
  try {
    const r = await fetch(new Request(req, { cache: "no-cache" }));   // chiede sempre al server se c'è una versione nuova
    if (r.ok) cache.put(req, r.clone());
    return r;
  } catch (err) {
    const salvata = await cache.match(req, { ignoreSearch: true });
    if (salvata) return salvata;
    if (req.mode === "navigate") return cache.match("index.html");
    throw err;
  }
}
async function primaLaCopia(req) {
  const cache = await caches.open(IMMAGINI);
  const salvata = await cache.match(req);
  if (salvata) return salvata;
  const r = await fetch(req);
  if (r.ok || r.type === "opaque") cache.put(req, r.clone());
  return r;
}

self.addEventListener("fetch", e => {
  const req = e.request, url = new URL(req.url);
  if (req.method !== "GET") return;
  if (url.origin === location.origin) {
    if (/\.(mp3|ogg)$/.test(url.pathname)) return;   // gli audio sono grandi: solo dalla rete
    e.respondWith(primaLaRete(req));
  } else if (url.hostname === "upload.wikimedia.org") {
    e.respondWith(primaLaCopia(req));
  }
});

// la pagina chiede di salvare in anticipo le lezioni dei prossimi giorni, con le loro immagini
self.addEventListener("message", e => {
  if (!e.data || e.data.tipo !== "salva") return;
  e.waitUntil((async () => {
    const cache = await caches.open(CACHE), img = await caches.open(IMMAGINI);
    for (const pagina of e.data.pagine || []) {
      const url = new URL(pagina, self.registration.scope).href;
      let testo;
      try {
        const r = await fetch(url, { cache: "no-cache" });
        if (!r.ok) continue;
        testo = await r.clone().text();
        await cache.put(url, r);
      } catch { continue; }
      for (const [, src] of testo.matchAll(/!\[[^\]]*\]\((\S+?)\)/g)) {
        const u = new URL(src, url);
        const esterna = u.origin !== location.origin;
        const dove = esterna ? img : cache;
        if (await dove.match(u.href)) continue;
        try { await dove.put(u.href, await fetch(u.href, esterna ? { mode: "no-cors" } : {})); } catch {}
      }
    }
  })());
});
