"""Invia la lezione del giorno su Telegram e registra i pulsanti premuti.

Variabili d'ambiente: TELEGRAM_TOKEN, TELEGRAM_CHAT_ID.
Opzioni:
  --forza      invia la lezione di oggi anche se già inviata o prima dell'orario
  --id s01g1   invia una lezione specifica (implica --forza)
  --prova      non contatta Telegram: stampa i messaggi a video
Scrive changed=true in $GITHUB_OUTPUT se progressi.json è cambiato.
"""
import argparse
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

from comune import (ROOT, carica_config, carica_parole, carica_programma, carica_progressi, id_del_giorno,
                    leggi_lezione, mappa_lezioni, ora_locale, salva_progressi)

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
                  timeout=attesa, allowed_updates=["message", "callback_query"])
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
        if "callback_query" in u:
            cq = u["callback_query"]
            if str(cq.get("message", {}).get("chat", {}).get("id")) != tg.chat_id:
                tg.ignorati += 1
                return
            tg.chiama("answerCallbackQuery", callback_query_id=cq["id"], text="Registrato ✅")
            parti = cq.get("data", "").split(":")
            if len(parti) < 2:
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
            elif testo.startswith("/stato"):
                fatte = progressi["lezioni"]
                voti = [v["voto"] for v in fatte.values() if "voto" in v]
                media = f"{sum(voti) / len(voti):.1f}" if voti else "-"
                tg.invia(f"📊 Lezioni fatte: <b>{len(fatte)}</b>\nVoto medio: <b>{media}</b>")
            else:
                tg.invia("Comandi:\n/oggi – la lezione di oggi\n/lezione s01g1 – una lezione a scelta\n"
                         "/parola – la parola del giorno (o /parola s01g1)\n/stato – i tuoi progressi\nNota: rispondo entro qualche minuto, non sempre all'istante.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--forza", action="store_true")
    ap.add_argument("--id")
    ap.add_argument("--prova", action="store_true")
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
        if cambiato:
            salva_progressi(progressi)
        if os.environ.get("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a") as f:
                f.write(f"changed={'true' if cambiato else 'false'}\n")
        for x in ERRORI:
            print("ERRORE:", x, file=sys.stderr)


def esegui(args, tg, progressi, config, programma, file_lezioni, adesso):
    oggi = adesso.date()
    cambiato = False if args.prova else elabora_aggiornamenti(tg, progressi, config, programma, file_lezioni, oggi)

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

    if args.ascolta and not args.prova:
        cambiato |= elabora_aggiornamenti(tg, progressi, config, programma, file_lezioni, oggi, args.ascolta)

    return cambiato


if __name__ == "__main__":
    main()
