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

from comune import (ROOT, carica_config, carica_parole, carica_programma, carica_progressi,
                    estrai_flashcard, leggi_lezione, mappa_lezioni)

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


def main():
    if SITE.exists():
        shutil.rmtree(SITE)
    shutil.copytree(ROOT / "docs", SITE)
    shutil.copytree(ROOT / "lezioni", SITE / "lezioni")  # lezioni e immagini
    (SITE / "dati").mkdir(exist_ok=True)
    converti_svg()

    programma = carica_programma()
    file_lezioni = mappa_lezioni()
    audio_pronti = audio.genera(SITE / "audio")
    indice, flashcard, ricerca = [], [], {}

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
            for d, r in estrai_flashcard(corpo):
                flashcard.append({"id": f"{l['id']}-{len([f for f in flashcard if f['lezione'] == l['id']]) + 1}",
                                  "lezione": l["id"], "data": l["data"], "area": l["area"], "d": d, "r": r})
        else:
            voce["file"] = None
        indice.append(voce)

    # parole del giorno: un file per la dashboard e una flashcard ciascuna
    date = {l["id"]: l["data"] for l in programma["lezioni"]}
    parole = [dict(p, data=date[p["id"]]) for p in carica_parole().values() if p["id"] in date]
    for p in parole:
        flashcard.append({"id": f"parola-{p['id']}", "lezione": p["id"], "data": p["data"], "area": "parole",
                          "d": f"Che cosa significa «{p['parola']}»?", "r": p["significato"]})

    def scrivi(nome, dati):
        (SITE / "dati" / nome).write_text(json.dumps(dati, ensure_ascii=False), encoding="utf-8")

    scrivi("indice.json", {"aree": programma["aree"], "lezioni": indice})
    scrivi("flashcard.json", flashcard)
    scrivi("ricerca.json", ricerca)
    scrivi("parole.json", parole)
    for nome in ("linea-tempo.json", "luoghi.json"):
        f = ROOT / "dati" / nome
        scrivi(nome, json.loads(f.read_text(encoding="utf-8")) if f.exists() else [])
    scrivi("progressi.json", carica_progressi()["lezioni"])
    scrivi("config.json", carica_config())

    with open(SITE / "dati" / "flashcard.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter=";")
        for c in flashcard:
            w.writerow([c["d"], c["r"], f"superhuman {c['area']} {c['lezione']}"])

    disponibili = sum(1 for v in indice if v["file"])
    print(f"Sito in {SITE}: {disponibili}/{len(indice)} lezioni, {len(flashcard)} flashcard, {len(parole)} parole")


if __name__ == "__main__":
    main()
