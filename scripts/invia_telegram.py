"""Invia la lezione del giorno su Telegram e registra i pulsanti premuti.

Variabili d'ambiente: TELEGRAM_TOKEN, TELEGRAM_CHAT_ID.
Opzioni:
  --forza      invia la lezione di oggi anche se già inviata o prima dell'orario
  --id s01g1   invia una lezione specifica (implica --forza)
  --prova      non contatta Telegram: stampa i messaggi a video
  --segna s01g1:4  segna una lezione come fatta dal sito (voto facoltativo) e lo conferma su Telegram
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
import urllib.error
import urllib.request

from comune import (ROOT, aggiorna_carta, carica_config, carica_flashcard, carica_parole, carica_programma,
                    carica_progressi, carica_quiz, carta_dovuta, id_del_giorno, leggi_lezione, mappa_lezioni,
                    ora_locale, registra_quiz, salva_progressi)

LIMITE = 3800  # Telegram accetta 4096 caratteri per messaggio: teniamo margine
GIORNI = ["Lunedì", "Martedì", "Mercoledì", "Giovedì", "Venerdì", "Sabato", "Domenica"]


# ---------- Markdown -> HTML di Telegram ----------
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
                righe_out.append(f"<b>{inline(sezione)}</b>")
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


def tastiera(id_lezione):
    return {"inline_keyboard": [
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

    def audio(self, url, titolo):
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
        r = self.chiama("sendAudio", chat_id=self.chat_id, audio=url, title=titolo, performer="Superhuman",
                        caption="🎧 La lezione da ascoltare")
        if not r.get("ok"):
            ERRORI.append(f"sendAudio {url[-30:]}: {r.get('description')}")

    def invia(self, testo, markup=None):
        params = {"chat_id": self.chat_id, "text": testo, "parse_mode": "HTML",
                  "disable_web_page_preview": True}
        if markup:
            params["reply_markup"] = markup
        r = self.chiama("sendMessage", **params)
        if not r.get("ok"):  # HTML non valido: ripiega su testo semplice
            print("Avviso: invio HTML fallito, ripiego su testo semplice:", r.get("description"), file=sys.stderr)
            params.pop("parse_mode")
            params["text"] = html.unescape(re.sub(r"<[^>]+>", "", testo))
            r = self.chiama("sendMessage", **params)
        if not r.get("ok"):
            raise RuntimeError(f"Telegram ha rifiutato il messaggio: {r}")
        return r


def testo_parola(p):
    righe = [f"🔤 <b>La parola del giorno</b>\n\n<b>{html.escape(p['accento'])}</b> <i>({html.escape(p['tipo'])})</i>",
             inline(p["significato"]),
             f"<b>Da dove viene.</b> {inline(p['etimologia'])}",
             f"<b>Esempio.</b> <i>{inline(p['esempio'])}</i>"]
    if p.get("curiosita"):
        righe.append(f"<b>Curiosità.</b> {inline(p['curiosita'])}")
    if p.get("sinonimi"):
        righe.append(f"<b>Simili:</b> {inline(p['sinonimi'])}")
    return "\n\n".join(righe)


def invia_parola(tg, id_giorno):
    p = carica_parole().get(id_giorno)
    if p:
        tg.invia(testo_parola(p))
    return bool(p)


# ---------- Quiz serale ----------
def scegli_domande(progressi, programma, oggi, n):
    """Domande delle lezioni già arrivate: prima quelle mai fatte, poi quelle sbagliate, poi le più vecchie."""
    date = {l["id"]: l["data"] for l in programma["lezioni"]}
    stat = progressi.get("quiz", {})
    pronte = [q for q in carica_quiz() if date.get(q["lezione"], "9999") <= oggi.isoformat()]
    random.shuffle(pronte)

    def priorita(q):
        s = stat.get(q["id"])
        if not s:
            return (0, "")
        return (1 if s.get("ultimo_esito") is False else 2, s.get("ultima", ""))
    return sorted(pronte, key=priorita)[:n]


def invia_quiz(tg, progressi, programma, oggi, n=3):
    domande = scegli_domande(progressi, programma, oggi, n)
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


def registra_risposta(tg, pa, progressi):
    if str(pa.get("user", {}).get("id")) != tg.chat_id:
        tg.ignorati += 1
        return
    info = progressi.get("quiz_aperti", {}).pop(pa.get("poll_id"), None)
    if not info or not pa.get("option_ids"):
        return
    registra_quiz(progressi, info["q"], pa["option_ids"][0] == info["giusta"], ora_locale().date())


# ---------- Flashcard (stesso ripasso a scatole del sito) ----------
def invia_carte(tg, progressi, oggi, n=5):
    """Manda le flashcard in scadenza: risposta nascosta come spoiler e due pulsanti per dire se la sapevi."""
    dovute = [c for c in carica_flashcard() if carta_dovuta(progressi, c, oggi)]
    if not dovute:
        return 0
    random.shuffle(dovute)
    scelte = dovute[:n]
    altre = f" (ne restano altre {len(dovute) - n}: scrivi /ripasso)" if len(dovute) > n else ""
    tg.invia(f"🃏 <b>Flashcard</b>: {len(scelte)} da ripassare{altre}. Prova a rispondere, tocca la parte "
             "nascosta per controllare e dimmi se la sapevi. Le stesse carte le ritrovi nel Ripasso del sito.")
    for c in scelte:
        tg.invia(f"❓ {inline(c['d'])}\n\n→ <tg-spoiler>{inline(c['r'])}</tg-spoiler>", markup={"inline_keyboard": [[
            {"text": "❌ Non la sapevo", "callback_data": f"c:{c['id']}:0"},
            {"text": "✅ La sapevo", "callback_data": f"c:{c['id']}:1"}]]})
    return len(scelte)


def applica_ripasso(tg, progressi, testo, oggi):
    """Esiti arrivati dal sito: 'carte=id:1,id:0;quiz=id:1'. Applicati in ordine, come sul sito."""
    carte = sapute = giuste = domande = 0
    for parte in testo.split(";"):
        tipo, _, voci = parte.partition("=")
        if tipo == "lotto" and re.fullmatch(r"[a-z0-9]{1,12}", voci):  # il sito lo usa per sapere che è arrivato
            progressi["lotti_web"] = (progressi.get("lotti_web", []) + [voci])[-30:]
            continue
        for voce in filter(None, voci.split(",")):
            id_, _, esito = voce.rpartition(":")
            if not re.fullmatch(r"(parola-)?s\d\dg[1-7](-\d+)?", id_) or esito not in ("0", "1"):
                continue
            if tipo == "carte":
                aggiorna_carta(progressi, id_, esito == "1", oggi)
                carte, sapute = carte + 1, sapute + (esito == "1")
            elif tipo == "quiz":
                registra_quiz(progressi, id_, esito == "1", oggi)
                domande, giuste = domande + 1, giuste + (esito == "1")
    if domande:
        progressi["ultimo_quiz"] = oggi.isoformat()  # niente doppione del quiz serale
    pezzi = ([f"{carte} flashcard ripassate ({sapute} sapute)"] if carte else []) + \
            ([f"quiz {giuste}/{domande}"] if domande else [])
    if pezzi:
        tg.invia("🌐 Dal sito: " + ", ".join(pezzi) + " ✅")
    return bool(pezzi)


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
    url = config.get("url_dashboard", "").rstrip("/")
    link = f'\n📊 <a href="{url}/#/lezione/{id_oggi}">Apri la lezione</a>' if url else ""
    tg.invia(f"🔔 La lezione di oggi, <b>{html.escape(info['titolo'] if info else id_oggi, quote=False)}</b>, "
             f"non è ancora segnata come fatta.\n{incoraggiamento}{link}", markup=tastiera(id_oggi))


# ---------- Logica ----------
ERRORI = []  # finiscono in progressi.json -> "diagnostica", visibile nel repository

def invia_lezione(tg, id_lezione, config, programma, file_lezioni):
    info = next((l for l in programma["lezioni"] if l["id"] == id_lezione), None)
    path = file_lezioni.get(id_lezione)
    if not path:
        titolo = info["titolo"] if info else id_lezione
        tg.invia(f"⚠️ <b>Lezioni finite!</b>\nOggi toccherebbe «{html.escape(titolo)}» ({id_lezione}), "
                 "ma il file non esiste ancora.\nGenerane altre con Claude, oppure usa PROMPT-LEZIONE.md "
                 "con un chatbot qualsiasi.")
        return
    _, corpo = leggi_lezione(path)
    intestazione = (f"🗓️ <b>Settimana {info['settimana']} · {GIORNI[info['giorno'] - 1]}</b> · "
                    f"{html.escape(programma['aree'][info['area']])}")
    url = config.get("url_dashboard", "").rstrip("/")
    cartella = path.parent.relative_to(ROOT).as_posix()
    messaggi = dividi([intestazione] + md_a_telegram(corpo, f"{url}/{cartella}/"))
    if url and info["area"] != "ripasso":
        tg.audio(f"{url}/audio/{id_lezione}.mp3", info["titolo"])
    for m in messaggi:
        if isinstance(m, tuple):
            tg.foto(m[1], m[2])
        else:
            tg.invia(m)
    link = f'\n📊 <a href="{url}/#/lezione/{id_lezione}">Apri nella dashboard</a>' if url else ""
    tg.invia(f"Finito? Segna la lezione e dai un voto da 1 a 5 a quanto l'hai capita.{link}",
             markup=tastiera(id_lezione))


def elabora_aggiornamenti(tg, progressi, config, programma, file_lezioni, oggi, secondi=0):
    """Legge i messaggi in arrivo; se secondi > 0 resta in ascolto per quel tempo e risponde subito."""
    fine = time.monotonic() + secondi
    cambiato = elabora_una_volta(tg, progressi, config, programma, file_lezioni, oggi, 0)
    while (resto := fine - time.monotonic()) > 1:
        cambiato |= elabora_una_volta(tg, progressi, config, programma, file_lezioni, oggi, int(min(25, resto)))
    return cambiato


def elabora_una_volta(tg, progressi, config, programma, file_lezioni, oggi, attesa):
    offset = progressi.get("telegram_offset") or 0
    r = tg.chiama("getUpdates", offset=offset + 1 if offset else 0,
                  timeout=attesa, allowed_updates=["message", "callback_query", "poll_answer"])
    if not r.get("ok"):
        ERRORI.append(f"getUpdates: {r.get('description')}")
        return False
    cambiato = False
    for u in r.get("result", []):
        progressi["telegram_offset"] = u["update_id"]
        cambiato = True
        try:
            gestisci_update(tg, u, progressi, config, programma, file_lezioni, oggi)
        except Exception as e:  # un messaggio problematico non deve bloccare tutto
            ERRORI.append(f"update {u.get('update_id')}: {type(e).__name__}: {e}")
    return cambiato


def gestisci_update(tg, u, progressi, config, programma, file_lezioni, oggi):
        if "poll_answer" in u:
            registra_risposta(tg, u["poll_answer"], progressi)
        elif "callback_query" in u:
            cq = u["callback_query"]
            if str(cq.get("message", {}).get("chat", {}).get("id")) != tg.chat_id:
                tg.ignorati += 1
                return
            parti = cq.get("data", "").split(":")
            if parti[0] == "c" and len(parti) == 3:  # flashcard
                sapevo = parti[2] == "1"
                box = aggiorna_carta(progressi, parti[1], sapevo, oggi)
                tg.chiama("answerCallbackQuery", callback_query_id=cq["id"],
                          text="Bene, la rivedi più avanti ✅" if sapevo else "Tornerà domani 🔁")
                giorni = {1: "domani", 2: "tra 3 giorni", 3: "tra una settimana", 4: "tra due settimane", 5: "tra un mese"}[box]
                tg.chiama("editMessageReplyMarkup", chat_id=tg.chat_id, message_id=cq["message"]["message_id"],
                          reply_markup={"inline_keyboard": [[{"text": ("✅ Sapevo" if sapevo else "❌ Non sapevo") +
                                                              f" · la rivedi {giorni}", "callback_data": "x"}]]})
                return
            tg.chiama("answerCallbackQuery", callback_query_id=cq["id"], text="Registrato ✅")
            if len(parti) < 2 or parti[0] not in ("f", "v"):
                return
            voce = progressi["lezioni"].setdefault(parti[1], {})
            voce.setdefault("fatta", oggi.isoformat())
            if parti[0] == "v":
                voce["voto"] = int(parti[2])
            msg = f"✅ Registrato: <b>{parti[1]}</b> fatta" + (f", voto {parti[2]}/5" if parti[0] == "v" else "")
            tg.invia(msg)
        elif "message" in u:
            m = u["message"]
            if str(m.get("chat", {}).get("id")) != tg.chat_id:
                tg.ignorati += 1
                return
            testo = (m.get("text") or "").strip().lower()
            if testo.startswith("/oggi"):
                id_oggi = id_del_giorno(oggi, config["data_inizio"])
                if id_oggi:
                    invia_parola(tg, id_oggi)
                    invia_lezione(tg, id_oggi, config, programma, file_lezioni)
                else:
                    tg.invia(f"Il percorso inizia il {config['data_inizio']}.")
            elif testo.startswith("/lezione"):
                parti = testo.split()
                if len(parti) == 2 and re.fullmatch(r"s\d\dg[1-7]", parti[1]):
                    invia_lezione(tg, parti[1], config, programma, file_lezioni)
                else:
                    tg.invia("Scrivi ad esempio: /lezione s01g1 (settimana 01, giorno 1 = lunedì)")
            elif testo.startswith("/parola"):
                parti = testo.split()
                id_p = parti[1] if len(parti) == 2 else id_del_giorno(oggi, config["data_inizio"])
                if not (id_p and invia_parola(tg, id_p)):
                    tg.invia("Nessuna parola per quel giorno. Prova con /parola oppure /parola s01g1.")
            elif testo.startswith("/quiz"):
                if not invia_quiz(tg, progressi, programma, oggi):
                    tg.invia("Ancora nessuna domanda: il quiz usa le lezioni già arrivate.")
            elif testo.startswith("/ripasso"):
                if not invia_carte(tg, progressi, oggi, 10):
                    tg.invia("Nessuna flashcard da ripassare oggi ✨ Le carte tornano a 1, 3, 7, 14 e 30 giorni.")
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
                         "/parola – la parola del giorno (o /parola s01g1)\n/quiz – 3 domande di ripasso\n/ripasso – le flashcard da ripassare\n/stato – i tuoi progressi\nNota: rispondo entro qualche minuto, non sempre all'istante.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--forza", action="store_true")
    ap.add_argument("--id")
    ap.add_argument("--prova", action="store_true")
    ap.add_argument("--segna", help="lezione segnata dal sito, es. s01g1 o s01g1:4")
    ap.add_argument("--ripasso", help="esiti di flashcard e quiz fatti sul sito")
    ap.add_argument("--ascolta", type=int, default=0, help="secondi di ascolto dei messaggi")
    args = ap.parse_args()

    config, programma = carica_config(), carica_programma()
    file_lezioni = mappa_lezioni()
    progressi = carica_progressi()
    adesso = ora_locale(config.get("fuso_orario", "Europe/Rome"))

    token, chat_id = os.environ.get("TELEGRAM_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if not args.prova and not (token and chat_id):
        sys.exit("Mancano TELEGRAM_TOKEN e/o TELEGRAM_CHAT_ID (vanno nei Secrets del repository).")
    tg = Telegram(token, chat_id or "0", prova=args.prova)

    cambiato = False
    try:
        cambiato = esegui(args, tg, progressi, config, programma, file_lezioni, adesso)
    except Exception as e:
        ERRORI.append(f"{type(e).__name__}: {e}")
        raise
    finally:
        if not args.prova and (ERRORI or tg.ignorati):
            progressi["diagnostica"] = {
                "quando": adesso.strftime("%Y-%m-%d %H:%M"),
                "errori": [x.replace(tg.token, "***") for x in ERRORI][-5:] if tg.token else ERRORI[-5:],
                "messaggi_da_altre_chat": tg.ignorati,
            }
            cambiato = True
        if cambiato and not args.prova:
            salva_progressi(progressi)
        if os.environ.get("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a") as f:
                f.write(f"changed={'true' if cambiato else 'false'}\n")
        for x in ERRORI:
            print("ERRORE:", x, file=sys.stderr)


def esegui(args, tg, progressi, config, programma, file_lezioni, adesso):
    oggi = adesso.date()
    cambiato = False if args.prova else elabora_aggiornamenti(tg, progressi, config, programma, file_lezioni, oggi)

    if args.segna and re.fullmatch(r"s\d\dg[1-7](:[1-5])?", args.segna):
        id_s, _, voto = args.segna.partition(":")
        voce = progressi["lezioni"].setdefault(id_s, {})
        voce.setdefault("fatta", oggi.isoformat())
        if voto:
            voce["voto"] = int(voto)
        tg.invia(f"🌐 Dal sito: <b>{id_s}</b> segnata come fatta" + (f", voto {voto}/5" if voto else "") + " ✅")
        cambiato = True

    if args.ripasso and re.fullmatch(r"[a-z0-9:=,;-]{1,6000}", args.ripasso):
        cambiato |= applica_ripasso(tg, progressi, args.ripasso, oggi)

    id_oggi = args.id or id_del_giorno(oggi, config["data_inizio"])
    h, m = map(int, config.get("ora_invio", "07:00").split(":"))
    orario_passato = (adesso.hour, adesso.minute) >= (h, m)
    gia_inviata = progressi.get("ultimo_invio") == oggi.isoformat()

    if id_oggi and (args.forza or args.id or (orario_passato and not gia_inviata)):
        invia_parola(tg, id_oggi)
        invia_lezione(tg, id_oggi, config, programma, file_lezioni)
        if not args.id and not args.prova:
            progressi["ultimo_invio"] = oggi.isoformat()
            cambiato = True
        print(f"Inviata la lezione {id_oggi}")
    else:
        print(f"Nessun invio (oggi={oggi}, lezione={id_oggi}, già inviata={gia_inviata}, orario passato={orario_passato})")

    # ripasso serale, una volta al giorno dopo l'orario: quiz (se non già fatto sul sito) e flashcard in scadenza
    hq, mq = map(int, config.get("ora_quiz", "20:30").split(":"))
    sera = not args.id and (adesso.hour, adesso.minute) >= (hq, mq)
    if sera and progressi.get("ultimo_quiz") != oggi.isoformat():
        invia_quiz(tg, progressi, programma, oggi, config.get("domande_quiz", 3))
        if not args.prova:
            progressi["ultimo_quiz"] = oggi.isoformat()
            cambiato = True
    if sera and progressi.get("ultime_carte") != oggi.isoformat():
        invia_carte(tg, progressi, oggi, config.get("carte_ripasso", 5))
        if not args.prova:
            progressi["ultime_carte"] = oggi.isoformat()
            cambiato = True

    # promemoria serale, se la lezione di oggi non è ancora segnata
    hp, mp = map(int, config.get("ora_promemoria", "21:00").split(":"))
    if (not args.id and id_oggi and id_oggi in file_lezioni and id_oggi not in progressi["lezioni"]
            and (adesso.hour, adesso.minute) >= (hp, mp) and progressi.get("ultimo_promemoria") != oggi.isoformat()):
        invia_promemoria(tg, id_oggi, progressi, programma, config, oggi)
        if not args.prova:
            progressi["ultimo_promemoria"] = oggi.isoformat()
            cambiato = True

    if args.ascolta and not args.prova:
        cambiato |= elabora_aggiornamenti(tg, progressi, config, programma, file_lezioni, oggi, args.ascolta)

    return cambiato


if __name__ == "__main__":
    main()
