"""Versione audio delle lezioni, con la sintesi vocale gratuita di edge-tts.

Genera _site/audio/<id>.mp3 per tutte le lezioni scritte. La domenica (sSSg7) non legge il quiz:
è il podcast di ripasso della settimana, con il riassunto di ogni lezione, due domande per lezione
(con qualche secondo di silenzio per rispondere) e le parole della settimana.
Per non appesantire il sito, l'audio è ricompresso con ffmpeg in mp3 mono a 40 kbps:
per una voce è più che sufficiente, e una lezione pesa 4-5 MB.
I file già generati si riusano dalla cartella .cache/audio (salvata da actions/cache):
si rigenera solo l'audio delle lezioni nuove o modificate, o se cambia la voce.
Prova in locale:  python scripts/audio.py s01g1   (scrive il testo letto in _site/audio/s01g1.txt)
"""
import hashlib
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

from comune import ROOT, carica_config, carica_parole, carica_programma, estrai_flashcard, leggi_lezione, mappa_lezioni

CACHE = ROOT / ".cache" / "audio"
# Voce forte anche dall'altoparlante del telefono (27/12): i picchi erano già al massimo, quindi non basta alzare il
# volume. Si tolgono i bassi che il telefono non riproduce, si rinforza la fascia della voce (3 kHz), si comprime la
# differenza tra parti forti e deboli e solo dopo si alza, con un limitatore contro la distorsione. Circa -11 LUFS.
# 40 kbps: a 24 la ricompressione faceva superare il massimo ai picchi.
QUALITA = ["-af", "loudnorm=I=-16:TP=-1.5:LRA=11,highpass=f=130,equalizer=f=300:t=q:w=1:g=-3,"
           "equalizer=f=2800:t=q:w=0.7:g=5,acompressor=threshold=-26dB:ratio=5:attack=1:release=80:knee=6,"
           "volume=21dB,alimiter=limit=0.8:attack=2:release=50:level=false:latency=1",
           "-ac", "1", "-ar", "24000", "-b:a", "40k"]
# in coda all'indirizzo degli mp3: Telegram riusa il file già scaricato se l'indirizzo non cambia
VERSIONE = hashlib.sha1(str(QUALITA).encode()).hexdigest()[:6]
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
PAUSA = "[[p=4]]"  # nel testo: [[p=secondi]] è un silenzio (nel podcast, il tempo per pensare alla risposta)
PAUSA_RE = re.compile(r"\[\[p=(\d+(?:\.\d+)?)\]\]")


def testo_naturale(titolo, corpo, max_sezioni=None):
    """Come testo_parlato, ma con pause vere: mezzo secondo tra i paragrafi, più lunga prima di ogni capitolo,
    e i titoli detti come annunci. max_sezioni: per le prove, si ferma dopo quel numero di capitoli."""
    parti, salta, sezioni = [f"{pulisci(titolo)}."], False, 0
    for blocco in re.split(r"\n\s*\n", corpo):
        b = blocco.strip()
        if not b or b.startswith("![") or b.startswith("# "):
            continue
        if b.startswith("## "):
            sezione = b.splitlines()[0][3:].strip()
            salta = sezione.startswith(SALTA)
            if salta:
                continue
            sezioni += 1
            if max_sezioni and sezioni > max_sezioni:
                break
            parti += ["[[p=1.4]]", f"{pulisci(sezione)}.", "[[p=0.7]]"]
            b = "\n".join(b.splitlines()[1:]).strip()
            if not b:
                continue
        if salta:
            continue
        b = re.sub(r"^\s*[-*] ", "", b, flags=re.M)
        b = re.sub(r"\s*\(([^()]{1,80})\)", r", \1,", b)  # le parentesi si dicono come un inciso
        parti += [pulisci(b), "[[p=0.5]]"]
    parti.append("Fine della lezione.")
    return "\n".join(parti)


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


def leggi_ad_alta_voce(edge, voce, velocita, testo_file, mp3):
    """Una chiamata a edge-tts, con altri due tentativi: su centinaia di pezzi qualcuno può fallire."""
    for tentativo in range(3):
        try:
            subprocess.run([edge, "--voice", voce, f"--rate={velocita}", "-f", str(testo_file), "--write-media", str(mp3)],
                           check=True, timeout=600, capture_output=True)
            return
        except subprocess.SubprocessError:
            if tentativo == 2:
                raise
            time.sleep(5 * (tentativo + 1))


def sintetizza_podcast(edge, ffmpeg, voce, testo_file, cache, velocita="+5%"):
    """Sintetizza i pezzi di testo uno per uno e li unisce con i silenzi indicati da [[p=secondi]]."""
    if not ffmpeg:
        return "serve ffmpeg"
    pezzi = PAUSA_RE.split(testo_file.read_text(encoding="utf-8"))  # testo, secondi, testo, secondi, ...
    tmp = cache.parent / f"tmp-{cache.stem}"
    tmp.mkdir(exist_ok=True)
    try:
        wav_kw = ["-ac", "1", "-ar", "24000"]
        elenco, silenzi = [], {}
        for i, pezzo in enumerate(pezzi):
            if i % 2:  # durata di un silenzio
                if pezzo not in silenzi:
                    silenzi[pezzo] = tmp / f"silenzio-{pezzo}.wav"
                    subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono",
                                    "-t", pezzo, str(silenzi[pezzo])], check=True, timeout=60)
                elenco.append(silenzi[pezzo])
                continue
            if not pezzo.strip():
                continue
            txt, mp3, wav = tmp / f"{i}.txt", tmp / f"{i}.mp3", tmp / f"{i}.wav"
            txt.write_text(pezzo.strip(), encoding="utf-8")
            leggi_ad_alta_voce(edge, voce, velocita, txt, mp3)
            subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-i", str(mp3), *wav_kw, str(wav)], check=True, timeout=300)
            elenco.append(wav)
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


def sintetizza(edge, ffmpeg, voce, testo_file, cache, velocita="+5%"):
    """edge-tts produce un mp3 a 48 kbps; ffmpeg lo ricomprime. Restituisce un messaggio d'errore o None."""
    grezzo = cache.with_suffix(".grezzo.mp3")
    try:
        subprocess.run([edge, "--voice", voce, f"--rate={velocita}", "-f", str(testo_file),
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
    voce = config.get("voce_audio", "it-IT-IsabellaNeural")
    velocita = config.get("velocita_audio", "+0%")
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
            testo = testo_naturale(meta.get("titolo", l["titolo"]), corpo)  # con pause e titoli (scelta del 17/12)
        testo_file = dest / f"{l['id']}.txt"
        testo_file.write_text(testo, encoding="utf-8")
        impronta = hashlib.sha1(f"{voce}\n{velocita}\n{QUALITA}\n{testo}".encode()).hexdigest()[:12]
        cache = CACHE / f"{l['id']}-{impronta}.mp3"
        in_uso.add(cache.name)
        lavori.append((l["id"], testo_file, cache))

    da_fare = [(i, t, c) for i, t, c in lavori if not c.exists() and edge]
    if da_fare:
        print(f"Audio: genero {len(da_fare)} lezioni nuove o modificate…")
        with ThreadPoolExecutor(max_workers=6) as pool:
            # ogni lezione è letta a pezzi, uniti con le pause [[p=secondi]] (serve ffmpeg)
            esiti = pool.map(lambda x: (x[0], (sintetizza_podcast if ffmpeg else sintetizza)(
                edge, ffmpeg, voce, x[1], x[2], velocita)), da_fare)
            for id_, errore in esiti:
                if errore:
                    print(f"Avviso: audio di {id_} non generato: {errore}")

    pronti = {}
    for id_, _, cache in lavori:
        if not cache.exists():  # sintesi fallita (es. servizio occupato): meglio la versione precedente che niente
            vecchie = sorted(CACHE.glob(f"{id_}-*.mp3"), key=lambda f: f.stat().st_mtime)
            if vecchie:
                cache = vecchie[-1]
                in_uso.add(cache.name)
                print(f"Avviso: per {id_} uso la versione audio precedente")
        if cache.exists():
            shutil.copy(cache, dest / f"{id_}.mp3")
            pronti[id_] = f"audio/{id_}.mp3"
    if not ids:  # pulizia: via le versioni vecchie (lezione modificata o voce cambiata)
        for f in CACHE.glob("*.mp3"):
            if f.name not in in_uso and not f.name.startswith("prova-"):
                f.unlink()
    print(f"Audio: {len(pronti)}/{len(scelte)} lezioni")
    return pronti


def genera_parole(dest):
    """La pronuncia delle parole del giorno: la parola due volte, poi la frase d'esempio, un po' più lente delle lezioni.
    Si legge la forma con l'accento segnato («abulìa»), così la voce non sbaglia. Restituisce {id: "audio/parole/<id>.mp3"}."""
    edge, ffmpeg = shutil.which("edge-tts"), shutil.which("ffmpeg")
    if not (edge and ffmpeg):
        return {}
    voce, cartella = carica_config().get("voce_audio", "it-IT-IsabellaNeural"), CACHE / "parole"
    dest.mkdir(parents=True, exist_ok=True)
    cartella.mkdir(parents=True, exist_ok=True)

    def una(p):
        testo = f"{p['accento']}.\n[[p=0.8]]\n{p['accento']}.\n[[p=0.9]]\n{pulisci(p['esempio'])}"
        cache = cartella / f"{p['id']}-{hashlib.sha1(f'{voce}{QUALITA}{testo}'.encode()).hexdigest()[:12]}.mp3"
        if not cache.exists():
            copione = cartella / f"{p['id']}.txt"
            copione.write_text(testo, encoding="utf-8")
            errore = sintetizza_podcast(edge, ffmpeg, voce, copione, cache, "-10%")
            copione.unlink()
            if errore:
                print(f"Avviso: pronuncia di {p['parola']} non generata: {errore}")
                return p["id"], None
        shutil.copy(cache, dest / f"{p['id']}.mp3")
        return p["id"], cache

    with ThreadPoolExecutor(max_workers=6) as pool:
        esiti = dict(pool.map(una, carica_parole().values()))
    in_uso = {c.name for c in esiti.values() if c}
    for f in cartella.glob("*.mp3"):  # via le versioni vecchie, ma non se la nuova non è riuscita
        if f.name not in in_uso and esiti.get(f.name.split("-")[0]):
            f.unlink()
    pronte = {i: f"audio/parole/{i}.mp3" for i, c in esiti.items() if c}
    print(f"Pronuncia: {len(pronte)}/{len(esiti)} parole")
    return pronte


# ---------- prova delle voci: lo stesso brano letto in modi diversi, da confrontare ----------
PROVE = [  # (file, titolo per la pagina, voce, velocità, con pause)
    ("1-attuale", "Come oggi: Isabella, tutto di fila, un po' più veloce", "it-IT-IsabellaNeural", "+5%", False),
    ("2-isabella-pause", "Isabella, velocità normale, con pause e titoli", "it-IT-IsabellaNeural", "+0%", True),
    ("3-giuseppe-pause", "Giuseppe (voce multilingue), velocità normale, con pause e titoli",
     "it-IT-GiuseppeMultilingualNeural", "+0%", True),
]


def genera_prova(site, id_lezione, sezioni=3):
    """Scrive site/prova-voci.html con le tre versioni dell'inizio della lezione (In breve e primi capitoli)."""
    edge, ffmpeg = shutil.which("edge-tts"), shutil.which("ffmpeg")
    path = mappa_lezioni().get(id_lezione)
    if not (edge and ffmpeg and path):
        print("Prova voci: serve edge-tts, ffmpeg e la lezione (normale in locale)")
        return
    meta, corpo = leggi_lezione(path)
    dest = site / "audio" / "prove"
    dest.mkdir(parents=True, exist_ok=True)
    CACHE.mkdir(parents=True, exist_ok=True)
    try:  # elenco delle voci italiane disponibili, utile per provarne altre
        voci = subprocess.run([edge, "--list-voices"], capture_output=True, text=True, timeout=120).stdout
        (dest / "voci.txt").write_text("\n".join(r for r in voci.splitlines() if "it-IT" in r), encoding="utf-8")
    except (subprocess.SubprocessError, OSError):
        pass
    righe = []
    for nome, titolo, voce, velocita, pause in PROVE:
        testo = testo_naturale(meta["titolo"], corpo, sezioni) if pause else PAUSA_RE.sub(
            "", testo_naturale(meta["titolo"], corpo, sezioni)).replace("\n", " ")
        tf = dest / f"{nome}.txt"
        tf.write_text(testo, encoding="utf-8")
        cache = CACHE / f"prova-{nome}-{hashlib.sha1(f'{voce}{velocita}{QUALITA}{testo}'.encode()).hexdigest()[:12]}.mp3"
        errore = None
        if not cache.exists():
            errore = (sintetizza_podcast if pause else sintetizza)(edge, ffmpeg, voce, tf, cache, velocita)
        if cache.exists():
            shutil.copy(cache, dest / f"{nome}.mp3")
            righe.append(f'<section><h2>{titolo}</h2><audio controls preload="none" src="audio/prove/{nome}.mp3"></audio></section>')
        else:
            righe.append(f"<section><h2>{titolo}</h2><p>Non generato: {errore}</p></section>")
    (site / "prova-voci.html").write_text(f"""<!doctype html><html lang="it"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Prova delle voci · Superhuman</title>
<link rel="stylesheet" href="style.css"><style>main{{max-width:640px;margin:0 auto;padding:20px}}section{{margin:22px 0}}
h2{{font-size:17px;margin:0 0 8px}}audio{{width:100%}}</style></head><body><main>
<h1>Prova delle voci</h1><p class="muted">L'inizio della lezione «{meta['titolo']}» (In breve e primi capitoli), letto in tre modi.
Ascolta un paio di minuti di ognuno e scegli quello che suona più naturale.</p>{''.join(righe)}
<p class="muted" style="font-size:13px">Voci italiane disponibili: <a href="audio/prove/voci.txt">elenco</a>.</p></main></body></html>""",
        encoding="utf-8")
    print(f"Prova voci: {sum('<audio' in r for r in righe)}/{len(PROVE)} versioni")


if __name__ == "__main__":
    print(genera(ROOT / "_site" / "audio", ids=set(sys.argv[1:]) or None))
