"""Versione audio delle lezioni, con la sintesi vocale gratuita di edge-tts.

Genera _site/audio/<id>.mp3 per tutte le lezioni scritte (tranne i quiz della domenica).
Per non appesantire il sito, l'audio è ricompresso con ffmpeg in mp3 mono a 24 kbps:
per una voce è più che sufficiente, e una lezione pesa circa 3 MB.
I file già generati si riusano dalla cartella .cache/audio (salvata da actions/cache):
si rigenera solo l'audio delle lezioni nuove o modificate, o se cambia la voce.
Prova in locale:  python scripts/audio.py s01g1   (scrive il testo letto in _site/audio/s01g1.txt)
"""
import hashlib
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

from comune import ROOT, carica_config, carica_programma, leggi_lezione, mappa_lezioni

CACHE = ROOT / ".cache" / "audio"
# volume normalizzato e alzato (-14 LUFS, come i podcast più "forti"), poi mono, 24 kHz, 24 kbps
QUALITA = ["-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ac", "1", "-ar", "24000", "-b:a", "24k"]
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


def sintetizza(edge, ffmpeg, voce, testo_file, cache):
    """edge-tts produce un mp3 a 48 kbps; ffmpeg lo ricomprime. Restituisce un messaggio d'errore o None."""
    grezzo = cache.with_suffix(".grezzo.mp3")
    try:
        subprocess.run([edge, "--voice", voce, "--rate", "+5%", "-f", str(testo_file),
                        "--write-media", str(grezzo)], check=True, timeout=900, capture_output=True)
        if ffmpeg:
            subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-i", str(grezzo), *QUALITA, str(cache)],
                           check=True, timeout=600)
            grezzo.unlink()
        else:
            grezzo.rename(cache)
    except (subprocess.SubprocessError, OSError) as e:
        cache.unlink(missing_ok=True)
        grezzo.unlink(missing_ok=True)
        return str(e)
    return None


def genera(dest, ids=None):
    """Crea gli mp3 in dest/ e restituisce {id: "audio/<id>.mp3"} per quelli disponibili."""
    config, programma, file_lezioni = carica_config(), carica_programma(), mappa_lezioni()
    voce = config.get("voce_audio", "it-IT-DiegoNeural")
    scelte = [l for l in programma["lezioni"] if l["id"] in file_lezioni and l["area"] != "ripasso"
              and (not ids or l["id"] in ids)]
    if not scelte:
        return {}
    edge, ffmpeg = shutil.which("edge-tts"), shutil.which("ffmpeg")
    if not edge:
        print("Avviso: edge-tts non installato, audio non generati (normale in locale)")
    dest.mkdir(parents=True, exist_ok=True)
    CACHE.mkdir(parents=True, exist_ok=True)

    lavori, in_uso = [], set()
    for l in scelte:
        meta, corpo = leggi_lezione(file_lezioni[l["id"]])
        testo = testo_parlato(meta.get("titolo", l["titolo"]), corpo)
        testo_file = dest / f"{l['id']}.txt"
        testo_file.write_text(testo, encoding="utf-8")
        impronta = hashlib.sha1(f"{voce}\n{QUALITA}\n{testo}".encode()).hexdigest()[:12]
        cache = CACHE / f"{l['id']}-{impronta}.mp3"
        in_uso.add(cache.name)
        lavori.append((l["id"], testo_file, cache))

    da_fare = [(i, t, c) for i, t, c in lavori if not c.exists() and edge]
    if da_fare:
        print(f"Audio: genero {len(da_fare)} lezioni nuove o modificate…")
        with ThreadPoolExecutor(max_workers=3) as pool:
            esiti = pool.map(lambda x: (x[0], sintetizza(edge, ffmpeg, voce, x[1], x[2])), da_fare)
            for id_, errore in esiti:
                if errore:
                    print(f"Avviso: audio di {id_} non generato: {errore}")

    pronti = {}
    for id_, _, cache in lavori:
        if cache.exists():
            shutil.copy(cache, dest / f"{id_}.mp3")
            pronti[id_] = f"audio/{id_}.mp3"
    if not ids:  # pulizia: via le versioni vecchie (lezione modificata o voce cambiata)
        for f in CACHE.glob("*.mp3"):
            if f.name not in in_uso:
                f.unlink()
    print(f"Audio: {len(pronti)}/{len(scelte)} lezioni")
    return pronti


if __name__ == "__main__":
    print(genera(ROOT / "_site" / "audio", ids=set(sys.argv[1:]) or None))
