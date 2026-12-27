/* Superhuman: dashboard statica. Legge dati/*.json generati da scripts/build_site.py */
"use strict";

const S = { lezioni: [], aree: {}, prog: {}, cards: [], parole: {}, ricerca: null, tempo: null, luoghi: null, filtroTempo: "tutte", filtro: "tutte", cerca: "" };
const GIORNI = ["Lun", "Mar", "Mer", "Gio", "Ven", "Sab", "Dom"];
const INTERVALLI = { 1: 1, 2: 4, 3: 10, 4: 25, 5: 60, 6: 120 };   // come in scripts/comune.py
const $app = document.getElementById("app");

// ---------- utilità ----------
const pad = n => String(n).padStart(2, "0");
const iso = d => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const OGGI = new URLSearchParams(location.search).get("oggi") || iso(new Date());
const aggiungiGiorni = (s, n) => { const d = new Date(s + "T12:00:00"); d.setDate(d.getDate() + n); return iso(d); };
const dataIt = s => new Date(s + "T12:00:00").toLocaleDateString("it-IT", { weekday: "long", day: "numeric", month: "long" });
const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const colore = a => `var(--a-${a})`;
const chipArea = a => `<span class="chip"><i class="dot" style="background:${colore(a)}"></i>${esc(S.aree[a] || a)}</span>`;

function stato(l) {
  if (S.prog[l.id]) return "ok";
  if (l.data < OGGI) return "miss";
  if (l.data === OGGI) return "today";
  return "future";
}
function etichettaStato(l) {
  const p = S.prog[l.id];
  if (p) return `<span class="state ok">✓${p.voto ? " " + p.voto + "/5" : ""}</span>`;
  if (!l.file) return `<span class="state">da generare</span>`;
  if (l.data < OGGI) return `<span class="state miss">saltata</span>`;
  if (l.data === OGGI) return `<span class="state">oggi</span>`;
  return `<span class="state">${l.data.slice(8)}/${l.data.slice(5, 7)}</span>`;
}
const voceLista = l => `<a class="item" href="#/lezione/${l.id}">
  <i class="dot" style="background:${colore(l.area)}"></i>
  <span class="t">${esc(l.titolo)}<small>${GIORNI[l.giorno - 1]} · ${esc(S.aree[l.area])}</small></span>
  ${etichettaStato(l)}</a>`;

function serie() {
  const giorni = new Set(Object.values(S.prog).map(p => p.fatta));
  let d = giorni.has(OGGI) ? OGGI : aggiungiGiorni(OGGI, -1), n = 0;
  while (giorni.has(d)) { n++; d = aggiungiGiorni(d, -1); }
  return n;
}

// ---------- markdown minimale ----------
function inline(t) {
  return esc(t)
    .replace(/\|\|(.+?)\|\|/g, '<span class="spoiler" tabindex="0">$1</span>')
    .replace(/\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>')
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\*\*\*(.+?)\*\*\*/g, "<b><i>$1</i></b>")
    .replace(/\*\*(.+?)\*\*/g, "<b>$1</b>")
    .replace(/(^|[^\w*])\*(?!\s)(.+?)\*(?![\w*])/g, "$1<i>$2</i>");
}
function markdown(src, base = "") {
  src = src.replace(/^---[\s\S]*?\n---\s*\n/, "");
  const out = []; let lista = null, sezione = "", par = [];
  const chiudiPar = () => { if (par.length) { out.push(`<p>${inline(par.join(" "))}</p>`); par = []; } };
  const chiudiLista = () => { if (lista) { out.push(lista === "ol" ? "</ol>" : "</ul>"); lista = null; } };
  for (const riga of src.split(/\r?\n/)) {
    let m;
    if (!riga.trim()) { chiudiPar(); chiudiLista(); continue; }
    if ((m = riga.match(/^!\[(.*)\]\((\S+)\)\s*$/))) {
      chiudiPar(); chiudiLista();
      const url = /^https?:/.test(m[2]) ? m[2] : base + m[2];
      out.push(`<figure><a href="${esc(url)}" target="_blank" rel="noopener"><img src="${esc(url)}" alt="" loading="lazy"></a><figcaption>${inline(m[1])}</figcaption></figure>`);
      continue;
    }
    if ((m = riga.match(/^(#{1,3}) (.*)/))) {
      chiudiPar(); chiudiLista();
      if (m[1].length === 2) sezione = m[2];
      out.push(`<h${m[1].length}>${inline(m[2])}</h${m[1].length}>`); continue;
    }
    if ((m = riga.match(/^\s*[-*] (.*)/))) {
      chiudiPar();
      const fc = sezione.includes("Flashcard") && m[1].includes(" :: ");
      const tipo = fc ? "fc" : "ul";
      if (lista !== tipo) { chiudiLista(); out.push(fc ? '<ul class="fc">' : "<ul>"); lista = tipo; }
      if (fc) { const [d, r] = m[1].split(" :: "); out.push(`<li>${inline(d)}<br><span class="spoiler" tabindex="0">${inline(r)}</span></li>`); }
      else out.push(`<li>${inline(m[1])}</li>`);
      continue;
    }
    if ((m = riga.match(/^\s*\d+\. (.*)/))) {
      chiudiPar();
      if (lista !== "ol") { chiudiLista(); out.push("<ol>"); lista = "ol"; }
      out.push(`<li>${inline(m[1])}</li>`); continue;
    }
    if (lista && /^\s{2,}/.test(riga)) { out[out.length - 1] = out.at(-1).replace(/<\/li>$/, ` ${inline(riga.trim())}</li>`); continue; }
    chiudiLista(); par.push(riga.trim());
  }
  chiudiPar(); chiudiLista();
  return out.join("\n");
}

// ---------- segnare le lezioni dal sito (stessi progressi di Telegram) ----------
// Il sito avvia il workflow di GitHub con l'input "segna": il bot registra la lezione in
// progressi.json, come quando si preme "Fatta" su Telegram, e manda una conferma in chat.
// Serve il token GitHub dell'utente, salvato solo su questo dispositivo.
const CHIAVE_TOKEN = "sh-token";   // il token vale per il dispositivo; il resto è per profilo (vedi chiave())
let U = "";                          // profilo attivo (?u=claudia), deciso all'avvio
const chiave = k => `${U}:${k}`;
const CHIAVE_SEGNATE = "sh-segnate";
const segnateLocali = () => JSON.parse(localStorage.getItem(chiave(CHIAVE_SEGNATE)) || "{}");
function unisciSegnate() {
  const loc = segnateLocali();
  for (const [id, v] of Object.entries(loc)) {
    const srv = S.prog[id];
    if (srv && (!v.voto || srv.voto === v.voto)) delete loc[id];       // il server è aggiornato
    else S.prog[id] = { ...(srv || {}), fatta: (srv && srv.fatta) || v.fatta, ora: srv ? srv.ora : v.ora, ...(v.voto ? { voto: v.voto } : {}), inAttesa: true };
  }
  localStorage.setItem(chiave(CHIAVE_SEGNATE), JSON.stringify(loc));
}
let avviso = "";
function avviaBot(inputs) {   // avvia il workflow: il bot registra e conferma su Telegram
  return fetch(`https://api.github.com/repos/${S.config.repository}/actions/workflows/superhuman.yml/dispatches`, {
    method: "POST", keepalive: true,
    headers: { Authorization: `Bearer ${localStorage.getItem(CHIAVE_TOKEN)}`, Accept: "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28" },
    body: JSON.stringify({ ref: "main", inputs: { ...inputs, utente: U } }),
  });
}
async function segna(id, voto) {
  const token = localStorage.getItem(CHIAVE_TOKEN);
  if (!token) { avviso = "token"; return render(); }
  avviso = "invio";
  render();
  try {
    const r = await avviaBot({ segna: voto ? `${id}:${voto}` : id });
    if (r.status === 204) {
      const loc = segnateLocali();
      loc[id] = { fatta: OGGI, ora: new Date().toTimeString().slice(0, 5), ...(voto ? { voto } : {}) };
      localStorage.setItem(chiave(CHIAVE_SEGNATE), JSON.stringify(loc));
      unisciSegnate();
      avviso = "ok";
    } else if (r.status === 401) { localStorage.removeItem(CHIAVE_TOKEN); avviso = "token-errato"; }
    else { avviso = `errore:${r.status}`; }
  } catch { avviso = "rete"; }
  render();
}
function messaggioAvviso() {
  const m = {
    invio: "Invio in corso…",
    ok: "✅ Registrato. Tra qualche minuto arriva la conferma anche su Telegram.",
    "token-errato": "Il token non è valido o è scaduto. Collegalo di nuovo qui sotto.",
    rete: "Non riesco a contattare GitHub: controlla la connessione e riprova.",
  };
  if (avviso.startsWith("errore:")) return `<p class="avviso">GitHub ha risposto con l'errore ${avviso.slice(7)}: il token deve avere il permesso Actions in lettura e scrittura sul repository.</p>`;
  return m[avviso] ? `<p class="avviso">${m[avviso]}</p>` : "";
}
const formToken = () => `<div class="token-form">
  <p>Per segnare le lezioni dal sito, collega questo dispositivo <b>una volta sola</b>: incolla il token GitHub
  (lo stesso che hai messo su cron-job.org, quello che comincia con <code>github_pat_</code>). Resta salvato solo qui.</p>
  <input type="password" id="token" placeholder="github_pat_…" autocomplete="off">
  <button class="btn" data-salva-token>Collega</button></div>`;
function boxSegna(l) {
  const p = S.prog[l.id];
  const voti = [1, 2, 3, 4, 5].map(n => `<button class="voto${p && p.voto === n ? " on" : ""}" data-segna="${l.id}:${n}">${n}</button>`).join("");
  const stato = p
    ? `<span class="state ok">✓ Fatta il ${p.fatta.split("-").reverse().join("/")}${p.voto ? ` · capita ${p.voto}/5` : ""}</span>${p.inAttesa ? ` <span class="muted" style="font-size:13px">(in aggiornamento)</span>` : ""}
       <p class="muted" style="margin:10px 0 6px;font-size:14px">Cambia il voto:</p>`
    : `<p style="margin:0 0 8px">Finito? Segnala come fatta e dai un voto da 1 a 5 a quanto l'hai capita.</p>`;
  return `<div class="card status-box">${stato}<div class="voti">${voti}</div>
    ${p ? "" : `<button class="btn ghost" style="margin-top:10px" data-segna="${l.id}">✅ Fatta, senza voto</button>`}
    ${messaggioAvviso()}${avviso === "token" || avviso === "token-errato" ? formToken() : ""}
    <p class="muted" style="font-size:12.5px;margin:10px 0 0">Puoi segnarla qui o con i pulsanti su Telegram: è lo stesso registro.</p></div>`;
}

// ---------- appunti (gli stessi che mandi al bot, scritti o a voce) ----------
const CHIAVE_APPUNTI = "sh-appunti";      // appunti scritti qui e non ancora registrati dal bot
const appuntiLocali = () => JSON.parse(localStorage.getItem(chiave(CHIAVE_APPUNTI)) || "[]");
function pulisciAppunti() {
  const fatti = new Set(Object.entries(S.appunti).flatMap(([id, l]) => l.map(a => id + "|" + (a.testo || ""))));
  localStorage.setItem(chiave(CHIAVE_APPUNTI), JSON.stringify(appuntiLocali().filter(a => !fatti.has(a.id + "|" + a.testo))));
}
let avvisoAppunto = "";
async function salvaAppunto(id) {
  const testo = (document.getElementById("nuovo-appunto")?.value || "").trim().slice(0, 3000);
  if (!testo) return;
  if (!localStorage.getItem(CHIAVE_TOKEN)) { avvisoAppunto = "token"; return render(); }
  avvisoAppunto = "invio"; render();
  try {
    const r = await avviaBot({ appunto: `${id}|${testo}` });
    if (r.status === 204) {
      localStorage.setItem(chiave(CHIAVE_APPUNTI), JSON.stringify([...appuntiLocali(), { id, testo, data: OGGI }]));
      avvisoAppunto = "ok";
    } else if (r.status === 401) { localStorage.removeItem(CHIAVE_TOKEN); avvisoAppunto = "token"; }
    else avvisoAppunto = `GitHub ha risposto con l'errore ${r.status}.`;
  } catch { avvisoAppunto = "Non riesco a contattare GitHub: controlla la connessione e riprova."; }
  render();
}
function boxAppunti(l) {
  const lista = [...(S.appunti[l.id] || []), ...appuntiLocali().filter(a => a.id === l.id).map(a => ({ ...a, inAttesa: true }))];
  const voci = lista.map(a => `<div class="appunto"><small class="muted">${a.data.split("-").reverse().join("/")}${a.inAttesa ? " · in arrivo" : ""}</small>
    ${a.testo ? `<p>${esc(a.testo).replace(/\n/g, "<br>")}</p>` : ""}${a.voce ? `<audio controls preload="none" src="${esc(a.voce)}"></audio>` : ""}</div>`).join("");
  const msg = { invio: "Invio in corso…", ok: "✅ Salvato: tra qualche minuto compare qui e su Telegram." }[avvisoAppunto] || (avvisoAppunto === "token" ? "" : avvisoAppunto);
  return `<div class="card appunti"><h2 class="sec" style="margin-top:0">📝 I tuoi appunti</h2>
    ${voci || `<p class="muted" style="font-size:14.5px">Ancora nessuno. Spiega la lezione a voce in 2 minuti e manda il vocale al bot, oppure scrivi qui le tue tre righe.</p>`}
    <textarea id="nuovo-appunto" rows="3" placeholder="Le tue tre righe su questa lezione…"></textarea>
    <button class="btn" data-salva-appunto="${l.id}">Salva appunto</button>
    ${msg ? `<p class="avviso">${msg}</p>` : ""}${avvisoAppunto === "token" ? formToken() : ""}</div>`;
}

// ---------- parola del giorno ----------
const ascolta = p => p.audio ? `<button class="ascolta" data-ascolta="${esc(p.audio)}" aria-label="Ascolta la pronuncia di ${esc(p.parola)}">🔊</button>` : "";
let voceParola = null;   // un solo audio alla volta
function suona(bottone) {
  const stessa = voceParola && voceParola.bottone === bottone && !voceParola.a.paused;
  if (voceParola) { voceParola.a.pause(); voceParola.bottone.classList.remove("on"); }
  if (stessa) return;
  const a = new Audio(bottone.dataset.ascolta), fine = () => bottone.classList.remove("on");
  voceParola = { a, bottone };
  bottone.classList.add("on");
  a.onended = a.onerror = fine;
  a.play().catch(fine);
}
function boxParola(p, aperta = true, etichetta = "🔤 Parola del giorno") {
  const corpo = `<p>${inline(p.significato)}</p>
    <p><b>Da dove viene.</b> ${inline(p.etimologia)}</p>
    <p><b>Come si usa</b></p><ul>${[p.esempio, ...(p.frasi || [])].map(f => `<li>${inline(f)}</li>`).join("")}</ul>
    ${p.curiosita ? `<p><b>Curiosità.</b> ${inline(p.curiosita)}</p>` : ""}
    ${p.sinonimi ? `<p class="muted"><b>Sinonimi:</b> ${inline(p.sinonimi)}</p>` : ""}`;
  const testa = `<div class="testa-parola"><div><span class="lbl">${etichetta}</span><span class="w">${esc(p.accento)}</span> <span class="muted">${esc(p.tipo)}</span></div>${ascolta(p)}</div>`;
  return aperta ? `<div class="card parola">${testa}${corpo}</div>`
    : `<details class="card parola"><summary>${testa}<span class="def">${inline(p.significato)}</span></summary>${corpo}</details>`;
}

// ---------- viste ----------
function vistaOggi() {
  const inizio = S.lezioni[0].data;
  const oggi = S.lezioni.find(l => l.data === OGGI);
  let hero;
  if (OGGI < inizio) {
    hero = `<div class="card hero"><div class="when">Il percorso inizia ${dataIt(inizio)}</div>
      <h1>Pronto a partire</h1><p class="muted">Ogni mattina alle 7 la lezione arriva su Telegram. Intanto puoi leggere in anteprima la prima.</p>
      <a class="btn" href="#/lezione/${S.lezioni[0].id}">Leggi la prima lezione</a></div>`;
  } else if (!oggi) {
    hero = `<div class="card hero"><h1>Ciclo completato 🎉</h1><p>Hai finito le 26 settimane. È il momento di scegliere i temi del secondo ciclo.</p></div>`;
  } else {
    const fatta = S.prog[oggi.id];
    hero = `<div class="card hero"><div class="when">${dataIt(OGGI)} · settimana ${oggi.settimana}</div>
      ${chipArea(oggi.area)}<h1>${esc(oggi.titolo)}</h1>
      ${oggi.file ? `<div class="row"><a class="btn" href="#/lezione/${oggi.id}">${fatta ? "Rileggi" : "Leggi la lezione"}</a>
      ${fatta ? `<span class="state ok">✓ fatta${fatta.voto ? " · voto " + fatta.voto + "/5" : ""}</span>` : ""}</div>`
        : `<p class="muted">Questa lezione non è ancora stata generata.</p>`}</div>`;
  }
  const sett = oggi ? oggi.settimana : 1;
  const daRipassare = carteInScadenza().length;
  const parola = oggi && S.parole[oggi.id];
  return `${hero}${parola ? boxParola(parola, false) : ""}
    <a class="card row" href="#/ripasso" style="text-decoration:none;color:inherit;justify-content:space-between">
      <span>🃏 <b>${daRipassare}</b> flashcard da ripassare</span><span class="muted">Ripassa →</span></a>
    ${invitoRichiamo()}${invitoVerifica()}
    <h2 class="sec">Settimana ${sett}</h2>
    <div class="card list">${S.lezioni.filter(l => l.settimana === sett).map(voceLista).join("")}</div>`;
}

// lettore audio: resta in alto mentre scorri, con velocità e ripresa da dove eri rimasto
const VELOCITA = [0.9, 1, 1.15, 1.3, 1.5];
const mmss = t => `${Math.floor(t / 60)}:${pad(Math.floor(t % 60))}`;
function lettore(l) {
  const v = +(localStorage.getItem("sh-velocita") || 1);
  const pos = +(localStorage.getItem(chiave(`pos:${l.id}`)) || 0);
  return `<div class="card audio" data-lezione="${l.id}">
    <div class="audio-testa"><span>🎧 <b>${l.area === "ripasso" ? "Il ripasso della settimana in audio" : "Ascolta la lezione"}</b></span>
      <span class="velocita">${VELOCITA.map(x => `<button data-velocita="${x}" class="${x === v ? "on" : ""}">${String(x).replace(".", ",")}×</button>`).join("")}</span></div>
    <audio controls preload="none" src="${esc(l.audio)}"></audio>
    ${pos > 20 ? `<small class="muted riprendi">Riprende da ${mmss(pos)}</small>` : ""}</div>`;
}
$app.addEventListener("loadedmetadata", e => {
  const a = e.target, box = a.closest?.("[data-lezione]");
  if (!box) return;
  a.playbackRate = +(localStorage.getItem("sh-velocita") || 1);
  const pos = +(localStorage.getItem(chiave(`pos:${box.dataset.lezione}`)) || 0);
  if (pos > 20 && pos < a.duration - 10) a.currentTime = pos;
}, true);
let ultimoSalvataggio = 0;
$app.addEventListener("timeupdate", e => {
  const a = e.target, box = a.closest?.("[data-lezione]");
  if (!box || Date.now() - ultimoSalvataggio < 4000) return;
  ultimoSalvataggio = Date.now();
  const k = chiave(`pos:${box.dataset.lezione}`);
  if (a.currentTime > a.duration - 15) localStorage.removeItem(k); else localStorage.setItem(k, Math.floor(a.currentTime));
  box.querySelector(".riprendi")?.remove();
}, true);

// ---------- prima di leggere: due domande da indovinare (le stesse che il bot manda la mattina) ----------
function boxPrima(l) {
  if (l.area === "ripasso") return "";
  const domande = S.quiz.filter(q => q.lezione === l.id && !q.id.startsWith("parola-")).sort((a, b) => a.id.localeCompare(b.id)).slice(0, 2);
  if (!domande.length) return "";
  const date = { ...(S.rip.prima || {}) };
  for (const r of ripLocale()) if (r.t === "p") date[r.id] = r.e;
  const fatte = domande.filter(q => q.id in date).length;
  const corpo = domande.map(q => {
    const risposta = q.id in date;
    const opzioni = [q.giusta, ...q.sbagliate].sort((a, b) => (a + q.id).localeCompare(b + q.id));  // ordine fisso ma mescolato
    return `<div class="prima-q"><p class="domanda">${esc(q.domanda)}</p><div class="opzioni">${opzioni.map(o =>
      `<button class="opzione${risposta ? (o === q.giusta ? " giusta" : " spenta") : ""}" ${risposta ? "disabled" : ""} data-prima="${q.id}" data-esatta="${o === q.giusta ? 1 : 0}">${esc(o)}</button>`).join("")}</div>
      ${risposta ? `<p class="spiega">${date[q.id] ? "✅ Indovinata." : "❌ Non era questa: ora cercala nella lezione."}</p>` : ""}</div>`;
  }).join("");
  const titolo = `🤔 Prima di leggere, prova a indovinare${fatte === domande.length ? ` · ${domande.filter(q => date[q.id]).length}/${domande.length}` : ""}`;
  return fatte === domande.length
    ? `<details class="card prima"><summary><b>${titolo}</b></summary>${corpo}</details>`
    : `<div class="card prima"><b>${titolo}</b><p class="muted" style="font-size:14px;margin:4px 0 10px">Non conta se sbagli: le risposte sono nella lezione, e cercarle aiuta a ricordarle.</p>${corpo}</div>`;
}

// ---------- flashcard personali: seleziona una frase della lezione e trasformala in una carta ----------
const CHIAVE_MIE = "sh-carte-mie";   // carte create qui e non ancora registrate dal bot
const mieLocali = () => JSON.parse(localStorage.getItem(chiave(CHIAVE_MIE)) || "[]");
const salvaMie = v => localStorage.setItem(chiave(CHIAVE_MIE), JSON.stringify(v));
function aggiornaCarteMie() {   // carte del server + quelle in arrivo, dentro S.cards
  const server = new Set((S.rip.carte_mie || []).map(c => c.id));
  salvaMie(mieLocali().filter(c => !server.has(c.id)));
  const lez = Object.fromEntries(S.lezioni.map(l => [l.id, l.data]));
  S.cards = [...S.cards.filter(c => c.area !== "mie"),
    ...[...(S.rip.carte_mie || []), ...mieLocali()].map(c => ({ ...c, area: "mie", ess: true, data: c.data || lez[c.lezione] }))];
}
async function inviaCarteMie() {
  if (!localStorage.getItem(CHIAVE_TOKEN)) return;
  for (const c of mieLocali().filter(c => !c.inviata)) {
    try {
      const r = await avviaBot({ carta: [c.id, c.lezione, c.d, c.r].map(x => String(x).replace(/\|/g, "/")).join("|") });
      if (r.status === 204) salvaMie(mieLocali().map(x => x.id === c.id ? { ...x, inviata: true } : x));
      else break;
    } catch { break; }
  }
}
let selezione = { testo: "", lezione: "" };
document.addEventListener("selectionchange", () => {
  const sel = document.getSelection(), art = document.querySelector("article.lesson");
  const t = sel && !sel.isCollapsed ? sel.toString().trim() : "";
  const dentro = art && t && art.contains(sel.anchorNode) && t.length >= 3 && t.length <= 600;
  const [, vista, id] = (location.hash || "").split("/");
  if (dentro && vista === "lezione") selezione = { testo: t, lezione: id };
  document.getElementById("crea-carta")?.classList.toggle("on", !!(dentro && vista === "lezione"));
});
function apriCarta() {
  document.getElementById("crea-carta")?.classList.remove("on");
  const div = document.createElement("div");
  div.className = "carta-form";
  div.innerHTML = `<div class="card"><b>🃏 Nuova flashcard</b>
    <label>Domanda<input id="carta-d" maxlength="300" placeholder="Che cosa vuoi chiederti, per ricordarlo?"></label>
    <label>Risposta<textarea id="carta-r" rows="3" maxlength="600">${esc(selezione.testo)}</textarea></label>
    <div class="row" style="justify-content:flex-end;gap:8px"><button class="btn ghost" data-chiudi-carta>Annulla</button><button class="btn" data-salva-carta>Aggiungi al ripasso</button></div>
    <p class="muted" style="font-size:12.5px;margin:8px 0 0">La trovi subito nel Ripasso, qui e su Telegram.</p></div>`;
  document.body.appendChild(div);
  document.getElementById("carta-d").focus();
}
document.body.insertAdjacentHTML("beforeend", `<button id="crea-carta" type="button">➕ Crea flashcard</button>`);
document.getElementById("crea-carta").addEventListener("mousedown", e => e.preventDefault());   // non perdere la selezione
document.getElementById("crea-carta").addEventListener("click", apriCarta);
document.body.addEventListener("click", e => {
  const t = e.target;
  if (t.hasAttribute("data-chiudi-carta")) t.closest(".carta-form").remove();
  if (t.hasAttribute("data-salva-carta")) {
    const d = document.getElementById("carta-d").value.trim(), r = document.getElementById("carta-r").value.trim();
    if (!d || !r) { document.getElementById(d ? "carta-r" : "carta-d").focus(); return; }
    const id = "mia-" + Math.random().toString(36).slice(2, 10).replace(/[^a-z0-9]/g, "x");
    salvaMie([...mieLocali(), { id, lezione: selezione.lezione, d, r, data: OGGI }]);
    aggiornaCarteMie();
    t.closest(".carta-form").innerHTML = `<div class="card center">✅ Flashcard aggiunta al ripasso.${localStorage.getItem(CHIAVE_TOKEN) ? "" : "<br><span class='muted' style='font-size:13px'>Per vederla anche su Telegram collega il dispositivo (pagina Progressi).</span>"}</div>`;
    setTimeout(() => document.querySelector(".carta-form")?.remove(), 1800);
    inviaCarteMie();
  }
});

async function vistaLezione(id) {
  const i = S.lezioni.findIndex(l => l.id === id);
  const l = S.lezioni[i];
  if (!l) return `<p>Lezione non trovata.</p>`;
  const prev = S.lezioni[i - 1], next = S.lezioni[i + 1];
  const nav = `<div class="lessonbar">
    ${prev ? `<a class="btn ghost" href="#/lezione/${prev.id}">← Precedente</a>` : "<span></span>"}
    ${next ? `<a class="btn ghost" href="#/lezione/${next.id}">Successiva →</a>` : "<span></span>"}</div>`;
  const testa = `<div class="row" style="justify-content:space-between">${chipArea(l.area)}
    <span class="muted" style="font-size:13px">Sett. ${l.settimana} · ${dataIt(l.data)}</span></div>`;
  if (!l.file) return `${testa}<h1>${esc(l.titolo)}</h1><p class="muted">Questa lezione non è ancora stata generata.</p>${nav}`;
  const r = await fetch(l.file, { cache: "no-cache" });
  const box = boxSegna(l);
  const parola = S.parole[id] ? boxParola(S.parole[id]) : "";
  const player = l.audio ? lettore(l) : "";
  return `${testa}${player}${boxPrima(l)}<article class="lesson">${markdown(await r.text(), l.file.replace(/[^/]+$/, ""))}</article>${parola}${box}${S.prog[id] && l.area !== "ripasso"
    ? `<p class="center"><a class="btn ghost" href="#/richiamo/${id}">💭 Tre cose che ricordi</a></p>` : ""}${boxAppunti(l)}${nav}`;
}

function vistaCalendario() {
  const corrente = (S.lezioni.find(l => l.data === OGGI) || S.lezioni[0]).settimana;
  let html = `<h1>Calendario</h1><p class="muted">26 settimane · ${S.lezioni.filter(l => l.file).length} lezioni pronte su ${S.lezioni.length}</p>`;
  for (let s = 1; s <= 26; s++) {
    const ls = S.lezioni.filter(l => l.settimana === s);
    const dots = ls.map(l => `<i class="${stato(l)}${l.data === OGGI ? " today" : ""}" title="${esc(l.titolo)}"></i>`).join("");
    html += `<details class="card week" ${s === corrente ? "open" : ""}><summary>
      <span><b>Settimana ${s}</b> <span class="muted">· dal ${ls[0].data.slice(8)}/${ls[0].data.slice(5, 7)}</span></span>
      <span class="dots">${dots}</span></summary><div class="list" style="margin-top:8px">${ls.map(voceLista).join("")}</div></details>`;
  }
  return html;
}

async function vistaArchivio() {
  if (!S.ricerca) S.ricerca = await (await fetch("dati/ricerca.json")).json();
  const aree = ["tutte", ...Object.keys(S.aree)];
  const q = S.cerca.trim().toLowerCase();
  const filtri = `<div class="filters">${aree.map(a => `<button data-area="${a}" class="${S.filtro === a ? "on" : ""}">${a === "tutte" ? "Tutte" : esc(S.aree[a])}</button>`).join("")}</div>`;
  const lista = S.lezioni.filter(l => l.file && (l.data <= OGGI || S.prog[l.id]))
    .filter(l => S.filtro === "tutte" || l.area === S.filtro)
    .filter(l => !q || l.titolo.toLowerCase().includes(q) || (S.ricerca[l.id] || "").includes(q))
    .sort((a, b) => b.data.localeCompare(a.data));
  return `<h1>Archivio</h1>
    <input type="search" id="cerca" placeholder="Cerca (es. Annibale, contrappasso…)" value="${esc(S.cerca)}">
    ${filtri}
    <div class="card list" id="risultati">${lista.map(voceLista).join("") || `<p class="muted">Nessuna lezione trovata. Le lezioni compaiono qui dal loro giorno; quelle future sono nel Calendario.</p>`}</div>`;
}

// ---------- parole: tutte quelle arrivate finora, con scheda, pronuncia e ripasso ----------
const paroleArrivate = () => Object.values(S.parole).filter(p => p.data <= OGGI).sort((a, b) => b.data.localeCompare(a.data));
const senzaAccenti = t => t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
const LIVELLI = { tutte: "Tutte", nuove: "Mai ripassate", deboli: "Da rinforzare", imparate: "Imparate" };
const livello = box => !box ? "nuove" : box >= 4 ? "imparate" : "deboli";
let filtroParole = "tutte", cercaParole = "";
function risultatiParole() {
  const { carte } = statoRipasso(), q = senzaAccenti(cercaParole.trim());
  const liv = p => livello(carte["parola-" + p.id]?.box);
  const lista = paroleArrivate().filter(p => (filtroParole === "tutte" || liv(p) === filtroParole)
    && (!q || senzaAccenti([p.parola, p.significato, p.sinonimi].join(" ")).includes(q)));
  if (!lista.length) return `<p class="muted">Nessuna parola qui.</p>`;
  let html = "", sett = 0;
  for (const p of lista) {
    const s = +p.id.slice(1, 3);
    if (s !== sett) html += `<h2 class="sec">Settimana ${sett = s}</h2>`;
    html += boxParola(p, false, { nuove: "mai ripassata", deboli: "da rinforzare", imparate: "✓ imparata" }[liv(p)]);
  }
  return html;
}
function vistaParole(arg) {
  if (arg === "ripasso") return vistaRipassoParole();
  const tutte = paroleArrivate();
  if (arg) return vistaScheda(arg, tutte);
  if (!tutte.length) return `<h1>Parole</h1><p class="muted">Le parole compaiono qui dal loro giorno: la prima arriva con la prima lezione.</p>`;
  const { carte } = statoRipasso(), conta = { tutte: tutte.length, nuove: 0, deboli: 0, imparate: 0 };
  for (const p of tutte) conta[livello(carte["parola-" + p.id]?.box)]++;
  return `<h1>Parole</h1><p class="muted">${tutte.length} parole finora, ${conta.imparate} imparate. Tocca una scheda per aprirla, 🔊 per sentire come si dice.</p>
    <div class="row" style="gap:8px;margin-bottom:12px;flex-wrap:wrap"><button class="btn" data-ripassa-parole="significato">🃏 Ripassa 10 parole</button>
      <button class="btn ghost" data-ripassa-parole="parola">🎯 Trova la parola</button></div>
    <input type="search" id="cerca-parole" placeholder="Cerca una parola, un significato, un sinonimo…" value="${esc(cercaParole)}">
    <div class="filters">${Object.entries(LIVELLI).map(([k, v]) => `<button data-livello="${k}" class="${filtroParole === k ? "on" : ""}">${v} ${conta[k]}</button>`).join("")}</div>
    <div id="risultati">${risultatiParole()}</div>`;
}
function vistaScheda(id, tutte) {   // una parola per pagina, come le lezioni
  const i = tutte.findIndex(p => p.id === id), l = S.lezioni.find(x => x.id === id);
  if (i < 0) return `<h1>Parole</h1><p>Questa parola non è ancora arrivata.</p><a class="btn" href="#/parole">Tutte le parole</a>`;
  const prev = tutte[i + 1], next = tutte[i - 1];
  return `<p><a href="#/parole">← Tutte le parole</a></p>${boxParola(tutte[i], true, dataIt(tutte[i].data))}
    ${l ? `<p class="muted center" style="font-size:14px">Arrivata con la lezione <a href="#/lezione/${id}">${esc(l.titolo)}</a></p>` : ""}
    <div class="lessonbar">${prev ? `<a class="btn ghost" href="#/parole/${prev.id}">← ${esc(prev.parola)}</a>` : "<span></span>"}
      ${next ? `<a class="btn ghost" href="#/parole/${next.id}">${esc(next.parola)} →</a>` : "<span></span>"}</div>`;
}
let giroParole = null;   // { verso: "significato"|"parola", coda, tot, sapute, mostra }
function codaParole(n = 10) {   // stessa regola del bot (ripassa_parole): prima mai ripassate, poi dalla scatola più bassa
  const { carte } = statoRipasso(), box = p => carte["parola-" + p.id]?.box || 0;
  return paroleArrivate().sort(() => Math.random() - 0.5).sort((a, b) => box(a) - box(b)).slice(0, n);
}
function nuovoGiroParole(verso) { const coda = codaParole(); giroParole = { verso, coda, tot: coda.length, sapute: 0, viste: new Set(), mostra: false }; }
function vistaRipassoParole() {
  if (!giroParole) nuovoGiroParole("significato");
  const g = giroParole, p = g.coda[0], testa = `<p><a href="#/parole">← Tutte le parole</a></p><h1>${g.verso === "parola" ? "🎯 Trova la parola" : "🃏 Ripassa le parole"}</h1>`;
  if (!p) {
    inviaRipasso();
    return `${testa}<div class="card flash"><div class="q">${g.sapute} su ${g.tot} al primo colpo</div>
      <p class="muted">Quelle sbagliate tornano da domani anche nel ripasso di ogni giorno, qui e su Telegram.</p>
      <button class="btn" data-ripassa-parole="${g.verso}">Altre 10</button></div>${boxSincro()}`;
  }
  const domanda = g.verso === "parola" ? `<div class="q" style="font-size:19px">${inline(p.significato)}</div><p class="muted">${esc(p.tipo)}, comincia con «${esc(p.parola[0])}»</p>`
    : `<div class="q">${esc(p.accento)}</div>`;
  return `${testa}<p class="muted">${g.coda.length} ${g.coda.length === 1 ? "parola" : "parole"} da fare</p>
    ${g.mostra ? boxParola(p, true, g.verso === "parola" ? "La parola era" : "Il significato") : `<div class="card flash">${domanda}</div>`}
    ${g.mostra ? `<div class="answers"><button class="btn no" data-parola-esito="0">Non la sapevo</button><button class="btn yes" data-parola-esito="1">La sapevo</button></div>`
      : `<button class="btn" style="width:100%" data-parola-mostra>Mostra la risposta</button>`}${boxSincro()}`;
}
function rispondiParola(sapevo) {
  const g = giroParole, p = g.coda.shift();
  registraRip("c", "parola-" + p.id, sapevo);
  if (sapevo && !g.viste.has(p.id)) g.sapute++;
  g.viste.add(p.id);
  if (!sapevo) g.coda.push(p);   // si ripete in fondo al giro
  g.mostra = false;
}

// ---------- linea del tempo ----------
const ROMANI = [[10, "X"], [9, "IX"], [5, "V"], [4, "IV"], [1, "I"]];
const romano = n => ROMANI.reduce((s, [v, r]) => { while (n >= v) { s += r; n -= v; } return s; }, "");
const secolo = a => a < 0 ? `${romano(Math.ceil(-a / 100))} secolo a.C.` : `${romano(Math.ceil(a / 100))} secolo`;
const anno = e => `${e.circa ? "c. " : ""}${Math.abs(e.anno)}${e.anno < 0 ? " a.C." : ""}`;
async function vistaTempo() {
  if (!S.tempo) S.tempo = await (await fetch("dati/linea-tempo.json", { cache: "no-cache" })).json();
  const lez = Object.fromEntries(S.lezioni.map(l => [l.id, l]));
  const visti = S.tempo.filter(e => lez[e.lezione] && (lez[e.lezione].data <= OGGI || S.prog[e.lezione]))
    .filter(e => S.filtroTempo === "tutte" || lez[e.lezione].area === S.filtroTempo)
    .sort((a, b) => a.anno - b.anno);
  const aree = ["tutte", ...new Set(S.tempo.map(e => lez[e.lezione]?.area).filter(Boolean))];
  let html = `${schedeEsplora("tempo")}<p class="muted">Persone ed eventi delle lezioni che hai incontrato, tutti su un'unica linea: si riempie man mano che vai avanti.</p>
    <div class="filters">${aree.map(a => `<button data-tempo="${a}" class="${S.filtroTempo === a ? "on" : ""}">${a === "tutte" ? "Tutte" : esc(S.aree[a])}</button>`).join("")}</div>`;
  if (!visti.length) return html + `<div class="card"><p class="muted">Ancora vuota: le date compaiono dal giorno della lezione. Ci sono già ${S.tempo.length} eventi pronti ad aspettarti.</p></div>`;
  let sec = "";
  html += `<div class="card timeline">`;
  for (const e of visti) {
    const s = secolo(e.anno), l = lez[e.lezione];
    if (s !== sec) { html += `<h3>${s}</h3>`; sec = s; }
    html += `<a class="ev" href="#/lezione/${e.lezione}"><span class="y">${anno(e)}</span><i class="dot" style="background:${colore(l.area)}"></i><span>${esc(e.testo)}</span></a>`;
  }
  return html + `</div>`;
}

// ---------- mappa dei luoghi (Leaflet caricato solo quando serve) ----------
const schedeEsplora = attiva => `<h1>Esplora</h1><div class="seg">
  <a href="#/tempo" class="${attiva === "tempo" ? "on" : ""}">⏳ Linea del tempo</a>
  <a href="#/mappa" class="${attiva === "mappa" ? "on" : ""}">🗺️ Mappa</a></div>`;
function caricaLeaflet() {
  if (window.L) return Promise.resolve();
  const css = Object.assign(document.createElement("link"), { rel: "stylesheet", href: "https://unpkg.com/leaflet@1.9.4/dist/leaflet.css",
    integrity: "sha256-p4NxAoJBhIIN+hmNHrzRCf9tD/miZyoHS5obTRR9BMY=", crossOrigin: "" });
  document.head.append(css);
  return new Promise((ok, ko) => document.head.append(Object.assign(document.createElement("script"), {
    src: "https://unpkg.com/leaflet@1.9.4/dist/leaflet.js", integrity: "sha256-20nQCchB9co0qIjJZRGuk2/Z9VM+kNiyxNV1lvTlZBo=",
    crossOrigin: "", onload: ok, onerror: ko })));
}
function luoghiVisti() {
  const lez = Object.fromEntries(S.lezioni.map(l => [l.id, l]));
  const gruppi = {};
  for (const p of S.luoghi.filter(p => lez[p.lezione] && (lez[p.lezione].data <= OGGI || S.prog[p.lezione]))) {
    (gruppi[p.nome] ||= { ...p, voci: [] }).voci.push({ ...p, area: lez[p.lezione].area });
  }
  return Object.values(gruppi);
}
async function vistaMappa() {
  if (!S.luoghi) S.luoghi = await (await fetch("dati/luoghi.json", { cache: "no-cache" })).json();
  const n = luoghiVisti().length;
  return `${schedeEsplora("mappa")}<p class="muted">${n ? `${n} luoghi delle lezioni che hai incontrato. Tocca un punto per leggere che cosa è successo lì.`
    : `Ancora vuota: i luoghi compaiono dal giorno della lezione. Ce ne sono già ${S.luoghi.length} pronti ad aspettarti.`}</p>
    <div id="mappa" class="card"></div>`;
}
async function disegnaMappa() {
  try { await caricaLeaflet(); } catch { document.getElementById("mappa").innerHTML = `<p class="muted">Impossibile caricare la mappa: controlla la connessione.</p>`; return; }
  const box = document.getElementById("mappa");
  if (!box) return;
  const mappa = L.map(box, { scrollWheelZoom: false }).setView([40, 15], 4);
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 12,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>' }).addTo(mappa);
  const stile = getComputedStyle(document.documentElement);
  const punti = luoghiVisti().map(g => {
    const c = stile.getPropertyValue(`--a-${g.voci.at(-1).area}`).trim() || "#9a3b1b";
    const testo = `<b>${esc(g.nome)}</b>` + g.voci.map(v => `<br>${esc(v.testo)} · <a href="#/lezione/${v.lezione}">lezione</a>`).join("");
    return L.circleMarker([g.lat, g.lon], { radius: 8, color: "#fff", weight: 2, fillColor: c, fillOpacity: .95 }).bindPopup(testo).addTo(mappa);
  });
  if (punti.length) mappa.fitBounds(L.featureGroup(punti).getBounds().pad(0.2), { maxZoom: 7 });
}

function boxSettimana() {   // gli stessi numeri del bilancio della domenica su Telegram
  const giorni = [...Array(7)].map((_, i) => aggiungiGiorni(OGGI, -i));
  const sett = S.lezioni.filter(l => giorni.includes(l.data) && l.area !== "ripasso");
  if (!sett.length) return "";
  const fatte = sett.filter(l => S.prog[l.id]);
  const somma = t => giorni.reduce((acc, g) => { const v = (S.rip.storico || {})[g]?.[t] || [0, 0]; return [acc[0] + v[0], acc[1] + v[1]]; }, [0, 0]);
  const loc = ripLocale().filter(r => giorni.includes(r.d) && !r.lotto);
  const [qg, qt] = somma("q"), [cg, ct] = somma("c");
  const qg2 = qg + loc.filter(r => r.t === "q" && r.e).length, qt2 = qt + loc.filter(r => r.t === "q").length;
  const ct2 = ct + new Set(loc.filter(r => r.t === "c").map(r => r.d + r.id)).size;   // le ripetizioni in sessione non contano
  const app = Object.values(S.appunti).flat().filter(a => giorni.includes(a.data)).length;
  return `<h2 class="sec">Ultimi 7 giorni</h2><div class="card settimana">
    <div><b>${fatte.length}/${sett.length}</b><span>lezioni</span></div>
    <div><b>${qt2 ? Math.round(100 * qg2 / qt2) + "%" : "–"}</b><span>quiz giusti${qt2 ? ` (${qg2}/${qt2})` : ""}</span></div>
    <div><b>${ct2}</b><span>flashcard ripassate</span></div>
    <div><b>${app}</b><span>appunti</span></div></div>
    <p class="muted" style="font-size:13px;margin-top:-4px">La domenica sera il bot ti manda lo stesso bilancio su Telegram (o quando vuoi con /bilancio).</p>`;
}
function vistaProgressi() {
  const dovute = S.lezioni.filter(l => l.data <= OGGI);
  const fatte = Object.keys(S.prog).length;
  const voti = Object.values(S.prog).filter(p => p.voto).map(p => p.voto);
  const media = voti.length ? (voti.reduce((a, b) => a + b, 0) / voti.length).toFixed(1) : "–";
  let righe = "";
  const deboli = [];
  for (const [a, nome] of Object.entries(S.aree)) {
    const tot = S.lezioni.filter(l => l.area === a);
    const ok = tot.filter(l => S.prog[l.id]);
    const v = ok.map(l => S.prog[l.id].voto).filter(Boolean);
    const m = v.length ? v.reduce((x, y) => x + y, 0) / v.length : null;
    if (m !== null && m < 3.5) deboli.push(`${nome} (${m.toFixed(1)})`);
    righe += `<div class="arearow"><span><i class="dot" style="background:${colore(a)}"></i> ${esc(nome)}</span>
      <span class="muted">${ok.length}/${tot.length}${m !== null ? ` · ★ ${m.toFixed(1)}` : ""}</span>
      <div class="bar"><div style="width:${(ok.length / tot.length) * 100}%;background:${colore(a)}"></div></div></div>`;
  }
  const saltate = dovute.filter(l => !S.prog[l.id] && l.data < OGGI && l.file);
  const facili = Object.entries(S.prog).filter(([, p]) => p.voto && p.voto <= 2).map(([id]) => S.lezioni.find(l => l.id === id)).filter(Boolean);
  return `<h1>Progressi</h1>
    <div class="grid2">
      <div class="card stat"><b>${fatte}</b><span>lezioni fatte su ${dovute.length} finora</span></div>
      <div class="card stat"><b>🔥 ${serie()}</b><span>giorni di fila</span></div>
      <div class="card stat"><b>${media}</b><span>voto medio di comprensione</span></div>
      <div class="card stat"><b>${Math.round((fatte / S.lezioni.length) * 100)}%</b><span>del ciclo completato</span></div>
    </div>
    ${boxSettimana()}
    <h2 class="sec">Per area</h2><div class="card">${righe}</div>
    ${deboli.length ? `<h2 class="sec">Aree da rinforzare</h2><div class="card">${deboli.map(esc).join(" · ")}</div>` : ""}
    ${facili.length ? `<h2 class="sec">Da rileggere (voto basso)</h2><div class="card list">${facili.map(voceLista).join("")}</div>` : ""}
    ${saltate.length ? `<h2 class="sec">Saltate</h2><div class="card list">${saltate.map(voceLista).join("")}</div>` : ""}
    <h2 class="sec">Profilo</h2><div class="card">Stai guardando il percorso di <b>${esc(U)}</b>, iniziato il ${S.lezioni[0].data.split("-").reverse().join("/")}.
      ${Object.keys(S.config.utenti || {}).length > 1 ? `<p class="muted" style="font-size:14px;margin:8px 0 0">Cambia profilo: ${Object.keys(S.config.utenti).filter(n => n !== U).map(n => `<a href="?u=${esc(n)}#/oggi">${esc(n)}</a>`).join(" · ")}</p>` : ""}</div>
    <h2 class="sec">Questo dispositivo</h2><div class="card">${localStorage.getItem(CHIAVE_TOKEN)
      ? `Collegato: puoi segnare le lezioni anche da qui. <button class="btn ghost" data-scollega>Scollega</button>`
      : `Non collegato: le lezioni si possono segnare su Telegram, oppure dal sito collegando il dispositivo.${formToken()}`}</div>`;
}

// ---------- ripasso condiviso con Telegram (flashcard a scatole + quiz) ----------
// Lo stato vero sta in progressi.json (pubblicato come dati/ripasso.json). Le risposte date qui
// restano in "sh-rip" finché il bot non le ha registrate: vengono inviate a lotti con l'input
// "ripasso" del workflow, e il lotto sparisce quando ripasso.json lo elenca tra quelli applicati.
const CHIAVE_RIP = "sh-rip";
const ripLocale = () => JSON.parse(localStorage.getItem(chiave(CHIAVE_RIP)) || "[]");   // [{lotto, t, id, e}], t: c carta, q quiz, p prima di leggere, r richiamo (e = 0-3), v verifica
const salvaRip = v => localStorage.setItem(chiave(CHIAVE_RIP), JSON.stringify(v));
function pulisciRip() {
  const fatti = new Set(S.rip.lotti || []);
  salvaRip(ripLocale().filter(r => !r.lotto || !fatti.has(r.lotto)));
}
// un lotto senza conferma dopo mezz'ora si è perso per strada: si rimanda con lo stesso nome, e il bot scarta i doppioni
const lottoPerso = () => ripLocale().find(r => r.lotto && Date.now() - (r.quando || 0) > 18e5)?.lotto;
function statoRipasso() {               // stato del server + risposte non ancora registrate, in ordine
  const carte = structuredClone(S.rip.carte || {}), quiz = structuredClone(S.rip.quiz || {});
  for (const r of ripLocale()) {
    if (r.t === "c") {
      const prima = carte[r.id];
      if (prima && prima.due > r.d && r.e) continue;   // ripetuta prima della scadenza: non sale di scatola
      const box = r.e ? Math.min((prima?.box || 0) + 1, 6) : 1;
      carte[r.id] = { box, due: aggiungiGiorni(r.d, INTERVALLI[box]), dal: prima ? prima.dal || "" : r.d };
    } else if (r.t === "q" || r.t === "v") {
      const q = quiz[r.id] = quiz[r.id] || {};
      q[r.e ? "giuste" : "sbagliate"] = (q[r.e ? "giuste" : "sbagliate"] || 0) + 1;
      Object.assign(q, { ultimo_esito: !!r.e, ultima: r.d });
    }
  }
  return { carte, quiz };
}
function registraRip(t, id, e) { salvaRip([...ripLocale(), { t, id, e: +e, d: OGGI }]); }
let invioRip = "";
async function inviaRipasso() {
  const token = localStorage.getItem(CHIAVE_TOKEN);
  const perso = lottoPerso(), daInviare = ripLocale().filter(r => perso ? r.lotto === perso : !r.lotto);
  const nota = perso ? null : appuntiLocali().find(a => a.daInviare);   // la risposta al richiamo viaggia con il voto
  if (!token || !(daInviare.length || nota) || invioRip === "invio") return;
  const lotto = perso || Math.random().toString(36).slice(2, 8).replace(/[^a-z0-9]/g, "x");
  const parte = t => daInviare.filter(r => r.t === t).map(r => `${r.id}:${r.e}`).join(",");
  const testo = [`lotto=${lotto}`, parte("c") && `carte=${parte("c")}`, parte("q") && `quiz=${parte("q")}`,
    parte("p") && `prima=${parte("p")}`, parte("r") && `richiamo=${parte("r")}`, parte("v") && `verifica=${parte("v")}`].filter(Boolean).join(";");
  invioRip = "invio";
  try {
    const r = await avviaBot({ ripasso: testo, ...(nota ? { appunto: `${nota.id}|${nota.testo}` } : {}) });
    if (r.status === 204) {
      let k = daInviare.length;   // le prime k senza lotto sono quelle inviate (le nuove si aggiungono in coda)
      salvaRip(ripLocale().map(x => x.lotto === lotto || (!perso && !x.lotto && k-- > 0) ? { ...x, lotto, quando: Date.now() } : x));
      if (nota) localStorage.setItem(chiave(CHIAVE_APPUNTI), JSON.stringify(appuntiLocali().map(a =>
        a.daInviare && a.id === nota.id && a.testo === nota.testo ? { ...a, daInviare: undefined } : a)));
      invioRip = "ok";
    } else if (r.status === 401) { localStorage.removeItem(CHIAVE_TOKEN); invioRip = "token-errato"; }
    else invioRip = `errore ${r.status}`;
  } catch { invioRip = "rete"; }
  if (/^#\/(ripasso|quiz|verifica|richiamo|parole\/ripasso)/.test(location.hash)) render();
}
function boxSincro() {
  const loc = ripLocale(), nonInviate = loc.filter(r => !r.lotto).length, inAttesa = loc.filter(r => r.lotto).length;
  const token = localStorage.getItem(CHIAVE_TOKEN);
  let msg;
  if (invioRip === "invio") msg = "Invio a Telegram in corso…";
  else if (invioRip === "token-errato") msg = "Il token non è valido o è scaduto: collegalo di nuovo.";
  else if (invioRip === "rete") msg = "Non riesco a contattare GitHub: riprovo alla prossima occasione.";
  else if (invioRip.startsWith("errore")) msg = `GitHub ha risposto con l'${invioRip}.`;
  else if (nonInviate && token) msg = `${nonInviate} risposte da inviare.`;
  else if (nonInviate) msg = `${nonInviate} risposte salvate solo qui: collega il dispositivo per condividerle con Telegram.`;
  else if (inAttesa) msg = "✅ Inviate: tra qualche minuto le registra il bot e te lo conferma su Telegram.";
  else msg = "Ripasso condiviso con Telegram: le carte e le domande sono le stesse, e i progressi pure.";
  return `<p class="muted center" style="font-size:13px">${msg}${nonInviate && token && invioRip !== "invio" ? ` <button class="btn ghost" data-invia-rip>Invia ora</button>` : ""}</p>
    ${nonInviate && !token || invioRip === "token-errato" ? formToken() : ""}`;
}
const schedeRipasso = attiva => `<h1>Ripasso</h1><div class="seg">
  <a href="#/ripasso" class="${attiva === "ripasso" ? "on" : ""}">🃏 Flashcard</a>
  <a href="#/quiz" class="${attiva === "quiz" ? "on" : ""}">🧠 Quiz</a>
  <a href="#/verifica" class="${attiva === "verifica" ? "on" : ""}">🎓 Verifica</a></div>`;

// stessa regola del bot (coda_carte in scripts/comune.py): prima le scadute, dalla più in ritardo,
// poi le essenziali mai viste, dalla lezione più recente, al massimo carte_nuove al giorno
function codaCarte() {
  const { carte } = statoRipasso(), arrivate = S.cards.filter(c => c.data <= OGGI);
  const cmp = (a, b) => a < b ? -1 : a > b ? 1 : 0;
  const scadute = arrivate.filter(c => carte[c.id] && carte[c.id].due <= OGGI)
    .sort((a, b) => cmp(carte[a.id].due, carte[b.id].due) || carte[a.id].box - carte[b.id].box || cmp(a.id, b.id));
  const mai = arrivate.filter(c => !carte[c.id]).sort((a, b) => cmp(b.data, a.data));
  const posto = Math.max(0, (S.config.carte_nuove ?? 8) - Object.values(carte).filter(v => v.dal === OGGI).length);
  return { oggi: [...scadute, ...mai.filter(c => c.ess).slice(0, posto)], extra: mai.filter(c => !c.ess) };
}
const carteInScadenza = () => codaCarte().oggi;
let coda = [], mostra = false;
function vistaRipasso() {
  if (!coda.length) coda = carteInScadenza();
  const { carte } = statoRipasso();
  const imparate = S.cards.filter(c => (carte[c.id]?.box || 0) >= 4).length;
  const intro = `${schedeRipasso("ripasso")}<p class="muted">${coda.length} da ripassare · ${imparate} imparate su ${S.cards.filter(c => c.data <= OGGI && (c.ess || carte[c.id])).length} in ripasso</p>`;
  const anki = `<p class="muted center" style="font-size:13px">Preferisci Anki? <a href="dati/flashcard.csv" download>Scarica il CSV</a> (separatore ;).</p>`;
  if (!coda.length) {
    inviaRipasso();
    const extra = codaCarte().extra.length;
    return `${intro}<div class="card flash"><div class="q">Tutto ripassato per oggi ✨</div><p class="muted">Le carte tornano a intervalli crescenti (${Object.values(INTERVALLI).join(", ")} giorni). La sera le trovi anche su Telegram.</p>
      ${extra ? `<button class="btn ghost" data-extra>Altre 5 facoltative (${extra} disponibili)</button>` : ""}</div>${boxSincro()}${anki}`;
  }
  const c = coda[0];
  return `${intro}<div class="card flash"><small>${esc(c.area === "mie" ? "La tua flashcard" : c.area === "legami" ? "🔗 Collega due lezioni" : S.aree[c.area] || "Parola del giorno")} · ${c.altra ? `<a href="#/lezione/${c.altra}">prima lezione</a> · <a href="#/lezione/${c.lezione}">seconda</a>` : `<a href="#/lezione/${c.lezione}">lezione</a>`}</small>
    <div class="q">${inline(c.d)}</div>${mostra ? `<div class="a">${inline(c.r)}</div>` : ""}</div>
    ${mostra ? `<div class="answers"><button class="btn no" data-esito="0">Non la sapevo</button><button class="btn yes" data-esito="1">La sapevo</button></div>`
      : `<button class="btn" style="width:100%" data-mostra>Mostra la risposta</button>`}${boxSincro()}${anki}`;
}
function rispondi(sapevo) {
  const c = coda.shift();
  registraRip("c", c.id, sapevo);
  if (!sapevo) coda.push(c); // la ripeti in fondo alla sessione
  mostra = false;
}

// quiz: stesse domande e stessa scelta del quiz serale su Telegram
let giro = null;   // { domande: [{q, opzioni}], i, scelta, giuste }
function nuovoGiro() {
  const { quiz } = statoRipasso();
  // stessa regola del bot (scegli_domande in scripts/comune.py): sbagliate e rimaste senza risposta, poi le nuove
  const n = 5, posti = Math.ceil(2 * n / 3), g = { sbagliate: [], senza: [], nuove: [], vecchie: [], oggi: [] };
  for (const q of S.quiz.filter(q => q.data <= OGGI).sort(() => Math.random() - 0.5)) {
    const s = quiz[q.id];
    g[!s ? "nuove" : s.ultima === OGGI ? "oggi" : s.ultimo_esito === false ? "sbagliate" : s.ultimo_esito === undefined ? "senza" : "vecchie"].push(q);
  }
  for (const k of ["sbagliate", "senza", "vecchie"]) g[k].sort((a, b) => (quiz[a.id].ultima || "").localeCompare(quiz[b.id].ultima || ""));
  const recupero = [...g.sbagliate, ...g.senza];
  const domande = [...recupero.slice(0, posti), ...g.nuove, ...recupero.slice(posti), ...g.vecchie, ...g.oggi].slice(0, n)
    .map(q => ({ q, opzioni: [q.giusta, ...q.sbagliate].sort(() => Math.random() - 0.5) }));
  giro = { domande, i: 0, scelta: null, giuste: 0 };
}
function vistaQuiz() {
  if (!giro) nuovoGiro();
  const intro = schedeRipasso("quiz");
  const fattoOggi = S.rip.ultimo_quiz === OGGI || ripLocale().some(r => r.t === "q" && r.d === OGGI);
  if (!giro.domande.length) return `${intro}<div class="card"><p class="muted">Il quiz usa le lezioni già arrivate: le prime domande compaiono dal primo giorno del percorso.</p></div>`;
  if (giro.i >= giro.domande.length) {
    inviaRipasso();
    return `${intro}<div class="card flash"><div class="q">${giro.giuste} su ${giro.domande.length} 🎯</div>
      <p class="muted">Le domande sbagliate tornano per prime da domani, qui o su Telegram.</p>
      <button class="btn" data-nuovo-giro>Un altro giro</button></div>${boxSincro()}`;
  }
  const { q, opzioni } = giro.domande[giro.i];
  const risposto = giro.scelta !== null;
  const bottoni = opzioni.map((o, n) => {
    const cls = !risposto ? "" : o === q.giusta ? " giusta" : n === giro.scelta ? " sbagliata" : " spenta";
    return `<button class="opzione${cls}" data-opzione="${n}" ${risposto ? "disabled" : ""}>${esc(o)}</button>`;
  }).join("");
  const nota = !fattoOggi && giro.i === 0 && !risposto
    ? `<p class="muted" style="font-size:13px">Se lo fai qui, stasera il bot non ti manda il quiz: è lo stesso ripasso.</p>` : "";
  return `${intro}<p class="muted">Domanda ${giro.i + 1} di ${giro.domande.length} · <a href="#/lezione/${q.lezione}">dalla lezione</a></p>
    <div class="card"><p class="domanda">${esc(q.domanda)}</p><div class="opzioni">${bottoni}</div>
    ${risposto ? `<p class="spiega">${opzioni[giro.scelta] === q.giusta ? "✅ Giusto." : "❌ Era: <b>" + esc(q.giusta) + "</b>."} ${esc(q.spiegazione || "")}</p>
      <button class="btn" style="width:100%" data-avanti>${giro.i + 1 < giro.domande.length ? "Avanti" : "Vedi il risultato"}</button>` : ""}</div>${nota}${boxSincro()}`;
}
function scegliOpzione(n) {
  const { q, opzioni } = giro.domande[giro.i];
  giro.scelta = n;
  const giusta = opzioni[n] === q.giusta;
  if (giusta) giro.giuste++;
  registraRip("q", q.id, giusta);
}

// ---------- tre cose che ricordi (la stessa domanda che il bot fa qualche ora dopo la lezione) ----------
function richiami() {
  const out = { ...(S.rip.richiami || {}) };
  for (const r of ripLocale()) if (r.t === "r") out[r.id] = { data: r.d, n: r.e };
  return out;
}
function daRicordare() {   // stessa regola del bot (lezione_da_ricordare in scripts/comune.py), ma anche se già chiesta
  const fatti = richiami(), ieri = aggiungiGiorni(OGGI, -1), limite = new Date(Date.now() - 3 * 36e5);
  const ora = iso(limite) < iso(new Date()) ? "00:00" : limite.toTimeString().slice(0, 5);
  return Object.entries(S.prog).filter(([id, p]) => !id.endsWith("g7") && fatti[id]?.n === undefined
      && (p.fatta === ieri || (p.fatta === OGGI && (p.ora || "") <= ora)))
    .sort(([a, x], [b, y]) => (y.fatta + (y.ora || "") + b).localeCompare(x.fatta + (x.ora || "") + a))[0]?.[0];
}
function invitoRichiamo() {
  const l = S.lezioni.find(x => x.id === daRicordare());
  return l ? `<a class="card row" href="#/richiamo/${l.id}" style="text-decoration:none;color:inherit;justify-content:space-between">
    <span>💭 <b>Tre cose che ricordi</b> di «${esc(l.titolo)}»</span><span class="muted">Prova →</span></a>` : "";
}
let ricordo = null;   // { id, testo, punti }
async function vistaRichiamo(id) {
  const l = S.lezioni.find(x => x.id === id);
  if (!l || !l.file) return `<p>Lezione non trovata.</p>`;
  if (ricordo?.id !== id) ricordo = { id, testo: "", punti: false };
  const testa = `${chipArea(l.area)}<h1>💭 Tre cose che ricordi</h1><p><b>${esc(l.titolo)}</b></p>`;
  if (ricordo.voto !== undefined) return `${testa}<div class="card flash"><div class="q">${ricordo.voto} su 3</div>
    <p class="muted">${ricordo.voto < 2 ? "È normale: averci provato aiuta già. Rileggi con calma le parti che ti erano sfuggite." : "Bene: riprenderle da solo, senza rileggere, è quello che le fissa."}</p>
    <a class="btn" href="#/lezione/${id}">Rileggi la lezione</a></div>${boxSincro()}`;
  if (!ricordo.punti) return `${testa}<div class="card appunti"><p style="margin-top:0">Senza riaprire la lezione: che cosa ti è rimasto? Scrivi tre cose, anche a metà. È lo sforzo di ripescarle che le fissa.</p>
    <textarea id="ricordo" rows="5" maxlength="3000" placeholder="1. …\n2. …\n3. …">${esc(ricordo.testo)}</textarea>
    <button class="btn" data-confronta>Confronta con i punti chiave</button></div>`;
  const breve = (await (await fetch(l.file)).text()).match(/^## In breve\s*\n([\s\S]*?)(?=^## )/m)?.[1] || "";
  const carte = S.cards.filter(c => c.lezione === id && c.ess && c.area === l.area);
  return `${testa}${ricordo.testo ? `<div class="card"><small class="muted">Hai ricordato</small><p style="margin-bottom:0">${esc(ricordo.testo).replace(/\n/g, "<br>")}</p></div>` : ""}
    <div class="card"><small class="muted">I punti chiave</small>${markdown(breve)}<ul>${carte.map(c => `<li>${inline(c.d)}<br><b>${inline(c.r)}</b></li>`).join("")}</ul></div>
    <div class="card"><p style="margin-top:0">Quante cose giuste avevi ricordato?</p><div class="voti">${[0, 1, 2, 3].map(n => `<button class="voto" data-ricordate="${n}">${n}</button>`).join("")}</div></div>`;
}
function votaRicordo(n) {
  registraRip("r", ricordo.id, n);
  if (ricordo.testo) localStorage.setItem(chiave(CHIAVE_APPUNTI),
    JSON.stringify([...appuntiLocali(), { id: ricordo.id, testo: ricordo.testo, data: OGGI, daInviare: true }]));
  ricordo.voto = n;
  inviaRipasso();
}

// ---------- verifica ogni 30 giorni (le domande le sceglie il bot: sono le stesse su Telegram) ----------
function verifiche() {   // con le risposte date qui e non ancora registrate; vale la prima risposta
  const v = structuredClone(S.rip.verifiche || []);
  for (const r of ripLocale()) if (r.t === "v") {
    const x = v.findLast(y => y.domande.includes(r.id));
    if (x && !(r.id in x.esiti)) x.esiti[r.id] = r.e;
  }
  return v;
}
const domandeMancanti = v => v.chiusa ? [] : v.domande.filter(d => !(d in v.esiti) && S.quiz.some(q => q.id === d));
function invitoVerifica() {
  const v = verifiche().at(-1), n = v ? domandeMancanti(v).length : 0;
  return n ? `<a class="card row" href="#/verifica" style="text-decoration:none;color:inherit;justify-content:space-between">
    <span>🎓 <b>Verifica dei ${v.n * 30} giorni</b>: ${n} domande</span><span class="muted">Inizia →</span></a>` : "";
}
const percento = e => Math.round(100 * e.reduce((a, b) => a + b, 0) / e.length);
function esitoVerifica(v, prima) {
  const lez = Object.fromEntries(S.lezioni.map(l => [l.id, l])), di = q => lez[q.replace(/-[^-]*$/, "")];
  const voci = Object.entries(v.esiti), titolo = `Verifica dei ${v.n * 30} giorni`;
  if (!voci.length) return `<div class="card"><b>${titolo}</b><p class="muted">Saltata.</p></div>`;
  const righe = Object.entries(S.aree).map(([a, nome]) => {
    const e = voci.filter(([q]) => di(q).area === a).map(x => x[1]);
    return e.length ? `<div class="arearow"><span><i class="dot" style="background:${colore(a)}"></i> ${esc(nome)}</span>
      <span class="muted">${e.reduce((x, y) => x + y, 0)}/${e.length}</span><div class="bar"><div style="width:${percento(e)}%;background:${colore(a)}"></div></div></div>` : "";
  }).join("");
  const mese = aggiungiGiorni(v.data, -30), rec = voci.filter(([q]) => di(q).data >= mese).map(x => x[1]), vec = voci.filter(([q]) => di(q).data < mese).map(x => x[1]);
  const riprendere = [...new Set(voci.filter(x => !x[1]).map(([q]) => di(q)))];
  return `<div class="card"><div class="q" style="font-size:22px"><b>${voci.filter(x => x[1]).length}/${voci.length}</b> · ${percento(voci.map(x => x[1]))}%</div>
      <p class="muted">${titolo}, ${v.data.split("-").reverse().join("/")}${prima && Object.keys(prima.esiti).length ? ` · la volta prima ${percento(Object.values(prima.esiti))}%` : ""}
      ${rec.length && vec.length ? `<br>Lezioni dell'ultimo mese ${percento(rec)}% · più vecchie ${percento(vec)}%` : ""}</p>${righe}</div>
    ${riprendere.length ? `<h2 class="sec">Da riprendere</h2><div class="card list">${riprendere.map(voceLista).join("")}</div>` : ""}`;
}
let sceltaVerifica = null;   // { q, scelta }: la domanda appena risposta, finché non si preme Avanti
function vistaVerifica() {
  const tutte = verifiche(), v = tutte.at(-1), intro = schedeRipasso("verifica");
  const mancano = v ? domandeMancanti(v) : [];
  if (sceltaVerifica || mancano.length) {
    const id = sceltaVerifica?.q || mancano[0], q = S.quiz.find(x => x.id === id), scelta = sceltaVerifica?.scelta;
    const opzioni = [q.giusta, ...q.sbagliate].sort((a, b) => ordine(a + q.id) - ordine(b + q.id));   // mescolate, ma sempre uguali
    return `${intro}<p class="muted">Verifica dei ${v.n * 30} giorni · domanda ${v.domande.indexOf(id) + 1} di ${v.domande.length} · senza guardare le lezioni</p>
      <div class="card"><p class="domanda">${esc(q.domanda)}</p><div class="opzioni">${opzioni.map(o =>
        `<button class="opzione${scelta === undefined ? "" : o === q.giusta ? " giusta" : o === scelta ? " sbagliata" : " spenta"}" ${scelta === undefined ? "" : "disabled"} data-verifica="${esc(o)}">${esc(o)}</button>`).join("")}</div>
      ${scelta === undefined ? "" : `<p class="spiega">${scelta === q.giusta ? "✅ Giusto." : "❌ Era: <b>" + esc(q.giusta) + "</b>."} ${esc(q.spiegazione || "")}</p>
        <button class="btn" style="width:100%" data-verifica-avanti>${mancano.length ? "Avanti" : "Vedi i risultati"}</button>`}</div>${boxSincro()}`;
  }
  const inizio = S.lezioni[0].data, passati = Math.round((new Date(OGGI + "T12:00:00") - new Date(inizio + "T12:00:00")) / 864e5);
  const prossima = aggiungiGiorni(inizio, Math.max(1, Math.floor(passati / 30) + 1) * 30);
  return `${intro}<p class="muted">Ogni 30 giorni due domande per area sulle lezioni che hai fatto, comprese quelle vecchie: così vedi che cosa è rimasto davvero. La prossima è ${dataIt(prossima)}.</p>
    ${tutte.map((x, i) => esitoVerifica(x, tutte[i - 1])).reverse().join("")}${tutte.length ? boxSincro() : ""}`;
}
const ordine = s => [...s].reduce((h, c) => Math.imul(h ^ c.charCodeAt(0), 16777619) >>> 0, 2166136261);

// ---------- router ----------
async function render() {
  const [, vista = "oggi", arg] = (location.hash || "#/oggi").split("/");
  document.querySelectorAll(".tabs a").forEach(a => a.classList.toggle("on", a.dataset.tab === (vista === "lezione" ? "" : vista === "mappa" ? "tempo" : ["quiz", "verifica", "richiamo"].includes(vista) ? "ripasso" : vista)));
  const viste = { oggi: vistaOggi, calendario: vistaCalendario, archivio: vistaArchivio, progressi: vistaProgressi, ripasso: vistaRipasso, quiz: vistaQuiz, verifica: vistaVerifica, tempo: vistaTempo, mappa: vistaMappa };
  try {
    $app.innerHTML = vista === "lezione" ? await vistaLezione(arg) : vista === "richiamo" ? await vistaRichiamo(arg) : vista === "parole" ? vistaParole(arg) : await (viste[vista] || vistaOggi)();
    if (vista === "mappa") disegnaMappa();
  } catch (e) {
    $app.innerHTML = `<p class="muted">Errore nel caricamento: ${esc(e.message)}</p>`;
  }
  const n = serie();
  document.getElementById("streak").textContent = n ? `🔥 ${n}` : "";
}

$app.addEventListener("click", e => {
  const t = e.target;
  if (t.classList.contains("spoiler")) { t.classList.toggle("open"); return; }
  if (t.dataset.ascolta) { e.preventDefault(); suona(t); return; }   // dentro una scheda chiusa: suona senza aprirla
  if (t.dataset.livello) { filtroParole = t.dataset.livello; render(); }
  if (t.dataset.ripassaParole) { nuovoGiroParole(t.dataset.ripassaParole); if (location.hash === "#/parole/ripasso") render(); else location.hash = "#/parole/ripasso"; }
  if (t.hasAttribute("data-parola-mostra")) { giroParole.mostra = true; render(); }
  if (t.dataset.parolaEsito) { rispondiParola(t.dataset.parolaEsito === "1"); render(); }
  if (t.dataset.area) { S.filtro = t.dataset.area; render(); }
  if (t.dataset.tempo) { S.filtroTempo = t.dataset.tempo; render(); }
  if (t.dataset.segna) { const [id, v] = t.dataset.segna.split(":"); segna(id, v ? +v : 0); }
  if (t.hasAttribute("data-salva-token")) {
    const v = (document.getElementById("token")?.value || "").trim();
    if (v) { localStorage.setItem(CHIAVE_TOKEN, v); avviso = ""; invioRip = ""; render(); inviaRipasso(); inviaCarteMie(); }
  }
  if (t.hasAttribute("data-scollega")) { localStorage.removeItem(CHIAVE_TOKEN); render(); }
  if (t.dataset.prima) { registraRip("p", t.dataset.prima, t.dataset.esatta === "1"); render(); }
  if (t.dataset.velocita) {
    localStorage.setItem("sh-velocita", t.dataset.velocita);
    const a = t.closest(".audio").querySelector("audio");
    a.playbackRate = +t.dataset.velocita;
    t.parentElement.querySelectorAll("button").forEach(b => b.classList.toggle("on", b === t));
  }
  if (t.dataset.salvaAppunto) salvaAppunto(t.dataset.salvaAppunto);
  if (t.hasAttribute("data-confronta")) { ricordo.testo = document.getElementById("ricordo").value.trim(); ricordo.punti = true; render(); }
  if (t.dataset.ricordate) { votaRicordo(+t.dataset.ricordate); render(); }
  if (t.dataset.verifica) {
    const id = domandeMancanti(verifiche().at(-1))[0], q = S.quiz.find(x => x.id === id);
    registraRip("v", id, t.dataset.verifica === q.giusta);
    sceltaVerifica = { q: id, scelta: t.dataset.verifica };
    render();
  }
  if (t.hasAttribute("data-verifica-avanti")) { sceltaVerifica = null; if (!domandeMancanti(verifiche().at(-1)).length) inviaRipasso(); render(); }
  if (t.hasAttribute("data-mostra")) { mostra = true; render(); }
  if (t.hasAttribute("data-extra")) { coda = codaCarte().extra.slice(0, 5); mostra = false; render(); }
  if (t.dataset.esito) { rispondi(t.dataset.esito === "1"); render(); }
  if (t.dataset.opzione) { scegliOpzione(+t.dataset.opzione); render(); }
  if (t.hasAttribute("data-avanti")) { giro.i++; giro.scelta = null; render(); }
  if (t.hasAttribute("data-nuovo-giro")) { nuovoGiro(); render(); }
  if (t.hasAttribute("data-invia-rip")) { invioRip = ""; inviaRipasso(); }
});
$app.addEventListener("keydown", e => { if (e.key === "Enter" && e.target.classList.contains("spoiler")) e.target.classList.toggle("open"); });
$app.addEventListener("input", async e => {
  if (e.target.id === "cerca-parole") { cercaParole = e.target.value; document.getElementById("risultati").innerHTML = risultatiParole(); return; }
  if (e.target.id !== "cerca") return;
  S.cerca = e.target.value;
  const tmp = document.createElement("div"); tmp.innerHTML = await vistaArchivio();
  document.getElementById("risultati").replaceWith(tmp.querySelector("#risultati"));
});
window.addEventListener("hashchange", () => { window.scrollTo(0, 0); avviso = ""; avvisoAppunto = ""; if (location.hash !== "#/quiz") giro = null; sceltaVerifica = ricordo = null; if (location.hash !== "#/parole/ripasso") giroParole = null; voceParola?.a.pause(); inviaRipasso(); render(); });
document.addEventListener("visibilitychange", () => { if (document.hidden) inviaRipasso(); });   // app chiusa a metà ripasso

// sito installabile e leggibile senza rete: le lezioni di ieri, oggi e dei prossimi 7 giorni restano sul telefono
function salvaPerOffline() {
  if (!("serviceWorker" in navigator)) return;
  const pagine = S.lezioni.filter(l => l.file && l.data >= aggiungiGiorni(OGGI, -1) && l.data <= aggiungiGiorni(OGGI, 7)).map(l => l.file);
  navigator.serviceWorker.ready.then(reg => reg.active && reg.active.postMessage({ tipo: "salva", pagine }));
}
if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js").catch(() => {});

(async () => {
  const get = f => fetch(f, { cache: "no-cache" }).then(r => r.json());
  // profilo: dall'indirizzo (?u=claudia), altrimenti l'ultimo usato su questo dispositivo, altrimenti il primo
  const config = await get("dati/config.json").catch(() => ({}));
  const utenti = config.utenti || { sagro: { data_inizio: config.data_inizio } };
  const chiesto = (new URLSearchParams(location.search).get("u") || localStorage.getItem("sh-utente") || "").toLowerCase();
  U = utenti[chiesto] ? chiesto : Object.keys(utenti)[0];
  localStorage.setItem("sh-utente", U);  // così l'app installata sulla Home riapre il profilo giusto
  const mio = `dati/utenti/${U}/`;
  const [indice, prog, cards, parole, quiz, rip, appunti] = await Promise.all([get("dati/indice.json"), get(mio + "progressi.json").catch(() => ({})),
    get("dati/flashcard.json"), get("dati/parole.json").catch(() => []),
    get("dati/quiz.json").catch(() => []), get(mio + "ripasso.json").catch(() => ({})), get(mio + "appunti.json").catch(() => ({}))]);
  // le date del programma sono quelle del primo profilo: per gli altri si spostano alla loro data di inizio
  const inizio = utenti[U].data_inizio || indice.lezioni[0].data;
  const scarto = Math.round((new Date(inizio + "T12:00:00") - new Date(indice.lezioni[0].data + "T12:00:00")) / 864e5);
  if (scarto) for (const x of [...indice.lezioni, ...cards, ...quiz, ...parole]) if (x.data) x.data = aggiungiGiorni(x.data, scarto);
  Object.assign(S, { lezioni: indice.lezioni, aree: indice.aree, prog, cards, config, quiz, rip, appunti,
    parole: Object.fromEntries(parole.map(p => [p.id, p])) });
  for (const k of ["sh-carte", "sh-segnate", "sh-rip", "sh-appunti"]) localStorage.removeItem(k);   // chiavi vecchie, senza profilo
  unisciSegnate();
  pulisciRip();
  pulisciAppunti();
  aggiornaCarteMie();
  inviaCarteMie();
  inviaRipasso();                        // risposte rimaste in sospeso dall'ultima volta
  salvaPerOffline();
  render();
})();
