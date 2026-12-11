"""Versione audio delle lezioni, con la sintesi vocale gratuita di edge-tts.

Genera _site/audio/<id>.mp3 solo per le lezioni vicine a oggi (da 7 giorni prima a 6 giorni dopo),
per non appesantire il sito. I file già generati si riusano dalla cartella .cache/audio
(salvata tra un'esecuzione e l'altra da actions/cache).
Prova in locale:  python scripts/audio.py s01g1   (scrive il testo letto in _site/audio/s01g1.txt)
"""
import hashlib
import re
import shutil
import subprocess
import sys
from datetime import date, timedelta

from comune import ROOT, carica_config, carica_programma, leggi_lezione, mappa_lezioni, ora_locale

CACHE = ROOT / ".cache" / "audio"
SALTA = ("Riepilogo visivo", "Flashcard", "Esercizio", "Per approfondire")
SOSTITUZIONI = [(r"\ba\.C\.", "avanti Cristo"), (r"\bd\.C\.", "dopo Cristo"), (r"\bca\.", "circa"),
                (r"«|»|\"", ""), (r"\s+—\s+|\s+–\s+", ", ")]


def testo_parlato(titolo, corpo):
    parti, salta = [f"{titolo}."], False
    for blocco in re.split(r"\n\s*\n", corpo):
        b = blocco.strip()
        if not b or b.startswith("!["):  # le immagini non si leggono
            continue
        if b.startswith("# "):
            continue
        if b.startswith("## "):
            sezione = b.splitlines()[0][3:].strip()
            salta = sezione.startswith(SALTA)
            resto = "\n".join(b.splitlines()[1:])
            if salta:
                continue
            parti.append(f"{sezione}.")
            if not resto.strip():
                continue
            b = resto
        if salta:
            continue
        b = re.sub(r"^\s*[-*] ", "", b, flags=re.M)
        b = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", b)
        b = re.sub(r"[*_`#|]", "", b)
        for a, c in SOSTITUZIONI:
            b = re.sub(a, c, b)
        parti.append(re.sub(r"\s*\n\s*", " ", b))
    parti.append("Fine della lezione.")
    return "\n\n".join(parti)


def genera(dest, oggi=None, ids=None):
    """Crea gli mp3 in dest/ e restituisce {id: "audio/<id>.mp3"} per quelli disponibili."""
    config, programma, file_lezioni = carica_config(), carica_programma(), mappa_lezioni()
    oggi = oggi or ora_locale(config.get("fuso_orario", "Europe/Rome")).date()
    voce = config.get("voce_audio", "it-IT-DiegoNeural")
    da, a = (oggi - timedelta(days=7)).isoformat(), (oggi + timedelta(days=6)).isoformat()
    scelte = [l for l in programma["lezioni"] if l["id"] in file_lezioni and l["area"] != "ripasso"
              and (l["id"] in ids if ids else da <= l["data"] <= a)]
    if not scelte:
        return {}
    eseguibile = shutil.which("edge-tts")
    if not eseguibile:
        print("Avviso: edge-tts non installato, audio non generati (normale in locale)")
    dest.mkdir(parents=True, exist_ok=True)
    CACHE.mkdir(parents=True, exist_ok=True)
    pronti = {}
    for l in scelte:
        meta, corpo = leggi_lezione(file_lezioni[l["id"]])
        testo = testo_parlato(meta.get("titolo", l["titolo"]), corpo)
        (dest / f"{l['id']}.txt").write_text(testo, encoding="utf-8")
        impronta = hashlib.sha1(f"{voce}\n{testo}".encode()).hexdigest()[:12]
        cache = CACHE / f"{l['id']}-{impronta}.mp3"
        if not cache.exists() and eseguibile:
            try:
                subprocess.run([eseguibile, "--voice", voce, "--rate", "+5%", "-f", str(dest / f"{l['id']}.txt"),
                                "--write-media", str(cache)], check=True, timeout=600)
            except (subprocess.SubprocessError, OSError) as e:
                print(f"Avviso: audio di {l['id']} non generato: {e}")
                cache.unlink(missing_ok=True)
        if cache.exists():
            shutil.copy(cache, dest / f"{l['id']}.mp3")
            pronti[l["id"]] = f"audio/{l['id']}.mp3"
    if not ids:  # pulizia: la cache tiene solo le lezioni della finestra attuale
        for vecchio in CACHE.glob("*.mp3"):
            if vecchio.name.split("-")[0] not in {l["id"] for l in scelte}:
                vecchio.unlink()
    print(f"Audio: {len(pronti)}/{len(scelte)} lezioni")
    return pronti


if __name__ == "__main__":
    print(genera(ROOT / "_site" / "audio", ids=set(sys.argv[1:]) or None))
