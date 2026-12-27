"""Invia la lezione del giorno su Telegram e registra i pulsanti premuti.

Variabili d'ambiente: TELEGRAM_TOKEN, TELEGRAM_CHAT_ID.
Opzioni:
  --forza      invia la lezione di oggi anche se già inviata o prima dell'orario
  --id s01g1   invia una lezione specifica (implica --forza)
  --prova      non contatta Telegram: stampa i messaggi a video
  --utente claudia  profilo a cui si riferiscono le azioni dal sito (default: il primo di config.json)
  --segna s01g1:4  segna una lezione come fatta dal sito (voto facoltativo) e lo conferma su Telegram
  APPUNTO (variabile d'ambiente) "s01g1|testo"  appunto scritto sul sito
  --ripasso "carte=s01g1-2:1,parola-s01g1:0;quiz=s01g1-3:1"  esiti di flashcard e quiz fatti sul sito
Scrive changed=true in $GITHUB_OUTPUT se progressi.json è cambiato.
"""
import argparse
import html
import json
import os
import random
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.request

import audio
from comune import (ROOT, ID_CARTA, accorcia, aggiungi_carta, carte_personali, domande_prima, aggiorna_carta, aggiungi_appunto, carica_config, carica_flashcard, carica_parole, carica_programma,
                    carica_progressi, carica_quiz, carica_stato_bot, carica_essenziali, crea_verifica, estrai_flashcard, lezione_da_ricordare, registra_richiamo,
                    registra_verifica, segna_lezione, OGNI_GIORNI, INTERVALLI, coda_carte, scegli_domande, id_del_giorno, leggi_lezione,
                    mappa_lezioni, ora_locale, profili, registra_quiz, salva_progressi, salva_stato_bot, STATO_BOT)
from datetime import date

LIMITE = 3800  # Telegram accetta 4096 caratteri per messaggio: teniamo margine
GIORNI = ["Lunedì", "Martedì", "Mercoledì", "Giovedì", "Venerdì", "Sabato", "Domenica"]


# ---------- Markdown -> HTML di Telegram ----------
CAPITOLO = "\x01"  # segna i titoli dei capitoli tra md_a_telegram e capitoli()


def inline(testo):
    t = html.escape(testo, quote=False)
    t = re.sub(r"\|\|(.+?)\|\|", r"<tg-spoiler>\1</tg-spoiler>", t)
    t = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r'<a href="\2">\1</a>', t)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\*\*\*(.+?)\*\*\*", r"<b><i>\1</i></b>", t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<i>\1</i>", t)
    return t


def md_a_telegram(corpo, base_url=""):
    """Converte il markdown in paragrafi HTML per Telegram; le immagini diventano ("foto", url, didascalia)."""
    paragrafi, sezione = [], ""
    corpo = re.sub(r"^(!\[.*\]\(\S+\))[ \t]*$", r"\n\1\n", corpo, flags=re.M)  # immagini sempre isolate
    for blocco in re.split(r"\n\s*\n", corpo):
        img = re.fullmatch(r"!\[(.*)\]\((\S+)\)", blocco.strip())
        if img:
            url = img.group(2)
            if not url.startswith("http"):
                url = base_url + re.sub(r"\.svg$", ".png", url)
            paragrafi.append(("foto", url, inline(img.group(1))))
            continue
        righe_out = []
        for riga in blocco.splitlines():
            r = riga.rstrip()
            if r.startswith("# "):
                righe_out.append(f"📚 <b>{inline(r[2:]).upper()}</b>")
            elif r.startswith("## "):
                sezione = r[3:]
                righe_out.append(f"{CAPITOLO}<b>{inline(sezione)}</b>")
            elif r.startswith("### "):
                righe_out.append(f"<b><i>{inline(r[4:])}</i></b>")
            elif r.startswith("- ") and "Flashcard" in sezione and " :: " in r:
                d, a = r[2:].split(" :: ", 1)
                righe_out.append(f"• {inline(d)}\n   → <tg-spoiler>{inline(a)}</tg-spoiler>")
            elif re.match(r"^\s*[-*] ", r):
                righe_out.append("• " + inline(re.sub(r"^\s*[-*] ", "", r)))
            else:
                righe_out.append(inline(r))
        paragrafi.append("\n".join(righe_out))
    return paragrafi


def capitoli(paragrafi, richiusi=True):
    """Raccoglie ogni capitolo in un blocco: titolo in vista e testo richiuso, che si apre con un tocco.
    Restano aperti l'«In breve» e, con richiusi=False (quiz della domenica), tutto il resto."""
    paragrafi = [p for p in (p if isinstance(p, tuple) else p.strip("\n") for p in paragrafi) if p]
    if not richiusi:
        return [p if isinstance(p, tuple) else p.replace(CAPITOLO, "") for p in paragrafi]
    uscita, titolo, testi = [], "", []

    def chiudi():
        nonlocal titolo, testi
        if titolo and (not testi or "In breve" in titolo):
            uscita.append("\n".join(filter(None, [titolo, "\n\n".join(testi)])))
        elif testi:
            gruppo = []
            for t in testi + [None]:  # un capitolo molto lungo diventa più blocchi
                if gruppo and (t is None or len("\n\n".join(gruppo + [t])) > LIMITE - 300):
                    uscita.append((titolo + "\n" if titolo else "")
                                  + "<blockquote expandable>" + "\n\n".join(gruppo) + "</blockquote>")
                    titolo, gruppo = "", []
                gruppo.append(t)
        titolo, testi = "", []

    for p in paragrafi:
        if isinstance(p, tuple):
            chiudi()
            uscita.append(p)
        elif p.startswith(CAPITOLO):
            chiudi()
            titolo, _, resto = p[1:].partition("\n")
            testi = [resto] if resto.strip() else []
        else:
            testi.append(p)
    chiudi()
    return uscita


def dividi(paragrafi):
    messaggi, corrente = [], ""
    for p in paragrafi:
        if isinstance(p, tuple):  # foto: chiude il messaggio di testo in corso
            if corrente:
                messaggi.append(corrente)
                corrente = ""
            messaggi.append(p)
            continue
        while len(p) > LIMITE:  # paragrafo enorme: taglia su riga
            taglio = p.rfind("\n", 0, LIMITE)
            taglio = taglio if taglio > 0 else LIMITE
            if corrente:
                messaggi.append(corrente)
                corrente = ""
            messaggi.append(p[:taglio])
            p = p[taglio:].lstrip("\n")
        if len(corrente) + len(p) + 2 > LIMITE:
            messaggi.append(corrente)
            corrente = p
        else:
            corrente = f"{corrente}\n\n{p}" if corrente else p
    if corrente:
        messaggi.append(corrente)
    return messaggi


def link_lezione(config, id_lezione):
    """L'indirizzo della lezione sul sito, nella pagina del profilo (es. ?u=claudia); vuoto se il sito non c'è."""
    url = config.get("url_dashboard", "").rstrip("/")
    return f"{config.get('url_sito') or url + '/#/'}lezione/{id_lezione}" if url else ""


def riga_sito(link, testo="🌐 Apri la lezione sul sito"):
    return [[{"text": testo, "url": link}]] if link else []


def tastiera(id_lezione, link=""):
    return {"inline_keyboard": riga_sito(link) + [
        [{"text": "✅ Fatta", "callback_data": f"f:{id_lezione}"}],
        [{"text": f"{n}", "callback_data": f"v:{id_lezione}:{n}"} for n in range(1, 6)],
    ]}


# ---------- API Telegram ----------
class Telegram:
    def __init__(self, token, chat_id, prova=False):
        self.token, self.chat_id, self.prova = (token or "").strip(), str(chat_id).strip(), prova
        self.ignorati = 0

    def chiama(self, metodo, **params):
        if self.prova:
            if metodo == "sendPhoto":
                print("=" * 60, f"\n[FOTO] {params['photo']}\n{params['caption']}")
            if metodo == "sendPoll":
                print("=" * 60, f"\n[QUIZ] {params['question']}")
                for i, o in enumerate(params["options"]):
                    print(("  ✔ " if i == params["correct_option_id"] else "    ") + o["text"])
                print("  ℹ", params.get("explanation", ""))
            if metodo == "sendMessage":
                print("=" * 60, f"\n[{len(params['text'])} caratteri]\n{params['text']}")
                if params.get("reply_markup"):
                    print("[pulsanti]", json.dumps(params["reply_markup"], ensure_ascii=False))
            return {"ok": True, "result": []}
        req = urllib.request.Request(
            f"https://api.telegram.org/bot{self.token}/{metodo}",
            data=json.dumps(params).encode(), headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            try:
                return json.loads(e.read())
            except ValueError:
                return {"ok": False, "description": f"HTTP {e.code}"}
        except (urllib.error.URLError, OSError, ValueError) as e:  # rete lenta, timeout, risposta strana
            return {"ok": False, "description": f"{type(e).__name__}: {e}".replace(self.token, "***")}

    def foto(self, url, didascalia):
        if len(didascalia) > 1000:
            didascalia = didascalia[:990] + "…"
        r = self.chiama("sendPhoto", chat_id=self.chat_id, photo=url, caption=didascalia, parse_mode="HTML")
        if not r.get("ok"):  # immagine non raggiungibile: manda almeno il link
            ERRORI.append(f"sendPhoto {url[:80]}: {r.get('description')}")
            self.invia(f'🖼️ <a href="{html.escape(url)}">Immagine</a>: {didascalia}')

    def audio(self, url, titolo, didascalia="🎧 La lezione da ascoltare", autore="Superhuman"):
        """Manda la versione audio se è già pubblicata sul sito; altrimenti la salta in silenzio."""
        if self.prova:
            print("=" * 60, f"\n[AUDIO] {url}")
            return
        try:
            with urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=20) as r:
                if r.status != 200:
                    return
        except (urllib.error.URLError, OSError, ValueError):
            return
        r = self.chiama("sendAudio", chat_id=self.chat_id, audio=url, title=titolo, performer=autore,
                        caption=didascalia, parse_mode="HTML")
        if not r.get("ok"):
            ERRORI.append(f"sendAudio {url[-30:]}: {r.get('description')}")

    def scarica(self, file_id, dest):
        """Scarica un file mandato in chat (es. un vocale) nel repository."""
        r = self.chiama("getFile", file_id=file_id)
        percorso = (r.get("result") or {}).get("file_path") if r.get("ok") else None
        if not percorso:
            raise RuntimeError(f"getFile: {r.get('description')}")
        with urllib.request.urlopen(f"https://api.telegram.org/file/bot{self.token}/{percorso}", timeout=60) as f:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(f.read())

    def invia(self, testo, markup=None, risponde_a=None):
        params = {"chat_id": self.chat_id, "text": testo, "parse_mode": "HTML",
                  "disable_web_page_preview": True}
        if markup:
            params["reply_markup"] = markup
        if risponde_a:
            params["reply_parameters"] = {"message_id": risponde_a, "allow_sending_without_reply": True}
        r = self.chiama("sendMessage", **params)
        if not r.get("ok"):  # HTML non valido: ripiega su testo semplice
            print("Avviso: invio HTML fallito, ripiego su testo semplice:", r.get("description"), file=sys.stderr)
            params.pop("parse_mode")
            params["text"] = html.unescape(re.sub(r"<[^>]+>", "", testo))
            r = self.chiama("sendMessage", **params)
        if not r.get("ok"):
            raise RuntimeError(f"Telegram ha rifiutato il messaggio: {r}")
        return r


def testo_parola(p, titolo="La parola del giorno"):
    frasi = "\n".join(f"• <i>{inline(f)}</i>" for f in [p["esempio"], *p.get("frasi", [])])
    righe = [f"🔤 <b>{titolo}</b>\n\n<b>{html.escape(p['accento'])}</b> <i>({html.escape(p['tipo'])})</i>",
             inline(p["significato"]),
             f"<b>Da dove viene.</b> {inline(p['etimologia'])}",
             f"<b>Come si usa</b>\n{frasi}"]
    if p.get("curiosita"):
        righe.append(f"<b>Curiosità.</b> {inline(p['curiosita'])}")
    if p.get("sinonimi"):
        righe.append(f"<b>Sinonimi:</b> {inline(p['sinonimi'])}")
    return "\n\n".join(righe)


def invia_parola(tg, id_giorno, config, titolo="La parola del giorno"):
    p = carica_parole().get(id_giorno)
    if p:
        tg.invia(testo_parola(p, titolo),
                 markup={"inline_keyboard": riga_sito(link_pagina(config, f"parole/{id_giorno}"), "🔤 Scheda sul sito")})
        url = config.get("url_dashboard", "").rstrip("/")
        if url:
            tg.audio(f"{url}/audio/parole/{id_giorno}.mp3?v={audio.VERSIONE}", p["parola"],
                     f"🔊 Come si pronuncia <b>{html.escape(p['accento'])}</b>", "Pronuncia")
    return bool(p)


def senza_accenti(t):
    return "".join(c for c in unicodedata.normalize("NFD", t.lower().strip()) if not unicodedata.combining(c))


def parole_arrivate(programma, oggi):
    date_ = {l["id"]: l["data"] for l in programma["lezioni"]}
    return [p for p in carica_parole().values() if date_.get(p["id"], "9999") <= oggi.isoformat()]


def elenco_parole(tg, config, programma, oggi):
    """Tutte le parole arrivate finora, per settimana, con il significato in breve e il link alla scheda."""
    arrivate = parole_arrivate(programma, oggi)
    if not arrivate:
        tg.invia("Le parole compaiono qui dal loro giorno: la prima arriva con la prima lezione.")
        return
    settimane = {}
    for p in arrivate:
        nome, link = f"<b>{html.escape(p['accento'])}</b>", link_pagina(config, f"parole/{p['id']}")
        settimane.setdefault(int(p["id"][1:3]), []).append(
            "• " + (f'<a href="{link}">{nome}</a>' if link else nome) + f": {inline(accorcia(p['significato'], 90))}")
    blocchi = [f"🔤 <b>Le tue parole</b>: {len(arrivate)} finora. Per una scheda intera scrivi ad esempio "
               f"<code>/parola {html.escape(arrivate[-1]['parola'])}</code>."]
    blocchi += [f"<b>Settimana {s}</b>\n" + "\n".join(righe) for s, righe in sorted(settimane.items(), reverse=True)]
    messaggi = dividi(blocchi)
    for i, m in enumerate(messaggi):
        ultimo = i == len(messaggi) - 1
        tg.invia(m, markup={"inline_keyboard": [[{"text": "🃏 Ripassane 5 adesso", "callback_data": "p:5"}]]
                            + riga_sito(link_pagina(config, "parole"), "🌐 Tutte le schede sul sito")} if ultimo else None)


def ripassa_parole(tg, progressi, programma, oggi, n=5):
    """Le parole che si conoscono meno: prima mai ripassate, poi dalla scatola più bassa. Non aspetta la scadenza.
    La stessa regola è in docs/app.js (codaParole)."""
    carte = progressi.get("carte", {})
    scelte = sorted(random.sample(a := parole_arrivate(programma, oggi), len(a)),
                    key=lambda p: carte.get(f"parola-{p['id']}", {}).get("box", 0))[:n]
    for p in scelte:
        tg.invia(f"🔤 Che cosa significa <b>{html.escape(p['accento'])}</b>?\n\n→ <tg-spoiler>{inline(p['significato'])}\n"
                 f"{inline(p['esempio'])}</tg-spoiler>", markup={"inline_keyboard": [[
                     {"text": "❌ Non la sapevo", "callback_data": f"c:parola-{p['id']}:0"},
                     {"text": "✅ La sapevo", "callback_data": f"c:parola-{p['id']}:1"}]]})
    return len(scelte)


# ---------- Quiz serale ----------
def invia_quiz(tg, progressi, programma, oggi, n=3):
    date = {l["id"]: l["data"] for l in programma["lezioni"]}
    pronte = [q for q in carica_quiz() if date.get(q["lezione"], "9999") <= oggi.isoformat()]
    domande = scegli_domande(progressi, pronte, oggi, n)
    if not domande:
        return False
    tg.invia(f"🧠 <b>Ripasso della sera</b>: {len(domande)} domande sulle lezioni passate. "
             "Tocca la risposta: Telegram ti dice subito se è giusta.")
    aperti = progressi.setdefault("quiz_aperti", {})
    for q in domande:
        opzioni = [q["giusta"]] + q["sbagliate"]
        random.shuffle(opzioni)
        giusta = opzioni.index(q["giusta"])
        r = tg.chiama("sendPoll", chat_id=tg.chat_id, question=q["domanda"][:300],
                      options=[{"text": o[:100]} for o in opzioni], type="quiz", is_anonymous=False,
                      correct_option_id=giusta, explanation=q.get("spiegazione", "")[:200])
        if not r.get("ok"):
            ERRORI.append(f"sendPoll {q['id']}: {r.get('description')}")
            continue
        poll = (r.get("result") or {}).get("poll", {}) if isinstance(r.get("result"), dict) else {}
        if poll.get("id"):
            aperti[poll["id"]] = {"q": q["id"], "giusta": giusta}
        progressi.setdefault("quiz", {}).setdefault(q["id"], {})["ultima"] = oggi.isoformat()
    for vecchio in list(aperti)[:-40]:  # tiene solo i quiz recenti
        del aperti[vecchio]
    return True


def registra_risposta(tg, pa, progressi, config, programma):
    if str(pa.get("user", {}).get("id")) != tg.chat_id:
        tg.ignorati += 1
        return
    info = progressi.get("quiz_aperti", {}).pop(pa.get("poll_id"), None)
    if not info or not pa.get("option_ids"):
        return
    esatta = pa["option_ids"][0] == info["giusta"]
    if info.get("prima"):  # domanda prima di leggere: è un'ipotesi, non entra nelle statistiche del quiz
        progressi.setdefault("prima", {})[info["q"]] = int(esatta)
    elif info.get("verifica"):
        completa = registra_verifica(progressi, info["q"], esatta, ora_locale().date())
        if completa:
            invia_esito(tg, progressi, completa, config, programma)
    else:
        registra_quiz(progressi, info["q"], esatta, ora_locale().date())


def invia_domande_prima(tg, progressi, id_lezione):
    """Due domande prima di leggere: indovinare (anche sbagliando) rende più curiosi e fa ricordare meglio."""
    domande = domande_prima(id_lezione)
    if not domande:
        return False
    tg.invia("🤔 <b>Prima di leggere, prova a indovinare.</b> Non conta se sbagli: le risposte sono nella lezione, "
             "e cercarle la rende più facile da ricordare.")
    aperti = progressi.setdefault("quiz_aperti", {})
    for q in domande:
        opzioni = [q["giusta"]] + q["sbagliate"]
        random.shuffle(opzioni)
        giusta = opzioni.index(q["giusta"])
        r = tg.chiama("sendPoll", chat_id=tg.chat_id, question=q["domanda"][:300],
                      options=[{"text": o[:100]} for o in opzioni], type="quiz", is_anonymous=False,
                      correct_option_id=giusta, explanation="La trovi spiegata nella lezione di oggi.")
        poll = (r.get("result") or {}).get("poll", {}) if isinstance(r.get("result"), dict) else {}
        if poll.get("id"):
            aperti[poll["id"]] = {"q": q["id"], "giusta": giusta, "prima": True}
    return True


# ---------- Flashcard (stesso ripasso a scatole del sito) ----------
def invia_carte(tg, progressi, oggi, n=10, programma=None, config=None, facoltative=False):
    """Manda le flashcard in scadenza: risposta nascosta come spoiler e due pulsanti per dire se la sapevi."""
    tutte = carica_flashcard(programma) + carte_personali(progressi)
    config = config or {}
    dovute, extra = coda_carte(progressi, tutte, oggi, config.get("carte_nuove", 8))
    if facoltative:
        dovute = extra
    if not dovute:
        return 0
    scelte = dovute[:n]
    random.shuffle(scelte)
    sito = config.get("url_sito")
    altre = ""
    if len(dovute) > n:
        dove = f'<a href="{sito}ripasso">continua sul sito</a>' if sito else "continua sul sito"
        altre = f" Ne restano altre {len(dovute) - n}: {dove}, oppure rispondi a queste e scrivi {'/altre' if facoltative else '/ripasso'}."
    titolo = f"{len(scelte)} facoltative" if facoltative else f"{len(scelte)} da ripassare"
    tg.invia(f"🃏 <b>Flashcard</b>: {titolo}. Prova a rispondere, tocca la parte "
             f"nascosta per controllare e dimmi se la sapevi.{altre}")
    for c in scelte:
        testa = "🔗 <b>Collega due lezioni</b> (rispondi a voce, poi controlla)\n" if c["area"] == "legami" else ""
        tg.invia(f"{testa}❓ {inline(c['d'])}\n\n→ <tg-spoiler>{inline(c['r'])}</tg-spoiler>", markup={"inline_keyboard": [[
            {"text": "❌ Non la sapevo", "callback_data": f"c:{c['id']}:0"},
            {"text": "✅ La sapevo", "callback_data": f"c:{c['id']}:1"}]]})
    return len(scelte)


def applica_ripasso(tg, progressi, testo, oggi, config, programma):
    """Esiti arrivati dal sito: 'carte=id:1,id:0;quiz=id:1'. Applicati in ordine, come sul sito."""
    lotto = re.search(r"(?:^|;)lotto=([a-z0-9]{1,12})(?:;|$)", testo)
    if lotto and lotto.group(1) in progressi.get("lotti_web", []):  # il sito rimanda i lotti senza conferma
        return False
    carte = sapute = giuste = domande = 0
    richiami, completa, verifica = [], None, 0
    for parte in testo.split(";"):
        tipo, _, voci = parte.partition("=")
        if tipo == "lotto" and re.fullmatch(r"[a-z0-9]{1,12}", voci):  # il sito lo usa per sapere che è arrivato
            progressi["lotti_web"] = (progressi.get("lotti_web", []) + [voci])[-30:]
            continue
        for voce in filter(None, voci.split(",")):
            id_, _, esito = voce.rpartition(":")
            if tipo == "richiamo" and re.fullmatch(r"s\d\dg[1-6]", id_) and esito in ("0", "1", "2", "3"):
                registra_richiamo(progressi, id_, int(esito), oggi)
                richiami.append(f"{id_}: {esito} cose su 3")
                continue
            if not re.fullmatch(ID_CARTA, id_) or esito not in ("0", "1"):
                continue
            if tipo == "carte":
                aggiorna_carta(progressi, id_, esito == "1", oggi)
                carte, sapute = carte + 1, sapute + (esito == "1")
            elif tipo == "prima":
                progressi.setdefault("prima", {})[id_] = int(esito)
            elif tipo == "verifica":
                completa = registra_verifica(progressi, id_, esito == "1", oggi) or completa
                verifica += 1
            elif tipo == "quiz":
                registra_quiz(progressi, id_, esito == "1", oggi)
                domande, giuste = domande + 1, giuste + (esito == "1")
    if domande:
        progressi["ultimo_quiz"] = oggi.isoformat()  # niente doppione del quiz serale
    pezzi = ([f"{carte} flashcard ripassate ({sapute} sapute)"] if carte else []) + \
            ([f"quiz {giuste}/{domande}"] if domande else []) + \
            ([f"ricordate di {r}" for r in richiami]) + ([f"{verifica} risposte della verifica"] if verifica else [])
    if pezzi:
        tg.invia("🌐 Dal sito: " + ", ".join(pezzi) + " ✅")
    if completa:
        invia_esito(tg, progressi, completa, config, programma)
    return bool(pezzi) or bool(lotto)


# ---------- Tre cose che ricordi (richiamo libero, qualche ora dopo la lezione) ----------
def link_pagina(config, pagina):
    return config["url_sito"] + pagina if config.get("url_dashboard") else ""


def chiedi_richiamo(tg, progressi, id_l, config, programma, oggi):
    titolo = next(l["titolo"] for l in programma["lezioni"] if l["id"] == id_l)
    tg.invia(f"💭 <b>Tre cose che ricordi</b>\n\nSenza riaprirla: che cosa ti è rimasto di "
             f"<b>{html.escape(titolo, quote=False)}</b>?\nScrivimi tre cose, oppure mandami un vocale. "
             "Vanno bene anche a metà: è lo sforzo di ripescarle che le fissa. Poi ti mostro i punti chiave.",
             markup={"inline_keyboard": [[{"text": "👀 Non mi viene altro: mostra i punti chiave", "callback_data": f"m:{id_l}"}]]
                     + riga_sito(link_pagina(config, f"richiamo/{id_l}"), "🌐 Rispondi sul sito")})
    progressi.setdefault("richiami", {})[id_l] = {"data": oggi.isoformat()}
    progressi["richiamo_aperto"] = {"id": id_l, "data": oggi.isoformat()}


def mostra_punti(tg, id_l, config, file_lezioni):
    """I punti chiave da confrontare con quello che si ricordava: l'«In breve» e le quattro carte essenziali."""
    if id_l not in file_lezioni:
        return
    _, corpo = leggi_lezione(file_lezioni[id_l])
    m = re.search(r"^## In breve\s*\n(.*?)(?=^## |\Z)", corpo, re.S | re.M)
    carte = estrai_flashcard(corpo)
    punti = [f"• {inline(carte[i - 1][0])}\n   → {inline(carte[i - 1][1])}"
             for i in carica_essenziali().get(id_l, (1, 2, 3, 4)) if i <= len(carte)]
    tg.invia("🔍 <b>I punti chiave</b>\n\n" + (inline(m.group(1).strip()) + "\n\n" if m else "") + "\n".join(punti)
             + "\n\nQuante cose giuste avevi ricordato?",
             markup={"inline_keyboard": [[{"text": t, "callback_data": f"r:{id_l}:{n}"}
                                          for n, t in enumerate(("Nessuna", "1", "2", "3"))]]})


# ---------- Verifica ogni 30 giorni ----------
def invia_verifica(tg, progressi, v):
    """Manda come quiz di Telegram le domande della verifica ancora senza risposta."""
    domande = {q["id"]: q for q in carica_quiz()}
    mancano = [domande[i] for i in v["domande"] if i not in v["esiti"] and i in domande]
    if not mancano:
        return False
    tg.invia(f"🎓 <b>Verifica dei {v['n'] * OGNI_GIORNI} giorni</b>: {len(mancano)} domande, due per area, sulle lezioni che "
             "hai fatto. Servono pochi minuti; alla fine ti dico come sei andato in ogni area.")
    aperti = progressi.setdefault("quiz_aperti", {})
    for q in mancano:
        opzioni = [q["giusta"]] + q["sbagliate"]
        random.shuffle(opzioni)
        giusta = opzioni.index(q["giusta"])
        r = tg.chiama("sendPoll", chat_id=tg.chat_id, question=q["domanda"][:300],
                      options=[{"text": o[:100]} for o in opzioni], type="quiz", is_anonymous=False,
                      correct_option_id=giusta, explanation=q.get("spiegazione", "")[:200])
        if not r.get("ok"):
            ERRORI.append(f"sendPoll {q['id']}: {r.get('description')}")
            continue
        poll = (r.get("result") or {}).get("poll", {}) if isinstance(r.get("result"), dict) else {}
        if poll.get("id"):
            aperti[poll["id"]] = {"q": q["id"], "giusta": giusta, "verifica": True}
    v["inviata"] = True
    return True


def percento(esiti):
    return round(100 * sum(esiti) / len(esiti)) if esiti else None


def invia_esito(tg, progressi, v, config, programma):
    """Risultati per area, confronto con la verifica prima e lezioni da riprendere. Chiude la verifica."""
    v["chiusa"] = True
    lezioni = {l["id"]: l for l in programma["lezioni"]}
    di = {q: lezioni[q.rsplit("-", 1)[0]] for q in v["domande"]}
    esiti = v["esiti"]
    if not esiti:
        tg.invia("🎓 Verifica saltata, nessun problema: la prossima arriva tra un mese.")
        return
    righe = [f"🎓 <b>Verifica dei {v['n'] * OGNI_GIORNI} giorni</b>: <b>{sum(esiti.values())}/{len(esiti)}</b> "
             f"({percento(list(esiti.values()))}%)"]
    prima = next((x for x in reversed(progressi["verifiche"]) if x["n"] < v["n"] and x["esiti"]), None)
    if prima:
        righe.append(f"La volta scorsa: {percento(list(prima['esiti'].values()))}%")
    righe.append("")
    for area, nome in programma["aree"].items():
        e = [x for q, x in esiti.items() if di[q]["area"] == area]
        if e:
            righe.append(f"{'✅' if all(e) else '🟡' if any(e) else '❌'} {html.escape(nome, quote=False)}: {sum(e)}/{len(e)}")
    mese_fa = (date.fromisoformat(v["data"]).toordinal() - OGNI_GIORNI)
    vecchie = [x for q, x in esiti.items() if date.fromisoformat(di[q]["data"]).toordinal() < mese_fa]
    recenti = [x for q, x in esiti.items() if date.fromisoformat(di[q]["data"]).toordinal() >= mese_fa]
    if vecchie and recenti:
        righe.append(f"\n🕰️ Lezioni dell'ultimo mese: {percento(recenti)}% · più vecchie: {percento(vecchie)}%")
    riprendere = list(dict.fromkeys(di[q]["id"] for q, x in esiti.items() if not x))
    if riprendere:
        righe.append("\n↩️ Da riprendere:")
        for i in riprendere:
            nome, link = html.escape(lezioni[i]["titolo"], quote=False), link_lezione(config, i)
            righe.append("• " + (f'<a href="{link}">{nome}</a>' if link else nome))
        righe.append("\nLe domande sbagliate tornano per prime nel quiz della sera.")
    else:
        righe.append("\nTutto giusto: complimenti 👏")
    if len(esiti) < len(v["domande"]):
        righe.append(f"\n{len(v['domande']) - len(esiti)} domande sono rimaste senza risposta e non contano.")
    tg.invia("\n".join(righe), markup={"inline_keyboard": riga_sito(link_pagina(config, "verifica"), "🌐 Vedi sul sito")})


# ---------- Appunti, ricerca, bilancio ----------
def lezione_appunto(testo, oggi, config):
    """'s01g3 bla bla' -> ('s01g3', 'bla bla'); altrimenti la lezione di oggi."""
    m = re.match(r"\s*(s\d\dg[1-7])\b[\s:,.-]*(.*)", testo or "", re.S | re.I)
    if m:
        return m.group(1).lower(), m.group(2)
    return id_del_giorno(oggi, config["data_inizio"]), testo or ""


def salva_messaggio(tg, progressi, config, programma, file_lezioni, oggi, testo="", voice=None):
    """Un messaggio libero è un appunto; se è la risposta a «tre cose che ricordi», seguono i punti chiave."""
    aperto = progressi.get("richiamo_aperto") or {}
    risposta = aperto.get("data") == oggi.isoformat() and not re.match(r"\s*s\d\dg[1-7]\b", testo, re.I)
    if risposta:
        testo = f"{aperto['id']} {testo}"
    if salva_appunto(tg, progressi, config, programma, oggi, testo=testo, voice=voice) and risposta:
        progressi.pop("richiamo_aperto")
        mostra_punti(tg, aperto["id"], config, file_lezioni)


def salva_appunto(tg, progressi, config, programma, oggi, testo=None, voice=None):
    id_l, testo = lezione_appunto(testo, oggi, config)
    if not id_l:
        tg.invia("Il percorso non è ancora iniziato: per legare l'appunto a una lezione scrivi ad esempio "
                 "<code>s01g1 le mie tre righe…</code>")
        return False
    if not testo.strip() and not voice:
        tg.invia("Scrivi il testo dell'appunto dopo il codice della lezione, ad esempio <code>s01g1 Talete…</code>")
        return False
    percorso = None
    if voice:
        percorso = f"appunti/voce/{config.get('utente', 'sagro')}/{id_l}-{ora_locale(config.get('fuso_orario', 'Europe/Rome')).strftime('%Y%m%d-%H%M%S')}.ogg"
        if not tg.prova:
            tg.scarica(voice["file_id"], ROOT / percorso)
    aggiungi_appunto(progressi, id_l, oggi, testo=testo, voce=percorso)
    info = next((l for l in programma["lezioni"] if l["id"] == id_l), None)
    d = int(voice.get("duration", 0)) if voice else 0
    durata = f" ({d // 60}:{d % 60:02d})" if voice else ""
    url = config.get("url_dashboard", "").rstrip("/")
    sito = config.get("url_sito") or url + "/#/"  # pagina del profilo (es. ?u=claudia)
    link = f' · <a href="{sito}lezione/{id_l}">sul sito</a>' if url else ""
    titolo = html.escape(info["titolo"] if info else id_l, quote=False)
    tg.invia(f"📝 {'Vocale' if voice else 'Appunto'}{durata} salvato per <b>{titolo}</b>{link}.\n"
             "Scritto per sbaglio? /annulla lo toglie.")
    return True


def annulla_appunto(tg, progressi):
    id_l = progressi.get("ultimo_appunto")
    lista = progressi.get("appunti", {}).get(id_l) or []
    if not lista:
        tg.invia("Non c'è nessun appunto recente da togliere.")
        return False
    tolto = lista.pop()
    if not lista:
        progressi["appunti"].pop(id_l)
    if tolto.get("voce"):
        (ROOT / tolto["voce"]).unlink(missing_ok=True)
    progressi.pop("ultimo_appunto", None)
    tg.invia(f"🗑️ Tolto l'ultimo appunto di <b>{id_l}</b>.")
    return True


def mostra_appunti(tg, progressi, id_l):
    lista = progressi.get("appunti", {}).get(id_l) or []
    if not lista:
        tg.invia(f"Nessun appunto per {id_l}. Scrivimi le tue tre righe o mandami un vocale dopo la lezione.")
        return
    righe = [f"📝 <b>I tuoi appunti su {id_l}</b>"]
    for a in lista:
        righe.append(f"<i>{a['data']}</i> " + (inline(a["testo"]) if a.get("testo") else "")
                     + (" 🎙️ vocale" if a.get("voce") else ""))
    tg.invia("\n\n".join(righe)[:3900])


def cerca(tg, parola, config, programma, file_lezioni, oggi):
    q = parola.strip().lower()
    if len(q) < 3:
        tg.invia("Scrivi almeno tre lettere, ad esempio: /cerca Machiavelli")
        return
    prima_dell_inizio = oggi.isoformat() < config["data_inizio"]
    arrivate = [l for l in programma["lezioni"] if l["id"] in file_lezioni and l["area"] != "ripasso"  # niente spoiler dei quiz
                and (prima_dell_inizio or l["data"] <= oggi.isoformat())]
    url = config.get("url_dashboard", "").rstrip("/")
    sito = config.get("url_sito") or url + "/#/"  # pagina del profilo (es. ?u=claudia)
    trovate = []
    for l in arrivate:
        meta, corpo = leggi_lezione(file_lezioni[l["id"]])
        testo = re.sub(r"!\[[^\]]*\]\([^)]*\)|[#*_>|]", "", corpo)
        testo = re.sub(r"\s+", " ", testo)
        n = testo.lower().count(q)
        if not n:
            continue
        i = testo.lower().find(q)
        a, b = max(0, i - 70), i + len(q) + 90
        brano = (html.escape(testo[a:i], quote=False) + "<b>" + html.escape(testo[i:i + len(q)], quote=False)
                 + "</b>" + html.escape(testo[i + len(q):b], quote=False))
        titolo = html.escape(meta.get("titolo", l["titolo"]), quote=False)
        link = f'<a href="{sito}lezione/{l["id"]}">{titolo}</a>' if url else titolo
        trovate.append((n, f"• {link} ({l['id']}, {n} {'volta' if n == 1 else 'volte'})\n   …{brano}…"))
    if not trovate:
        tg.invia(f"Nessuna lezione arrivata finora parla di «{html.escape(parola)}».")
        return
    trovate.sort(key=lambda t: -t[0])
    altre = f"\n\n…e altre {len(trovate) - 8}: cercale nell'Archivio del sito." if len(trovate) > 8 else ""
    tg.invia(f"🔎 <b>{html.escape(parola)}</b> compare in {len(trovate)} lezioni:\n\n"
             + "\n\n".join(t[1] for t in trovate[:8]) + altre)


def invia_bilancio(tg, progressi, programma, config, oggi):
    """Il riepilogo degli ultimi 7 giorni: lezioni, voti, quiz, flashcard, appunti e salute del sistema."""
    from datetime import timedelta
    giorni = [(oggi - timedelta(days=i)).isoformat() for i in range(7)]
    sett = [l for l in programma["lezioni"] if l["data"] in giorni]
    if not sett:
        return False
    n_sett = sett[-1]["settimana"]
    lez = progressi["lezioni"]
    da_fare = [l for l in sett if l["area"] != "ripasso"]
    fatte = [l for l in da_fare if l["id"] in lez]
    voti = [lez[l["id"]]["voto"] for l in fatte if "voto" in lez[l["id"]]]
    storico = progressi.get("storico", {})

    def somma(tipo):
        v = [storico.get(g, {}).get(tipo, [0, 0]) for g in giorni]
        return sum(x[0] for x in v), sum(x[1] for x in v)
    qg, qt = somma("q")
    cg, ct = somma("c")
    imparate = sum(1 for c in progressi.get("carte", {}).values() if c["box"] >= 4)
    appunti = [a for lista in progressi.get("appunti", {}).values() for a in lista if a["data"] in giorni]
    vocali = sum(1 for a in appunti if a.get("voce"))
    errori = sum(storico.get(g, {}).get("errori", 0) for g in giorni)

    righe = [f"📊 <b>Il bilancio della settimana {n_sett}</b>", ""]
    righe.append(f"📚 Lezioni: <b>{len(fatte)}/{len(da_fare)}</b>"
                 + (f" · capite in media <b>{sum(voti) / len(voti):.1f}/5</b>" if voti else ""))
    righe.append(f"🔥 Giorni di fila: <b>{serie(progressi, oggi + timedelta(days=1))}</b>")
    righe.append(f"🧠 Quiz: <b>{qg}/{qt}</b> giuste ({round(100 * qg / qt)}%)" if qt
                 else "🧠 Quiz: nessuna risposta questa settimana")
    righe.append(f"🃏 Flashcard: {ct} ripassate, {cg} sapute · <b>{imparate}</b> imparate in tutto" if ct
                 else f"🃏 Flashcard: nessun ripasso questa settimana ({imparate} imparate in tutto)")
    righe.append((f"📝 Appunti: <b>{len(appunti)}</b>" + (f", di cui {vocali} vocali" if vocali else "")) if appunti
                 else "📝 Appunti: nessuno. Prova a spiegare la lezione a voce in 2 minuti e mandami il vocale.")

    ricordi = [r["n"] for r in progressi.get("richiami", {}).values() if "n" in r and r["data"] in giorni]
    if ricordi:
        righe.append(f"💭 Tre cose che ricordi: {len(ricordi)} volte, in media <b>{sum(ricordi) / len(ricordi):.1f} su 3</b>")

    per_area = {}
    for l in programma["lezioni"]:
        if "voto" in lez.get(l["id"], {}):
            per_area.setdefault(l["area"], []).append(lez[l["id"]]["voto"])
    deboli = sorted((sum(v) / len(v), a) for a, v in per_area.items() if sum(v) / len(v) < 3.5)
    if deboli:
        righe.append(f"\n🎯 Da rinforzare: <b>{html.escape(programma['aree'][deboli[0][1]], quote=False)}</b> (media {deboli[0][0]:.1f})")
    url = config.get("url_dashboard", "").rstrip("/")
    sito = config.get("url_sito") or url + "/#/"  # pagina del profilo (es. ?u=claudia)
    riprendere = [l for l in da_fare if l["id"] not in lez or lez[l["id"]].get("voto", 5) <= 2]
    if riprendere:
        righe.append("\n↩️ Da riprendere:")
        for l in riprendere:
            perche = "saltata" if l["id"] not in lez else f"voto {lez[l['id']]['voto']}"
            nome = html.escape(l["titolo"], quote=False)
            righe.append("• " + (f'<a href="{sito}lezione/{l["id"]}">{nome}</a>' if url else nome) + f" ({perche})")
    righe.append("\n⚙️ Sistema: " + ("tutto regolare ✅" if not errori else
                 f"{errori} errori di collegamento (di solito passeggeri; i dettagli sono in dati/progressi.json)"))
    if da_fare and len(fatte) == len(da_fare):
        righe.append("\nSettimana completa: complimenti 👏")
    tg.invia("\n".join(righe))
    return True


# ---------- Avvisi ----------
def controlla_avvisi(tg, progressi, config, oggi):
    """Token GitHub in scadenza e avvio periodico di cron-job.org fermo. Al massimo un avviso al giorno per tipo."""
    from datetime import date, datetime, timezone
    cambiato = False
    scad = config.get("scadenza_token_github")
    if scad and progressi.get("avviso_token") != oggi.isoformat():
        giorni = (date.fromisoformat(scad) - oggi).days
        if giorni in (30, 14, 7, 3, 2, 1) or giorni <= 0:
            stato = ("è <b>scaduto</b>" if giorni < 0 else "scade <b>oggi</b>" if giorni == 0
                     else f"scade tra <b>{giorni} giorni</b>")
            tg.invia(f"⚠️ Il token GitHub {stato} ({scad}). Senza, cron-job.org non avvia più il bot e il sito non "
                     "può segnare lezioni e ripasso. Rigeneralo su GitHub (Settings → Developer settings → "
                     "Fine-grained tokens → Regenerate), poi incollalo su cron-job.org, ricollega il sito e "
                     "aggiorna la data in config.json (scadenza_token_github).")
            progressi["avviso_token"] = oggi.isoformat()
            cambiato = True
    # nei giri lanciati da GitHub stesso (schedule) controlla quando è arrivato l'ultimo avvio da cron-job.org
    gh, repo = os.environ.get("GH_TOKEN"), config.get("repository")
    if os.environ.get("EVENTO") == "schedule" and gh and repo and progressi.get("avviso_cron") != oggi.isoformat():
        try:
            req = urllib.request.Request(
                f"https://api.github.com/repos/{repo}/actions/workflows/superhuman.yml/runs"
                "?event=workflow_dispatch&per_page=1",
                headers={"Authorization": f"Bearer {gh}", "Accept": "application/vnd.github+json"})
            with urllib.request.urlopen(req, timeout=20) as r:
                runs = json.loads(r.read()).get("workflow_runs", [])
            ultimo = datetime.fromisoformat(runs[0]["created_at"].replace("Z", "+00:00")) if runs else None
            ore = (datetime.now(timezone.utc) - ultimo).total_seconds() / 3600 if ultimo else 999
            if ore > 3:
                quanto = "molto tempo" if ore > 900 else f"{ore:.0f} ore"
                tg.invia(f"⚠️ cron-job.org non avvia il bot da {quanto}: le risposte ai pulsanti possono tardare "
                         "anche di un'ora. Controlla su cron-job.org che il job sia attivo e senza errori "
                         "(un errore 401 vuol dire token GitHub scaduto).")
                progressi["avviso_cron"] = oggi.isoformat()
                cambiato = True
        except (urllib.error.URLError, OSError, ValueError, KeyError, IndexError) as e:
            ERRORI.append(f"controllo cron: {type(e).__name__}: {e}")
    return cambiato


# ---------- Promemoria ----------
def serie(progressi, oggi):
    """Giorni di fila con almeno una lezione segnata, contando fino a ieri."""
    from datetime import timedelta
    giorni = {v.get("fatta") for v in progressi["lezioni"].values()}
    n, d = 0, oggi - timedelta(days=1)
    while d.isoformat() in giorni:
        n, d = n + 1, d - timedelta(days=1)
    return n


def invia_promemoria(tg, id_oggi, progressi, programma, config, oggi):
    info = next((l for l in programma["lezioni"] if l["id"] == id_oggi), None)
    n = serie(progressi, oggi)
    if n >= 2:
        incoraggiamento = f"Sei a <b>{n} giorni di fila</b>: se la segni oggi non spezzi la serie 🔥"
    else:
        incoraggiamento = "Bastano 15 minuti, anche solo per l'audio o per l'«In breve»."
    tg.invia(f"🔔 La lezione di oggi, <b>{html.escape(info['titolo'] if info else id_oggi, quote=False)}</b>, "
             f"non è ancora segnata come fatta.\n{incoraggiamento}", markup=tastiera(id_oggi, link_lezione(config, id_oggi)))


# ---------- Logica ----------
ERRORI = []  # finiscono in progressi.json -> "diagnostica", visibile nel repository

COLORI = {"filosofia": "🟦", "storia-italia": "🟥", "letteratura": "🟩", "mitologia": "🟨", "arte": "🟧", "geopolitica": "🟫",
          "psicologia": "🟪", "scienza-economia": "⬛", "dialettica": "⬜", "ripasso": "🔲"}


def copertina(tg, id_lezione, info, area, corpo, link, fissa):
    """Il primo messaggio di ogni lezione: striscia del colore dell'area, titolo, etichette e pulsante per il sito.
    #lezione sta solo qui: toccandola, Telegram elenca gli inizi di tutte le lezioni. Restituisce l'id del messaggio."""
    n = (info["settimana"] - 1) * 7 + info["giorno"]
    minuti = max(1, round(len(re.sub(r"!\[.*?\]\(\S+\)", "", corpo).split()) / 200))
    dettagli = "quiz e podcast della settimana" if info["area"] == "ripasso" else f"{minuti} minuti di lettura"
    r = tg.invia(f"{COLORI.get(info['area'], '🟦') * 10}\n"
                 f"📚 <b>LEZIONE {n}</b> · Settimana {info['settimana']}, {GIORNI[info['giorno'] - 1].lower()}\n\n"
                 f"<b>{html.escape(info['titolo'], quote=False).upper()}</b>\n"
                 f"{html.escape(area, quote=False)} · {dettagli}\n\n"
                 f"#lezione #settimana{info['settimana']} #{info['area'].replace('-', '_')}",
                 markup={"inline_keyboard": riga_sito(link)} if link else None)
    id_msg = r["result"].get("message_id") if isinstance(r.get("result"), dict) else None
    if fissa and id_msg:  # dalla barra dei messaggi fissati si salta da una lezione all'altra
        f = tg.chiama("pinChatMessage", chat_id=tg.chat_id, message_id=id_msg, disable_notification=True)
        if not f.get("ok"):
            ERRORI.append(f"pinChatMessage: {f.get('description')}")
    return id_msg


def invia_lezione(tg, id_lezione, config, programma, file_lezioni, parola=False, progressi=None, fissa=False):
    """La lezione dalla copertina alla chiusura. parola: anche la parola del giorno; progressi: anche le domande prima
    di leggere (che vi si registrano); fissa: la copertina va tra i messaggi fissati."""
    info = next((l for l in programma["lezioni"] if l["id"] == id_lezione), None)
    path = file_lezioni.get(id_lezione)
    if not path:
        if parola:
            invia_parola(tg, id_lezione, config)
        titolo = info["titolo"] if info else id_lezione
        tg.invia(f"⚠️ <b>Lezioni finite!</b>\nOggi toccherebbe «{html.escape(titolo)}» ({id_lezione}), "
                 "ma il file non esiste ancora.\nGenerane altre con Claude, oppure usa PROMPT-LEZIONE.md "
                 "con un chatbot qualsiasi.")
        return
    meta, corpo = leggi_lezione(path)
    info = {**info, "titolo": meta.get("titolo", info["titolo"])}
    url, link = config.get("url_dashboard", "").rstrip("/"), link_lezione(config, id_lezione)
    ripasso = info["area"] == "ripasso"
    inizio = copertina(tg, id_lezione, info, programma["aree"][info["area"]], corpo, link, fissa)
    if parola:
        invia_parola(tg, id_lezione, config)
    if progressi is not None:
        invia_domande_prima(tg, progressi, id_lezione)
    if url:  # la domenica è il podcast di ripasso della settimana
        tg.audio(f"{url}/audio/{id_lezione}.mp3?v={audio.VERSIONE}",
                 f"Ripasso della settimana {info['settimana']}" if ripasso else info["titolo"])
    cartella = path.parent.relative_to(ROOT).as_posix()
    corpo = re.sub(r"\A\s*# .*\n", "", corpo)  # il titolo è già nella copertina
    richiusi = config.get("capitoli_richiusi", True) and not ripasso
    for m in dividi(capitoli(md_a_telegram(corpo, f"{url}/{cartella}/"), richiusi)):
        if isinstance(m, tuple):
            tg.foto(m[1], m[2])
        else:
            tg.invia(m)
    tg.invia(f"🏁 <b>Fine della lezione</b> · {html.escape(info['titolo'], quote=False)}\n\n"
             "Segnala come fatta, oppure dai un voto da 1 a 5 a quanto l'hai capita.\n"
             "📝 Poi spiegala a voce in 2 minuti e mandami il vocale, oppure scrivimi le tue 3 righe: "
             "le ritrovi sotto la lezione sul sito.\n"
             "⬆️ Per tornare all'inizio tocca la citazione qui sopra.",
             markup=tastiera(id_lezione, link), risponde_a=inizio)


def gestisci_update(tg, u, progressi, config, programma, file_lezioni, oggi):
        if "poll_answer" in u:
            registra_risposta(tg, u["poll_answer"], progressi, config, programma)
        elif "callback_query" in u:
            cq = u["callback_query"]
            if str(cq.get("message", {}).get("chat", {}).get("id")) != tg.chat_id:
                tg.ignorati += 1
                return
            parti = cq.get("data", "").split(":")
            if parti[0] == "c" and len(parti) == 3:  # flashcard
                sapevo = parti[2] == "1"
                aggiorna_carta(progressi, parti[1], sapevo, oggi)
                tg.chiama("answerCallbackQuery", callback_query_id=cq["id"],
                          text="Bene ✅" if sapevo else "Tornerà domani 🔁")
                mancano = (date.fromisoformat(progressi["carte"][parti[1]]["due"]) - oggi).days
                giorni = "domani" if mancano == 1 else f"tra {mancano} giorni"
                tg.chiama("editMessageReplyMarkup", chat_id=tg.chat_id, message_id=cq["message"]["message_id"],
                          reply_markup={"inline_keyboard": [[{"text": ("✅ Sapevo" if sapevo else "❌ Non sapevo") +
                                                              f" · la rivedi {giorni}", "callback_data": "x"}]]})
                return
            if parti[0] == "p":  # ripasso delle parole
                tg.chiama("answerCallbackQuery", callback_query_id=cq["id"])
                ripassa_parole(tg, progressi, programma, oggi)
                return
            if parti[0] == "m" and len(parti) == 2:  # richiamo: mostra i punti chiave
                tg.chiama("answerCallbackQuery", callback_query_id=cq["id"])
                if (progressi.get("richiamo_aperto") or {}).get("id") == parti[1]:
                    progressi.pop("richiamo_aperto")
                mostra_punti(tg, parti[1], config, file_lezioni)
                return
            if parti[0] == "r" and len(parti) == 3:  # richiamo: quante cose giuste
                n = int(parti[2])
                registra_richiamo(progressi, parti[1], n, oggi)
                tg.chiama("answerCallbackQuery", callback_query_id=cq["id"], text="Registrato ✅")
                fatto = [[{"text": f"💭 {n} su 3" + (" · ottimo" if n == 3 else ""), "callback_data": "x"}]]
                tg.chiama("editMessageReplyMarkup", chat_id=tg.chat_id, message_id=cq["message"]["message_id"],
                          reply_markup={"inline_keyboard": fatto + (riga_sito(link_lezione(config, parti[1]), "🌐 Rileggi la lezione")
                                                                    if n < 2 else [])})
                return
            tg.chiama("answerCallbackQuery", callback_query_id=cq["id"], text="Registrato ✅")
            if len(parti) < 2 or parti[0] not in ("f", "v"):
                return
            segna_lezione(progressi, parti[1], ora_locale(config.get("fuso_orario", "Europe/Rome")),
                          parti[2] if parti[0] == "v" else None)
            msg = f"✅ Registrato: <b>{parti[1]}</b> fatta" + (f", voto {parti[2]}/5" if parti[0] == "v" else "")
            tg.invia(msg)
        elif "message" in u:
            m = u["message"]
            if str(m.get("chat", {}).get("id")) != tg.chat_id:
                tg.ignorati += 1
                return
            originale = (m.get("text") or "").strip()
            testo = originale.lower()
            if m.get("voice"):
                salva_messaggio(tg, progressi, config, programma, file_lezioni, oggi, m.get("caption") or "", m["voice"])
            elif originale and not originale.startswith("/"):
                salva_messaggio(tg, progressi, config, programma, file_lezioni, oggi, originale)
            elif testo.startswith("/carta"):
                corpo = originale[6:].strip()
                if " :: " not in corpo:
                    tg.invia("Scrivi la domanda e la risposta separate da «::», ad esempio:\n"
                             "<code>/carta Chi misurò le piramidi con l'ombra? :: Talete</code>")
                else:
                    d, r = corpo.split(" :: ", 1)
                    id_l = id_del_giorno(oggi, config["data_inizio"]) or "s01g1"
                    aggiungi_carta(progressi, "mia-" + "".join(random.choices("abcdefghijkmnpqrstuvwxyz23456789", k=8)),
                                   id_l, d, r, oggi)
                    tg.invia("🃏 Flashcard aggiunta al tuo ripasso: la trovi con /ripasso e nel Ripasso del sito.")
            elif testo.startswith("/appunto "):
                salva_appunto(tg, progressi, config, programma, oggi, testo=originale.split(None, 1)[1])
            elif testo.startswith("/appunti"):
                parti = testo.split()
                id_a = parti[1] if len(parti) == 2 else id_del_giorno(oggi, config["data_inizio"]) or "s01g1"
                mostra_appunti(tg, progressi, id_a)
            elif testo.startswith("/annulla"):
                annulla_appunto(tg, progressi)
            elif testo.startswith("/cerca"):
                cerca(tg, originale[6:].strip(), config, programma, file_lezioni, oggi)
            elif testo.startswith("/bilancio"):
                if not invia_bilancio(tg, progressi, programma, config, oggi):
                    tg.invia("Il bilancio arriva dopo la prima settimana del percorso.")
            elif testo.startswith("/oggi"):
                id_oggi = id_del_giorno(oggi, config["data_inizio"])
                if id_oggi:
                    invia_lezione(tg, id_oggi, config, programma, file_lezioni, parola=True, progressi=progressi)
                else:
                    tg.invia(f"Il percorso inizia il {config['data_inizio']}.")
            elif testo.startswith("/lezione"):
                parti = testo.split()
                if len(parti) == 2 and re.fullmatch(r"s\d\dg[1-7]", parti[1]):
                    invia_lezione(tg, parti[1], config, programma, file_lezioni)
                else:
                    tg.invia("Scrivi ad esempio: /lezione s01g1 (settimana 01, giorno 1 = lunedì)")
            elif testo.startswith("/parole"):
                elenco_parole(tg, config, programma, oggi)
            elif testo.startswith("/parola"):
                chiesta = testo[len("/parola"):].strip()
                id_p = id_del_giorno(oggi, config["data_inizio"]) if not chiesta else chiesta if re.fullmatch(
                    r"s\d\dg[1-7]", chiesta) else next((p["id"] for p in parole_arrivate(programma, oggi)
                                                      if senza_accenti(p["parola"]) == senza_accenti(chiesta)), None)
                if not (id_p and invia_parola(tg, id_p, config, "La parola del giorno" if not chiesta else "Scheda")):
                    tg.invia("Questa parola non c'è tra quelle arrivate finora: /parole le elenca tutte.")
            elif testo.startswith("/quiz"):
                if not invia_quiz(tg, progressi, programma, oggi):
                    tg.invia("Ancora nessuna domanda: il quiz usa le lezioni già arrivate.")
            elif testo.startswith("/ripasso"):
                if not invia_carte(tg, progressi, oggi, 10, programma, config):
                    tg.invia("Per oggi il ripasso è finito ✨ Le carte tornano dopo "
                             + ", ".join(map(str, INTERVALLI.values())) + " giorni. Se ne vuoi ancora: /altre")
            elif testo.startswith("/altre"):
                if not invia_carte(tg, progressi, oggi, 5, programma, config, facoltative=True):
                    tg.invia("Nessuna flashcard facoltativa: le hai già viste tutte.")
            elif testo.startswith("/ricordi"):
                fatte = [(v.get("fatta", ""), i) for i, v in progressi["lezioni"].items()
                         if not i.endswith("g7") and "n" not in progressi.get("richiami", {}).get(i, {})]
                if fatte:
                    chiedi_richiamo(tg, progressi, max(fatte)[1], config, programma, oggi)
                else:
                    tg.invia("Prima segna come fatta una lezione: poi ti chiedo tre cose che ricordi.")
            elif testo.startswith("/verifica"):
                v = (progressi.get("verifiche") or [None])[-1]
                if v and not v.get("chiusa"):
                    invia_verifica(tg, progressi, v)
                else:
                    if v:
                        invia_esito(tg, progressi, v, config, programma)
                    inizio = date.fromisoformat(config["data_inizio"]).toordinal()
                    n = max(1, (oggi.toordinal() - inizio) // OGNI_GIORNI + 1)
                    prossima = date.fromordinal(inizio + n * OGNI_GIORNI)
                    tg.invia(f"🎓 La prossima verifica arriva il {prossima.strftime('%d/%m/%Y')}.")
            elif testo.startswith("/stato"):
                fatte = progressi["lezioni"]
                voti = [v["voto"] for v in fatte.values() if "voto" in v]
                media = f"{sum(voti) / len(voti):.1f}" if voti else "-"
                stat = progressi.get("quiz", {}).values()
                giuste, sbagliate = sum(s.get("giuste", 0) for s in stat), sum(s.get("sbagliate", 0) for s in stat)
                quiz = f"\nQuiz: <b>{giuste}</b> giuste su {giuste + sbagliate}" if giuste + sbagliate else ""
                carte = progressi.get("carte", {}).values()
                fc = (f"\nFlashcard: <b>{sum(c['box'] >= 4 for c in carte)}</b> imparate, {len(carte)} viste"
                      if carte else "")
                tg.invia(f"📊 Lezioni fatte: <b>{len(fatte)}</b>\nVoto medio: <b>{media}</b>{quiz}{fc}")
            else:
                tg.invia("Comandi:\n/oggi – la lezione di oggi\n/lezione s01g1 – una lezione a scelta\n"
                         "/parola – la parola del giorno (o /parola serendipità)\n/parole – tutte le parole arrivate finora, da ripassare\n/quiz – 3 domande di ripasso\n/ripasso – le flashcard da ripassare\n/altre – 5 flashcard facoltative\n"
                         "/ricordi – tre cose che ricordi dell'ultima lezione fatta\n/verifica – la verifica dei 30 giorni\n"
                         "/carta domanda :: risposta – crea una tua flashcard\n"
                         "/cerca Machiavelli – in quali lezioni compare\n/bilancio – il riepilogo della settimana\n"
                         "/appunti – i tuoi appunti di oggi (o /appunti s01g1)\n"
                         "📝 Per un appunto scrivimi un messaggio o mandami un vocale: vale per la lezione di oggi "
                         "(per un'altra comincia con il codice, es. «s01g3 …»); /annulla toglie l'ultimo.\n/stato – i tuoi progressi\nNota: rispondo entro qualche minuto, non sempre all'istante.")


# ---------- Più persone sullo stesso bot ----------
class Persona:
    """Un profilo: configurazione, progressi, programma con le sue date e la chat Telegram."""
    def __init__(self, nome, config, token, chat_id, prova):
        self.nome, self.config, self.prova = nome, config, prova
        self.progressi = carica_progressi(nome)
        self.programma = carica_programma(config["data_inizio"])
        chat = chat_id if config["admin"] else self.progressi.get("chat_id")
        self.tg = Telegram(token, chat, prova=prova) if chat else None
        self.cambiato = False


def chat_di(u):
    if "poll_answer" in u:
        return str(u["poll_answer"].get("user", {}).get("id"))
    if "callback_query" in u:
        return str(u["callback_query"].get("message", {}).get("chat", {}).get("id"))
    return str(u.get("message", {}).get("chat", {}).get("id"))


def elabora_aggiornamenti(bot, stato, persone, file_lezioni, oggi, secondi=0):
    """Legge i messaggi in arrivo e li smista a ciascuna persona; se secondi > 0 resta in ascolto."""
    fine = time.monotonic() + secondi
    cambiato = elabora_una_volta(bot, stato, persone, file_lezioni, oggi, 0)
    while (resto := fine - time.monotonic()) > 1:
        cambiato |= elabora_una_volta(bot, stato, persone, file_lezioni, oggi, int(min(25, resto)))
    return cambiato


def elabora_una_volta(bot, stato, persone, file_lezioni, oggi, attesa):
    offset = stato.get("telegram_offset") or 0
    r = bot.chiama("getUpdates", offset=offset + 1 if offset else 0,
                   timeout=attesa, allowed_updates=["message", "callback_query", "poll_answer"])
    if not r.get("ok"):
        ERRORI.append(f"getUpdates: {r.get('description')}")
        return False
    per_chat = {p.tg.chat_id: p for p in persone.values() if p.tg}
    cambiato = False
    for u in r.get("result", []):
        stato["telegram_offset"] = u["update_id"]
        cambiato = True
        try:
            p = per_chat.get(chat_di(u))
            dati = (u.get("callback_query") or {}).get("data", "")
            if p and p.config["admin"] and dati.startswith("abilita:"):
                abilita(bot, u["callback_query"], stato, persone)
                per_chat = {q.tg.chat_id: q for q in persone.values() if q.tg}
            elif p:
                gestisci_update(p.tg, u, p.progressi, p.config, p.programma, file_lezioni, oggi)
                p.cambiato = True
            else:
                richiesta_iscrizione(bot, u, stato, persone)
        except Exception as e:  # un messaggio problematico non deve bloccare tutto
            ERRORI.append(f"update {u.get('update_id')}: {type(e).__name__}: {e}")
    return cambiato


def richiesta_iscrizione(bot, u, stato, persone):
    """Qualcuno di nuovo scrive al bot: gli risponde e chiede all'amministratore a quale profilo abbinarlo."""
    m = u.get("message")
    if not m or m.get("chat", {}).get("type") != "private":
        bot.ignorati += 1
        return
    chat = str(m["chat"]["id"])
    richieste = stato.setdefault("richieste", {})
    if chat in richieste:  # già segnalato: niente doppioni
        return
    richieste[chat] = date_oggi_iso()
    da = m.get("from", {})
    chi = html.escape(" ".join(filter(None, [da.get("first_name"), da.get("last_name")])) or "Qualcuno", quote=False)
    if da.get("username"):
        chi += f" (@{html.escape(da['username'], quote=False)})"
    liberi = [n for n, p in persone.items() if not p.tg]
    Telegram(bot.token, chat, prova=bot.prova).invia(
        "Ciao! 👋 Questo è il bot di <b>Superhuman</b>, un percorso di cultura generale in 26 settimane.\n"
        "Ho chiesto di abilitarti: appena succede ti scrivo qui.")
    admin = next(p for p in persone.values() if p.config["admin"])
    if liberi:
        admin.tg.invia(f"🙋 <b>{chi}</b> ha scritto al bot e vuole iscriversi. A quale profilo lo abbino?",
                       markup={"inline_keyboard": [[{"text": f"✅ Abilita come {n}", "callback_data": f"abilita:{n}:{chat}"}]
                                                   for n in liberi] + [[{"text": "❌ Ignora", "callback_data": f"abilita:-:{chat}"}]]})
    else:
        admin.tg.invia(f"🙋 <b>{chi}</b> vuole iscriversi, ma non ci sono profili liberi: aggiungine uno "
                       "in config.json (sezione «utenti») e fammi scrivere di nuovo da quella persona.")
        richieste.pop(chat)


def abilita(bot, cq, stato, persone):
    _, nome, chat = (cq.get("data", "").split(":") + ["", ""])[:3]
    admin = next(p for p in persone.values() if p.config["admin"])
    admin.tg.chiama("answerCallbackQuery", callback_query_id=cq["id"], text="Fatto")
    admin.tg.chiama("editMessageReplyMarkup", chat_id=admin.tg.chat_id, message_id=cq["message"]["message_id"],
                    reply_markup={"inline_keyboard": []})
    stato.get("richieste", {}).pop(chat, None)
    p = persone.get(nome)
    if nome == "-" or not p or p.tg or not re.fullmatch(r"-?\d+", chat):
        admin.tg.invia("Ok, richiesta ignorata." if nome == "-" else "Quel profilo non è disponibile.")
        return
    p.progressi["chat_id"] = chat
    p.tg = Telegram(bot.token, chat, prova=bot.prova)
    p.cambiato = True
    inizio = date.fromisoformat(p.config["data_inizio"]).strftime("%d/%m/%Y")
    p.tg.invia(f"🎉 Fatto: da ora hai il tuo profilo Superhuman, con i tuoi progressi.\n\n"
               f"Il percorso parte il <b>{inizio}</b>: ogni mattina alle {p.config.get('ora_invio', '07:00')} "
               f"ti arrivano la parola del giorno e la lezione. La sera un breve quiz e qualche flashcard.\n\n"
               f"📊 Il tuo sito: {p.config['url_sito'].removesuffix('#/')}\n"
               "Scrivi /aiuto per vedere i comandi.")
    admin.tg.invia(f"✅ Abilitato come <b>{nome}</b>. Il suo percorso parte il {inizio} (si cambia in config.json).")


def date_oggi_iso():
    return ora_locale().date().isoformat()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--forza", action="store_true")
    ap.add_argument("--id")
    ap.add_argument("--prova", action="store_true")
    ap.add_argument("--utente", help="profilo a cui si riferiscono --segna, --ripasso, --id e --forza (default: il primo)")
    ap.add_argument("--segna", help="lezione segnata dal sito, es. s01g1 o s01g1:4")
    ap.add_argument("--ripasso", help="esiti di flashcard e quiz fatti sul sito")
    ap.add_argument("--ascolta", type=int, default=0, help="secondi di ascolto dei messaggi")
    args = ap.parse_args()

    config = carica_config()
    file_lezioni = mappa_lezioni()
    adesso = ora_locale(config.get("fuso_orario", "Europe/Rome"))

    token, chat_id = os.environ.get("TELEGRAM_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if not args.prova and not (token and chat_id):
        sys.exit("Mancano TELEGRAM_TOKEN e/o TELEGRAM_CHAT_ID (vanno nei Secrets del repository).")
    persone = {n: Persona(n, cfg, token, chat_id or "0", args.prova) for n, cfg in profili(config).items()}
    admin = next(p for p in persone.values() if p.config["admin"])
    stato = carica_stato_bot()
    bot = Telegram(token, chat_id or "0", prova=args.prova)
    destinatario = persone.get((args.utente or os.environ.get("UTENTE") or "").strip().lower(), admin)

    stato_cambiato = False
    try:
        oggi = adesso.date()
        if not args.prova:
            stato_cambiato |= elabora_aggiornamenti(bot, stato, persone, file_lezioni, oggi)
        for p in persone.values():
            if p.tg:
                p.cambiato |= esegui(args if p is destinatario else None, p, file_lezioni, adesso)
        if args.ascolta and not args.prova:
            stato_cambiato |= elabora_aggiornamenti(bot, stato, persone, file_lezioni, oggi, args.ascolta)
    except Exception as e:
        ERRORI.append(f"{type(e).__name__}: {e}")
        raise
    finally:
        # nel bilancio contano solo gli errori veri: le connessioni a Telegram interrotte si ritentano da sole
        veri = [x for x in ERRORI if not x.startswith("getUpdates: URLError")]
        if not args.prova and veri:
            g = admin.progressi.setdefault("storico", {}).setdefault(adesso.date().isoformat(), {})
            g["errori"] = g.get("errori", 0) + len(veri)
            admin.cambiato = True
        if not args.prova and (ERRORI or bot.ignorati):
            stato["diagnostica"] = {
                "quando": adesso.strftime("%Y-%m-%d %H:%M"),
                "errori": [x.replace(bot.token, "***") for x in ERRORI][-5:] if bot.token else ERRORI[-5:],
                "messaggi_da_altre_chat": bot.ignorati,
            }
            stato_cambiato = True
        cambiato = stato_cambiato
        if not args.prova:
            if stato_cambiato or not STATO_BOT.exists():  # al primo giro nasce dati/bot.json
                salva_stato_bot(stato)
                cambiato = True
            for p in persone.values():
                if p.cambiato:
                    salva_progressi(p.nome, p.progressi)
                    cambiato = True
        if os.environ.get("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a") as f:
                f.write(f"changed={'true' if cambiato else 'false'}\n")
        for x in ERRORI:
            print("ERRORE:", x, file=sys.stderr)


def esegui(args, p, file_lezioni, adesso):
    """Gli invii programmati di una persona; args solo per chi è destinatario dei comandi dal sito o da GitHub."""
    tg, progressi, config, programma = p.tg, p.progressi, p.config, p.programma
    prova = p.prova
    oggi = adesso.date()
    cambiato = False
    a_id = args.id if args else None
    forza = bool(args and args.forza)

    if args and args.segna and re.fullmatch(r"s\d\dg[1-7](:[1-5])?", args.segna):
        id_s, _, voto = args.segna.partition(":")
        segna_lezione(progressi, id_s, adesso, voto)
        tg.invia(f"🌐 Dal sito: <b>{id_s}</b> segnata come fatta" + (f", voto {voto}/5" if voto else "") + " ✅")
        cambiato = True

    m_ap = re.fullmatch(r"(s\d\dg[1-7])\|(.{1,3000})", os.environ.get("APPUNTO", "").strip(), re.S) if args else None
    if m_ap:
        aggiungi_appunto(progressi, m_ap.group(1), oggi, testo=m_ap.group(2))
        tg.invia(f"🌐 Dal sito: appunto salvato per <b>{m_ap.group(1)}</b>\n"
                 f"<i>{html.escape(accorcia(m_ap.group(2), 300), quote=False)}</i>")
        cambiato = True

    m_c = re.fullmatch(r"(mia-[a-z0-9]{4,12})\|(s\d\dg[1-7])\|([^|]{1,300})\|(.{1,600})",
                       os.environ.get("CARTA", "").strip(), re.S) if args else None
    if m_c and aggiungi_carta(progressi, m_c.group(1), m_c.group(2), m_c.group(3), m_c.group(4), oggi):
        tg.invia(f"🌐 Dal sito: nuova flashcard\n❓ {html.escape(m_c.group(3), quote=False)}\n"
                 f"→ <tg-spoiler>{html.escape(m_c.group(4), quote=False)}</tg-spoiler>")
        cambiato = True

    if args and args.ripasso and re.fullmatch(r"[a-z0-9:=,;-]{1,6000}", args.ripasso):
        cambiato |= applica_ripasso(tg, progressi, args.ripasso, oggi, config, programma)

    id_oggi = a_id or id_del_giorno(oggi, config["data_inizio"])
    h, m = map(int, config.get("ora_invio", "07:00").split(":"))
    orario_passato = (adesso.hour, adesso.minute) >= (h, m)
    gia_inviata = progressi.get("ultimo_invio") == oggi.isoformat()

    if id_oggi and (forza or a_id or (orario_passato and not gia_inviata)):
        invia_lezione(tg, id_oggi, config, programma, file_lezioni, parola=True,
                      progressi=None if a_id else progressi, fissa=not a_id)
        if not a_id and not prova:
            progressi["ultimo_invio"] = oggi.isoformat()
            cambiato = True
        print(f"[{p.nome}] inviata la lezione {id_oggi}")
    else:
        print(f"[{p.nome}] nessun invio (oggi={oggi}, lezione={id_oggi}, già inviata={gia_inviata}, orario passato={orario_passato})")

    # tre cose che ricordi: qualche ora dopo aver segnato la lezione, una volta al giorno
    hr, mr = map(int, config.get("ora_richiamo", "18:30").split(":"))
    if (not a_id and (hr, mr) <= (adesso.hour, adesso.minute) < (22, 0) and progressi.get("ultimo_richiamo") != oggi.isoformat()
            and (da_ricordare := lezione_da_ricordare(progressi, adesso))):
        chiedi_richiamo(tg, progressi, da_ricordare, config, programma, oggi)
        progressi["ultimo_richiamo"] = oggi.isoformat()
        cambiato = not prova

    # verifica ogni 30 giorni: la mattina è pronta sul sito, la sera arriva qui al posto di quiz e flashcard
    if not a_id and orario_passato and (nuova := crea_verifica(progressi, programma, carica_quiz(), oggi)):
        tg.invia(f"🎓 <b>Oggi c'è la verifica dei {nuova['n'] * OGNI_GIORNI} giorni</b>: {len(nuova['domande'])} domande, due per "
                 f"area. Falla quando vuoi sul sito (tra qualche minuto è pronta), oppure qui stasera alle "
                 f"{config.get('ora_quiz', '20:30')}. Se la vuoi subito: /verifica",
                 markup={"inline_keyboard": riga_sito(link_pagina(config, "verifica"), "🌐 Falla sul sito")})
        cambiato = True
    aperta = next((v for v in progressi.get("verifiche", [])[-1:] if not v.get("chiusa")), None)
    if not a_id and aperta and (oggi - date.fromisoformat(aperta["data"])).days >= 3:
        invia_esito(tg, progressi, aperta, config, programma)  # rimasta a metà: risultati con le risposte date
        cambiato = True

    # ripasso serale, una volta al giorno dopo l'orario: quiz (se non già fatto sul sito) e flashcard in scadenza
    hq, mq = map(int, config.get("ora_quiz", "20:30").split(":"))
    sera = not a_id and (adesso.hour, adesso.minute) >= (hq, mq)
    if sera and aperta and not aperta.get("chiusa") and not aperta.get("inviata"):
        invia_verifica(tg, progressi, aperta)
        progressi["ultimo_quiz"] = progressi["ultime_carte"] = oggi.isoformat()
        cambiato = True
    if sera and progressi.get("ultimo_quiz") != oggi.isoformat():
        invia_quiz(tg, progressi, programma, oggi, config.get("domande_quiz", 3))
        if not prova:
            progressi["ultimo_quiz"] = oggi.isoformat()
            cambiato = True
    if sera and progressi.get("ultime_carte") != oggi.isoformat():
        invia_carte(tg, progressi, oggi, config.get("carte_ripasso", 10), programma, config)
        if not prova:
            progressi["ultime_carte"] = oggi.isoformat()
            cambiato = True

    # promemoria serale, se la lezione di oggi non è ancora segnata
    hp, mp = map(int, config.get("ora_promemoria", "21:00").split(":"))
    if (not a_id and id_oggi and id_oggi in file_lezioni and id_oggi not in progressi["lezioni"]
            and (adesso.hour, adesso.minute) >= (hp, mp) and progressi.get("ultimo_promemoria") != oggi.isoformat()):
        invia_promemoria(tg, id_oggi, progressi, programma, config, oggi)
        if not prova:
            progressi["ultimo_promemoria"] = oggi.isoformat()
            cambiato = True

    # bilancio della domenica sera
    hb, mb = map(int, config.get("ora_bilancio", "20:00").split(":"))
    if (not a_id and id_oggi and adesso.weekday() == 6 and (adesso.hour, adesso.minute) >= (hb, mb)
            and progressi.get("ultimo_bilancio") != oggi.isoformat()):
        invia_bilancio(tg, progressi, programma, config, oggi)
        if not prova:
            progressi["ultimo_bilancio"] = oggi.isoformat()
            cambiato = True

    if config["admin"] and not a_id and not prova:  # avvisi tecnici solo all'amministratore
        cambiato |= controlla_avvisi(tg, progressi, config, oggi)

    return cambiato


if __name__ == "__main__":
    main()
