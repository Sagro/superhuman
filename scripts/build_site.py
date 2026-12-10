"""Costruisce il sito della dashboard in _site/ (docs + lezioni + dati generati).

Uso:  python scripts/build_site.py
Prova in locale:  python -m http.server 8000 --directory _site
"""
import csv
import json
import re
import shutil

from comune import (ROOT, carica_config, carica_programma, carica_progressi,
                    estrai_flashcard, leggi_lezione, mappa_lezioni)

SITE = ROOT / "_site"


def testo_semplice(md):
    md = re.sub(r"[#*_`>|\[\]()]", " ", md)
    return re.sub(r"\s+", " ", md).lower()


def main():
    if SITE.exists():
        shutil.rmtree(SITE)
    shutil.copytree(ROOT / "docs", SITE)
    (SITE / "dati").mkdir(exist_ok=True)

    programma = carica_programma()
    file_lezioni = mappa_lezioni()
    indice, flashcard, ricerca = [], [], {}

    for l in programma["lezioni"]:
        voce = dict(l)
        path = file_lezioni.get(l["id"])
        if path:
            meta, corpo = leggi_lezione(path)
            rel = path.relative_to(ROOT).as_posix()
            dest = SITE / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, dest)
            voce["file"] = rel
            voce["titolo"] = meta.get("titolo", l["titolo"])
            ricerca[l["id"]] = testo_semplice(corpo)
            for d, r in estrai_flashcard(corpo):
                flashcard.append({"id": f"{l['id']}-{len([f for f in flashcard if f['lezione'] == l['id']]) + 1}",
                                  "lezione": l["id"], "data": l["data"], "area": l["area"], "d": d, "r": r})
        else:
            voce["file"] = None
        indice.append(voce)

    def scrivi(nome, dati):
        (SITE / "dati" / nome).write_text(json.dumps(dati, ensure_ascii=False), encoding="utf-8")

    scrivi("indice.json", {"aree": programma["aree"], "lezioni": indice})
    scrivi("flashcard.json", flashcard)
    scrivi("ricerca.json", ricerca)
    scrivi("progressi.json", carica_progressi()["lezioni"])
    scrivi("config.json", carica_config())

    with open(SITE / "dati" / "flashcard.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter=";")
        for c in flashcard:
            w.writerow([c["d"], c["r"], f"superhuman {c['area']} {c['lezione']}"])

    disponibili = sum(1 for v in indice if v["file"])
    print(f"Sito in {SITE}: {disponibili}/{len(indice)} lezioni, {len(flashcard)} flashcard")


if __name__ == "__main__":
    main()
