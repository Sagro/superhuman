"""Costruisce il sito della dashboard in _site/ (docs + lezioni + dati generati).

Uso:  python scripts/build_site.py
Prova in locale:  python -m http.server 8000 --directory _site
"""
import csv
import json
import re
import shutil
import subprocess

import audio

from comune import (ROOT, carica_config, carica_flashcard, carica_parole, carica_programma, carica_progressi,
                    carica_quiz, leggi_lezione, mappa_lezioni, profili)

SITE = ROOT / "_site"


def testo_semplice(md):
    md = re.sub(r"[#*_`>|\[\]()]", " ", md)
    return re.sub(r"\s+", " ", md).lower()


def converti_svg():
    """Crea un PNG accanto a ogni SVG (Telegram non mostra gli SVG). Serve rsvg-convert."""
    svgs = list((SITE / "lezioni").glob("**/*.svg"))
    if not svgs:
        return
    if not shutil.which("rsvg-convert"):
        print("Avviso: rsvg-convert non trovato, PNG non generati (normale in locale)")
        return
    for svg in svgs:
        subprocess.run(["rsvg-convert", "-w", "1080", "-o", str(svg.with_suffix(".png")), str(svg)], check=True)
    print(f"{len(svgs)} immagini SVG convertite in PNG")


def converti_icone():
    """Icone PNG per installare il sito sul telefono (iPhone vuole PNG)."""
    svg = SITE / "icona.svg"
    if not (svg.exists() and shutil.which("rsvg-convert")):
        return
    for lato in (180, 192, 512):
        subprocess.run(["rsvg-convert", "-w", str(lato), "-h", str(lato), "-o", str(SITE / f"icona-{lato}.png"), str(svg)], check=True)


def prepara_appunti(progressi):
    """Copia i vocali nel sito convertendoli in mp3 (Safari non legge l'ogg) e restituisce gli appunti da pubblicare."""
    ffmpeg = shutil.which("ffmpeg")
    appunti = {}
    for id_l, lista in progressi.get("appunti", {}).items():
        for a in lista:
            a = dict(a)
            src = ROOT / a["voce"] if a.get("voce") else None
            if src and src.exists():
                dest = SITE / a["voce"]
                dest.parent.mkdir(parents=True, exist_ok=True)
                if ffmpeg:
                    dest = dest.with_suffix(".mp3")
                    subprocess.run([ffmpeg, "-loglevel", "error", "-y", "-i", str(src), "-ac", "1", "-b:a", "48k", str(dest)], check=True)
                else:
                    shutil.copy(src, dest)
                a["voce"] = dest.relative_to(SITE).as_posix()
            elif src:
                a.pop("voce")
            appunti.setdefault(id_l, []).append(a)
    return appunti


def main():
    if SITE.exists():
        shutil.rmtree(SITE)
    shutil.copytree(ROOT / "docs", SITE)
    shutil.copytree(ROOT / "lezioni", SITE / "lezioni")  # lezioni e immagini
    (SITE / "dati").mkdir(exist_ok=True)
    converti_svg()
    converti_icone()

    programma = carica_programma()
    file_lezioni = mappa_lezioni()
    audio_pronti = audio.genera(SITE / "audio")
    if carica_config().get("prova_voci"):  # pagina prova-voci.html: togliere la chiave dopo aver scelto
        audio.genera_prova(SITE, carica_config()["prova_voci"])
    indice, ricerca = [], {}

    for l in programma["lezioni"]:
        voce = dict(l)
        path = file_lezioni.get(l["id"])
        if path:
            meta, corpo = leggi_lezione(path)
            rel = path.relative_to(ROOT).as_posix()
            voce["file"] = rel
            voce["titolo"] = meta.get("titolo", l["titolo"])
            voce["audio"] = audio_pronti.get(l["id"])
            ricerca[l["id"]] = testo_semplice(corpo)
        else:
            voce["file"] = None
        indice.append(voce)

    date = {l["id"]: l["data"] for l in programma["lezioni"]}
    pronunce = audio.genera_parole(SITE / "audio" / "parole")
    parole = [dict(p, data=date[p["id"]], audio=pronunce.get(p["id"])) for p in carica_parole().values() if p["id"] in date]
    flashcard = carica_flashcard(programma, file_lezioni)  # stessi id usati dal bot
    quiz = [dict(q, data=date[q["lezione"]]) for q in carica_quiz() if q["lezione"] in date]

    def scrivi(nome, dati):
        (SITE / "dati" / nome).write_text(json.dumps(dati, ensure_ascii=False), encoding="utf-8")

    scrivi("indice.json", {"aree": programma["aree"], "lezioni": indice})
    scrivi("flashcard.json", flashcard)
    scrivi("ricerca.json", ricerca)
    scrivi("parole.json", parole)
    for nome in ("linea-tempo.json", "luoghi.json"):
        f = ROOT / "dati" / nome
        scrivi(nome, json.loads(f.read_text(encoding="utf-8")) if f.exists() else [])
    scrivi("quiz.json", quiz)
    # i dati personali di ciascun profilo, in dati/utenti/<nome>/ (il sito sceglie con ?u=nome)
    for nome in profili():
        progressi = carica_progressi(nome)
        (SITE / "dati" / "utenti" / nome).mkdir(parents=True, exist_ok=True)
        scrivi(f"utenti/{nome}/progressi.json", progressi["lezioni"])
        scrivi(f"utenti/{nome}/appunti.json", prepara_appunti(progressi))
        # ripasso condiviso con Telegram: scatole delle flashcard ed esiti del quiz
        scrivi(f"utenti/{nome}/ripasso.json", {"carte": progressi.get("carte", {}), "quiz": progressi.get("quiz", {}),
                                               "ultimo_quiz": progressi.get("ultimo_quiz"), "lotti": progressi.get("lotti_web", []),
                                               "storico": progressi.get("storico", {}),
                                               "carte_mie": progressi.get("carte_mie", []), "prima": progressi.get("prima", {}),
                                               "richiami": progressi.get("richiami", {}), "verifiche": progressi.get("verifiche", [])})
    # compatibilità: le versioni del sito già salvate sui telefoni leggono ancora i file del primo profilo qui
    primo = next(iter(profili()))
    for nome_file in ("progressi.json", "appunti.json", "ripasso.json"):
        shutil.copy(SITE / "dati" / "utenti" / primo / nome_file, SITE / "dati" / nome_file)
    scrivi("config.json", carica_config())

    with open(SITE / "dati" / "flashcard.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter=";")
        for c in flashcard:
            w.writerow([c["d"], c["r"], f"superhuman {c['area']} {c['lezione']}{' essenziale' if c['ess'] else ''}"])

    disponibili = sum(1 for v in indice if v["file"])
    print(f"Sito in {SITE}: {disponibili}/{len(indice)} lezioni, {len(flashcard)} flashcard, {len(parole)} parole")


if __name__ == "__main__":
    main()
