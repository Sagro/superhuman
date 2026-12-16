"""Versione audio delle lezioni, con la sintesi vocale gratuita di edge-tts.

Genera _site/audio/<id>.mp3 per tutte le lezioni scritte. La domenica (sSSg7) non legge il quiz:
è il podcast di ripasso della settimana, con il riassunto di ogni lezione, due domande per lezione
(con qualche secondo di silenzio per rispondere) e le parole della settimana.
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

from comune import ROOT, carica_config, carica_parole, carica_programma, estrai_flashcard, leggi_lezione, mappa_lezioni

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


GIORNI = ["Lunedì", "Martedì", "Mercoledì", "Giovedì", "Venerdì", "Sabato"]
PAUSA = "[PAUSA]"  # nel testo del podcast: qualche secondo di silenzio per pensare alla risposta


def pulisci(t):
    t = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", t)
    t = re.sub(r"[*_`#|]", "", t)
    for a, c in SOSTITUZIONI:
        t = re.sub(a, c, t)
    return re.sub(r"\s*\n\s*", " ", t).strip()


def in_breve(corpo):
    m = re.search(r"^## In breve\s*\n(.*?)(?=^## |\Z)", corpo, re.S | re.M)
    return pulisci(m.group(1)) if m else ""


def testo_podcast(settimana, programma, file_lezioni):
    """Il copione del ripasso della settimana, o None se manca qualche lezione."""
    lez = [l for l in programma["lezioni"] if l["settimana"] == settimana and l["giorno"] <= 6]
    if len(lez) < 6 or any(l["id"] not in file_lezioni for l in lez):
        return None
    parti = [f"Ripasso della settimana {settimana}. In una decina di minuti ripercorriamo le sei lezioni. "
             "Per ognuna ascolti il riassunto e poi due domande: dopo ogni domanda c'è qualche secondo di silenzio. "
             "Prova a rispondere ad alta voce, prima di sentire la risposta."]
    for l in lez:
        meta, corpo = leggi_lezione(file_lezioni[l["id"]])
        parti.append(f"{GIORNI[l['giorno'] - 1]}. {pulisci(meta.get('titolo', l['titolo']))}. {in_breve(corpo)}")
        carte = estrai_flashcard(corpo)
        for d, r in ([carte[0], carte[-1]] if len(carte) > 1 else carte):
            parti += [f"Domanda. {pulisci(d)}", PAUSA, f"Risposta. {pulisci(r)}"]
    parole = [carica_parole().get(l["id"]) for l in lez]
    parole = [p for p in parole if p]
    if parole:
        parti.append("Infine, le parole della settimana. " + " ".join(
            f"{p['parola'].capitalize()}: {pulisci(p['significato'])}" for p in parole))
    parti.append("Fine del ripasso. Ora prova il quiz della domenica, e racconta a qualcuno la storia che ti è piaciuta di più.")
    return "\n\n".join(parti)


def sintetizza_podcast(edge, ffmpeg, voce, testo_file, cache):
    """Sintetizza i pezzi tra una pausa e l'altra e li unisce con 4 secondi di silenzio."""
    if not ffmpeg:
        return "serve ffmpeg"
    pezzi = [x.strip() for x in testo_file.read_text(encoding="utf-8").split(PAUSA)]
    tmp = cache.parent / f"tmp-{cache.stem}"
    tmp.mkdir(exist_ok=True)
    try:
        wav_kw = ["-ac", "1", "-ar", "24000"]
        silenzio = tmp / "silenzio.wav"
        subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono",
                        "-t", "4", str(silenzio)], check=True, timeout=60)
        elenco = []
        for i, pezzo in enumerate(pezzi):
            txt, mp3, wav = tmp / f"{i}.txt", tmp / f"{i}.mp3", tmp / f"{i}.wav"
            txt.write_text(pezzo, encoding="utf-8")
            subprocess.run([edge, "--voice", voce, "--rate", "+5%", "-f", str(txt), "--write-media", str(mp3)],
                           check=True, timeout=600, capture_output=True)
            subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-i", str(mp3), *wav_kw, str(wav)], check=True, timeout=300)
            elenco.append(wav)
            if i < len(pezzi) - 1:
                elenco.append(silenzio)
        lista = tmp / "lista.txt"
        lista.write_text("".join(f"file '{w.as_posix()}'\n" for w in elenco), encoding="utf-8")
        subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lista),
                        *QUALITA, str(cache)], check=True, timeout=600)
    except (subprocess.SubprocessError, OSError) as e:
        cache.unlink(missing_ok=True)
        return str(e)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return None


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
    scelte = [l for l in programma["lezioni"] if l["id"] in file_lezioni and (not ids or l["id"] in ids)]
    if not scelte:
        return {}
    edge, ffmpeg = shutil.which("edge-tts"), shutil.which("ffmpeg")
    if not edge:
        print("Avviso: edge-tts non installato, audio non generati (normale in locale)")
    dest.mkdir(parents=True, exist_ok=True)
    CACHE.mkdir(parents=True, exist_ok=True)

    lavori, in_uso = [], set()
    for l in scelte:
        if l["area"] == "ripasso":  # domenica: il podcast di ripasso al posto della lettura del quiz
            testo = testo_podcast(l["settimana"], programma, file_lezioni)
            if not testo:
                continue
        else:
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
            esiti = pool.map(lambda x: (x[0], (sintetizza_podcast if x[0].endswith("g7") else sintetizza)(
                edge, ffmpeg, voce, x[1], x[2])), da_fare)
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
