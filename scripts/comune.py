"""Funzioni condivise: configurazione, lezioni, data di oggi, progressi."""
import json
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEZIONI_DIR = ROOT / "lezioni"
PROGRESSI = ROOT / "dati" / "progressi.json"


def carica_config():
    return json.loads((ROOT / "config.json").read_text(encoding="utf-8"))


def carica_programma():
    return json.loads((ROOT / "dati" / "programma.json").read_text(encoding="utf-8"))


def carica_parole():
    """Le parole del giorno, indicizzate per id del giorno (sSSgG)."""
    path = ROOT / "dati" / "parole.json"
    if not path.exists():
        return {}
    return {p["id"]: p for p in json.loads(path.read_text(encoding="utf-8"))}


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


def carica_progressi():
    if PROGRESSI.exists():
        return json.loads(PROGRESSI.read_text(encoding="utf-8"))
    return {"telegram_offset": 0, "ultimo_invio": None, "lezioni": {}}


def salva_progressi(dati):
    PROGRESSI.parent.mkdir(exist_ok=True)
    PROGRESSI.write_text(json.dumps(dati, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
