"""Funzioni condivise: configurazione, lezioni, data di oggi, progressi."""
import json
import random
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEZIONI_DIR = ROOT / "lezioni"
PROGRESSI = ROOT / "dati" / "progressi.json"


def carica_config():
    return json.loads((ROOT / "config.json").read_text(encoding="utf-8"))


def carica_programma(data_inizio=None):
    """Il programma con le date di chi parte il giorno data_inizio (di default quelle del file)."""
    programma = json.loads((ROOT / "dati" / "programma.json").read_text(encoding="utf-8"))
    if data_inizio and programma["lezioni"]:
        scarto = (date.fromisoformat(data_inizio) - date.fromisoformat(programma["lezioni"][0]["data"])).days
        if scarto:
            for l in programma["lezioni"]:
                l["data"] = (date.fromisoformat(l["data"]) + timedelta(days=scarto)).isoformat()
    return programma


def carica_parole():
    """Le parole del giorno, indicizzate per id del giorno (sSSgG)."""
    path = ROOT / "dati" / "parole.json"
    if not path.exists():
        return {}
    return {p["id"]: p for p in json.loads(path.read_text(encoding="utf-8"))}


def accorcia(testo, n):
    return testo if len(testo) <= n else testo[:n - 1].rsplit(" ", 1)[0] + "…"


def carica_quiz():
    """Domande a scelta multipla: quelle scritte per le lezioni (dati/quiz.json) più una per
    ogni parola del giorno, con le definizioni di altre parole come risposte sbagliate."""
    import random
    path = ROOT / "dati" / "quiz.json"
    domande = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    parole = list(carica_parole().values())
    brevi = [p for p in parole if len(p["significato"]) <= 100]
    for p in brevi:
        altre = [x["significato"] for x in brevi if x["id"] != p["id"]]
        if len(altre) < 3:
            break
        domande.append({"id": f"parola-{p['id']}", "lezione": p["id"],
                        "domanda": f"Parola del giorno: che cosa significa «{p['parola']}»?",
                        "giusta": p["significato"], "sbagliate": random.Random(p["id"]).sample(altre, 3),
                        "spiegazione": accorcia(p["etimologia"].replace("*", ""), 200)})
    return domande


def ora_locale(fuso="Europe/Rome"):
    """Ora attuale nel fuso indicato (con ripiego manuale per Europe/Rome se manca tzdata)."""
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo(fuso))
    except Exception:
        utc = datetime.now(timezone.utc)
        # Ora legale UE: dall'ultima domenica di marzo all'ultima di ottobre, alle 01:00 UTC
        def ultima_domenica(anno, mese):
            d = date(anno, mese + 1, 1) - timedelta(days=1)
            return d - timedelta(days=(d.weekday() + 1) % 7)
        inizio = datetime.combine(ultima_domenica(utc.year, 3), datetime.min.time(), timezone.utc) + timedelta(hours=1)
        fine = datetime.combine(ultima_domenica(utc.year, 10), datetime.min.time(), timezone.utc) + timedelta(hours=1)
        offset = 2 if inizio <= utc < fine else 1
        return utc.astimezone(timezone(timedelta(hours=offset)))


def id_del_giorno(giorno: date, data_inizio: str):
    """Restituisce l'id della lezione (es. s01g1) per una data, o None se fuori dal ciclo."""
    delta = (giorno - date.fromisoformat(data_inizio)).days
    if delta < 0 or delta >= 26 * 7:
        return None
    return f"s{delta // 7 + 1:02d}g{delta % 7 + 1}"


def leggi_lezione(path: Path):
    """Restituisce (metadati, corpo markdown) di un file lezione."""
    testo = path.read_text(encoding="utf-8")
    meta = {}
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n", testo, re.S)
    if m:
        for riga in m.group(1).splitlines():
            if ":" in riga:
                k, v = riga.split(":", 1)
                meta[k.strip()] = v.strip()
        testo = testo[m.end():]
    return meta, testo.strip()


def mappa_lezioni():
    """id -> Path di tutti i file lezione presenti."""
    out = {}
    for p in sorted(LEZIONI_DIR.glob("**/*.md")):
        meta, _ = leggi_lezione(p)
        if meta.get("id"):
            out[meta["id"]] = p
    return out


def estrai_flashcard(corpo: str):
    """Coppie (domanda, risposta) dalla sezione Flashcard (righe '- domanda :: risposta')."""
    carte, dentro = [], False
    for riga in corpo.splitlines():
        if riga.startswith("## "):
            dentro = "Flashcard" in riga
            continue
        if dentro and riga.startswith("- ") and " :: " in riga:
            d, r = riga[2:].split(" :: ", 1)
            carte.append((d.strip(), r.strip()))
    return carte


# giorni prima di rivedere una carta, per scatola (Leitner). Gli stessi valori sono in docs/app.js.
INTERVALLI = {1: 1, 2: 4, 3: 10, 4: 25, 5: 60, 6: 120}
ULTIMA_SCATOLA = max(INTERVALLI)


def carica_essenziali():
    """{id lezione: numeri delle 4 flashcard che entrano da sole nel ripasso}; le altre sono facoltative."""
    p = ROOT / "dati" / "essenziali.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def carica_flashcard(programma=None, file_lezioni=None):
    """Tutte le flashcard (lezioni + parole del giorno) con id stabili, uguali per sito e bot."""
    programma = programma or carica_programma()
    file_lezioni = file_lezioni if file_lezioni is not None else mappa_lezioni()
    essenziali = carica_essenziali()
    carte = []
    for l in programma["lezioni"]:
        path = file_lezioni.get(l["id"])
        if not path:
            continue
        _, corpo = leggi_lezione(path)
        for i, (d, r) in enumerate(estrai_flashcard(corpo), 1):
            carte.append({"id": f"{l['id']}-{i}", "lezione": l["id"], "data": l["data"], "area": l["area"], "d": d, "r": r,
                          "ess": i in essenziali.get(l["id"], (1, 2, 3, 4))})
    date_ = {l["id"]: l["data"] for l in programma["lezioni"]}
    for p in carica_parole().values():
        if p["id"] in date_:
            carte.append({"id": f"parola-{p['id']}", "lezione": p["id"], "data": date_[p["id"]], "area": "parole",
                          "d": f"Che cosa significa «{p['parola']}»?", "r": p["significato"], "ess": True})
    for c in carica_collegamenti():  # arrivano con la seconda delle due lezioni che collegano
        a, b = c["lezioni"]
        if a in file_lezioni and b in file_lezioni:
            carte.append({"id": c["id"], "lezione": b, "altra": a, "data": date_[b], "area": "legami",
                          "d": c["d"], "r": c["r"], "ess": True})
    return carte


def carica_collegamenti():
    """Le domande che uniscono due lezioni: [{id: "lega-1", lezioni: [prima, seconda], d, r}]."""
    p = ROOT / "dati" / "collegamenti.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []


ID_CARTA = r"(?:parola-)?s\d\dg[1-7](?:-\d+)?|mia-[a-z0-9]{4,12}|lega-\d{1,3}"  # carte e domande valide


def carte_personali(progressi):
    """Le flashcard create da chi studia (dal testo sul sito o con /carta su Telegram)."""
    return [{"id": c["id"], "lezione": c["lezione"], "data": c["data"], "area": "mie", "d": c["d"], "r": c["r"], "ess": True}
            for c in progressi.get("carte_mie", [])]


def aggiungi_carta(progressi, id_carta, lezione, d, r, oggi):
    if any(c["id"] == id_carta for c in progressi.get("carte_mie", [])):
        return False
    progressi.setdefault("carte_mie", []).append(
        {"id": id_carta, "lezione": lezione, "data": oggi.isoformat(), "d": d.strip()[:300], "r": r.strip()[:600]})
    return True


def domande_prima(id_lezione, domande=None):
    """Le due domande da fare prima di leggere: le prime due del quiz della lezione."""
    domande = domande if domande is not None else carica_quiz()
    return sorted((q for q in domande if q["lezione"] == id_lezione and q["id"] != f"parola-{id_lezione}"),
                  key=lambda q: q["id"])[:2]


def aggiorna_carta(progressi, id_carta, sapevo, oggi):
    """Leitner: se la sapevi sale di scatola, altrimenti torna alla prima.
    Ripeterla prima della scadenza (es. subito dopo averla sbagliata) non la fa salire e non conta nel bilancio."""
    carte = progressi.setdefault("carte", {})
    prima = carte.get(id_carta)
    in_anticipo = bool(prima) and prima["due"] > oggi.isoformat()
    if in_anticipo and sapevo:
        return prima["box"]
    box = min((prima or {}).get("box", 0) + 1, ULTIMA_SCATOLA) if sapevo else 1
    carte[id_carta] = {"box": box, "due": (oggi + timedelta(days=INTERVALLI[box])).isoformat(),
                       "dal": prima.get("dal", "") if prima else oggi.isoformat()}
    if not in_anticipo:
        conta_giorno(progressi, oggi, "c", sapevo)
    return box


def conta_giorno(progressi, oggi, tipo, ok):
    """Registro giornaliero per il bilancio: {"2026-12-14": {"q": [giuste, totale], "c": [sapute, totale]}}."""
    g = progressi.setdefault("storico", {}).setdefault(oggi.isoformat(), {}).setdefault(tipo, [0, 0])
    g[0] += bool(ok)
    g[1] += 1


def aggiungi_appunto(progressi, id_lezione, oggi, testo=None, voce=None):
    """Appunti personali per lezione: testo scritto o un vocale (percorso del file .ogg)."""
    voce_ap = {"data": oggi.isoformat()}
    if testo:
        voce_ap["testo"] = testo.strip()[:3000]
    if voce:
        voce_ap["voce"] = voce
    progressi.setdefault("appunti", {}).setdefault(id_lezione, []).append(voce_ap)
    progressi["ultimo_appunto"] = id_lezione


def coda_carte(progressi, tutte, oggi, nuove=8):
    """(da ripassare oggi, facoltative mai viste). Prima le carte già viste e scadute, dalla più in ritardo;
    poi le essenziali mai viste, dalla lezione più recente, al massimo `nuove` al giorno.
    La stessa regola è in docs/app.js (codaCarte)."""
    g, viste = oggi.isoformat(), progressi.get("carte", {})
    arrivate = [c for c in tutte if c["data"] <= g]
    scadute = sorted((c for c in arrivate if c["id"] in viste and viste[c["id"]]["due"] <= g),
                     key=lambda c: (viste[c["id"]]["due"], viste[c["id"]]["box"], c["id"]))
    mai = sorted((c for c in arrivate if c["id"] not in viste), key=lambda c: c["data"], reverse=True)
    posto = max(0, nuove - sum(v.get("dal") == g for v in viste.values()))
    return scadute + [c for c in mai if c["ess"]][:posto], [c for c in mai if not c["ess"]]


def scegli_domande(progressi, domande, oggi, n):
    """Le n domande del quiz, tra quelle delle lezioni già arrivate. Due terzi dei posti vanno al recupero
    (prima le sbagliate, poi quelle rimaste senza risposta), gli altri alle nuove, poi alle più vecchie.
    Quelle già uscite oggi solo se non c'è altro. La stessa regola è in docs/app.js (nuovoGiro)."""
    g, stat = oggi.isoformat(), progressi.get("quiz", {})
    gruppi = {"sbagliate": [], "senza": [], "nuove": [], "vecchie": [], "oggi": []}
    for q in random.sample(domande, len(domande)):
        s = stat.get(q["id"])
        gruppi["nuove" if not s else "oggi" if s.get("ultima") == g else "sbagliate" if s.get("ultimo_esito") is False
               else "senza" if "ultimo_esito" not in s else "vecchie"].append(q)
    for k in ("sbagliate", "senza", "vecchie"):
        gruppi[k].sort(key=lambda q: stat[q["id"]].get("ultima", ""))
    recupero = gruppi["sbagliate"] + gruppi["senza"]
    posti = -(-2 * n // 3)
    return (recupero[:posti] + gruppi["nuove"] + recupero[posti:] + gruppi["vecchie"] + gruppi["oggi"])[:n]


def registra_quiz(progressi, id_domanda, esatta, oggi):
    s = progressi.setdefault("quiz", {}).setdefault(id_domanda, {})
    s["giuste" if esatta else "sbagliate"] = s.get("giuste" if esatta else "sbagliate", 0) + 1
    s["ultimo_esito"] = esatta
    s["ultima"] = oggi.isoformat()
    conta_giorno(progressi, oggi, "q", esatta)


# ---------- richiamo libero ("tre cose che ricordi") ----------
def lezione_da_ricordare(progressi, adesso):
    """La lezione su cui chiedere «tre cose che ricordi»: fatta ieri, oppure oggi da almeno tre ore, e mai chiesta.
    Conta quando la lezione è stata segnata, non il calendario. La stessa regola è in docs/app.js (daRicordare)."""
    oggi, ieri = adesso.date().isoformat(), (adesso.date() - timedelta(days=1)).isoformat()
    limite = (adesso - timedelta(hours=3)).strftime("%H:%M") if adesso.hour >= 3 else "00:00"
    pronte = [(v["fatta"], v.get("ora", ""), id_) for id_, v in progressi["lezioni"].items()
              if not id_.endswith("g7") and id_ not in progressi.get("richiami", {})
              and (v.get("fatta") == ieri or v.get("fatta") == oggi and v.get("ora", "") <= limite)]
    return max(pronte)[2] if pronte else None


def segna_lezione(progressi, id_lezione, adesso, voto=None):
    voce = progressi["lezioni"].setdefault(id_lezione, {})
    if "fatta" not in voce:
        voce.update(fatta=adesso.date().isoformat(), ora=adesso.strftime("%H:%M"))
    if voto:
        voce["voto"] = int(voto)


def registra_richiamo(progressi, id_lezione, n, oggi):
    """Quante delle tre cose ricordate erano giuste (0-3)."""
    progressi.setdefault("richiami", {})[id_lezione] = {"data": oggi.isoformat(), "n": n}
    if (progressi.get("richiamo_aperto") or {}).get("id") == id_lezione:
        progressi.pop("richiamo_aperto")


# ---------- verifica ogni 30 giorni ----------
OGNI_GIORNI = 30


def crea_verifica(progressi, programma, quiz, oggi):
    """Ogni 30 giorni dall'inizio: due domande per area sulle lezioni fatte, una dell'ultimo mese e una più vecchia
    (il primo mese, entrambe recenti). Preferisce le domande mai viste. Restituisce la verifica nuova, o None."""
    from datetime import date
    lezioni = {l["id"]: l for l in programma["lezioni"]}
    fatte = progressi.setdefault("verifiche", [])
    n = (oggi - date.fromisoformat(programma["lezioni"][0]["data"])).days // OGNI_GIORNI
    if n < 1 or (fatte and fatte[-1]["n"] >= n):
        return None
    usate, viste = {d for v in fatte for d in v["domande"]}, progressi.get("quiz", {})
    mese_fa, per_area = (oggi - timedelta(days=OGNI_GIORNI)).isoformat(), {}
    for q in random.sample(quiz, len(quiz)):
        if q["lezione"] in progressi["lezioni"] and q["id"] not in usate and not q["id"].startswith("parola-"):
            per_area.setdefault(lezioni[q["lezione"]]["area"], []).append(q)
    scelte = []
    for area in (a for a in programma["aree"] if a in per_area):
        ordinate = sorted(per_area[area], key=lambda q: "ultimo_esito" in viste.get(q["id"], {}))
        recenti = [q for q in ordinate if lezioni[q["lezione"]]["data"] >= mese_fa]
        vecchie = [q for q in ordinate if lezioni[q["lezione"]]["data"] < mese_fa]
        prese = recenti[:1] + vecchie[:1]
        for q in recenti[1:] + vecchie[1:]:  # manca una delle due: un'altra domanda, se si può da un'altra lezione
            if len(prese) < 2 and all(q["lezione"] != p["lezione"] for p in prese):
                prese.append(q)
        prese += [q for q in ordinate if q not in prese][:2 - len(prese)]
        scelte += [q["id"] for q in prese]
    if len(scelte) < 6:  # troppo poche lezioni fatte: ci riprova nei giorni dopo
        return None
    fatte.append({"n": n, "data": oggi.isoformat(), "domande": scelte, "esiti": {}})
    return fatte[-1]


def registra_verifica(progressi, id_domanda, esatta, oggi):
    """Vale la prima risposta, su Telegram o sul sito. Restituisce la verifica se con questa è completa."""
    v = next((v for v in reversed(progressi.get("verifiche", [])) if id_domanda in v["domande"]), None)
    if not v or id_domanda in v["esiti"]:
        return None
    v["esiti"][id_domanda] = int(esatta)
    registra_quiz(progressi, id_domanda, esatta, oggi)  # le sbagliate tornano per prime nel quiz della sera
    return v if len(v["esiti"]) == len(v["domande"]) else None


# ---------- profili e progressi (uno per persona) ----------
UTENTI_DIR = ROOT / "dati" / "utenti"
STATO_BOT = ROOT / "dati" / "bot.json"


def profili(config=None):
    """{nome: configurazione del profilo}: le impostazioni generali più quelle personali (data_inizio, orari).
    Il primo profilo è l'amministratore: riceve gli avvisi e approva i nuovi iscritti."""
    config = config or carica_config()
    generale = {k: v for k, v in config.items() if k != "utenti"}
    utenti = config.get("utenti") or {"sagro": {}}
    url = config.get("url_dashboard", "").rstrip("/")
    out = {}
    for i, (nome, propri) in enumerate(utenti.items()):
        cfg = {**generale, **propri, "utente": nome, "admin": i == 0}
        cfg["url_sito"] = f"{url}/#/" if i == 0 else f"{url}/?u={nome}#/"
        out[nome] = cfg
    return out


def carica_progressi(nome="sagro"):
    path = UTENTI_DIR / f"{nome}.json"
    if path.exists():
        dati = json.loads(path.read_text(encoding="utf-8"))
    elif nome == next(iter(profili())) and PROGRESSI.exists():  # vecchio file unico: diventa dell'amministratore
        dati = json.loads(PROGRESSI.read_text(encoding="utf-8"))
        for k in ("telegram_offset", "diagnostica"):
            dati.pop(k, None)
    else:
        dati = {"ultimo_invio": None, "lezioni": {}}
    dati.setdefault("lezioni", {})
    return dati


def salva_progressi(nome, dati):
    UTENTI_DIR.mkdir(parents=True, exist_ok=True)
    (UTENTI_DIR / f"{nome}.json").write_text(json.dumps(dati, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if nome == next(iter(profili())) and PROGRESSI.exists():
        PROGRESSI.unlink()  # migrazione completata


def carica_stato_bot():
    """Stato del bot condiviso da tutti: ultimo messaggio letto, richieste di iscrizione, diagnostica."""
    if STATO_BOT.exists():
        return json.loads(STATO_BOT.read_text(encoding="utf-8"))
    vecchio = json.loads(PROGRESSI.read_text(encoding="utf-8")) if PROGRESSI.exists() else {}
    return {"telegram_offset": vecchio.get("telegram_offset", 0)}


def salva_stato_bot(dati):
    STATO_BOT.write_text(json.dumps(dati, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
