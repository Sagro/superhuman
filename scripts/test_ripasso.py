"""Prove delle regole del ripasso: python scripts/test_ripasso.py"""
import random
from datetime import date, timedelta

from comune import INTERVALLI, aggiorna_carta, carica_essenziali, carica_flashcard, coda_carte, registra_quiz, scegli_domande

G = date(2026, 12, 22)


def carta(id_, giorno, ess=True):
    return {"id": id_, "data": (G + timedelta(days=giorno)).isoformat(), "ess": ess}


def prova_ordine():
    p = {"carte": {"a": {"box": 2, "due": "2026-12-20"}, "b": {"box": 1, "due": "2026-12-16"}, "c": {"box": 1, "due": "2026-12-23"}}}
    tutte = [carta("a", -9), carta("b", -9), carta("c", -9), carta("vecchia", -5), carta("nuova", 0), carta("extra", 0, False), carta("domani", 1)]
    coda, extra = coda_carte(p, tutte, G, nuove=1)
    assert [c["id"] for c in coda] == ["b", "a", "nuova"]
    assert [c["id"] for c in extra] == ["extra"]
    aggiorna_carta(p, "nuova", True, G)
    assert [c["id"] for c in coda_carte(p, tutte, G, nuove=1)[0]] == ["b", "a"]  # il posto delle nuove è finito


def prova_scatole():
    p = {}
    aggiorna_carta(p, "x", False, G)
    aggiorna_carta(p, "x", True, G)  # ripetuta subito dopo l'errore: torna comunque domani e conta una volta
    assert p["carte"]["x"]["box"] == 1 and p["carte"]["x"]["due"] == "2026-12-23"
    assert p["storico"]["2026-12-22"]["c"] == [0, 1]
    giorno, attese = G, []
    for _ in range(7):
        prima = giorno = date.fromisoformat(p["carte"]["x"]["due"])
        aggiorna_carta(p, "x", True, giorno)
        attese.append((date.fromisoformat(p["carte"]["x"]["due"]) - prima).days)
    assert attese == [4, 10, 25, 60, 120, 120, 120]


def prova_quiz():
    p = {"quiz": {"err": {"ultima": "2026-12-21", "ultimo_esito": False}, "senza": {"ultima": "2026-12-15"},
                  "ok": {"ultima": "2026-12-15", "ultimo_esito": True}, "oggi": {"ultima": "2026-12-22", "ultimo_esito": False}}}
    q = [{"id": i} for i in ("ok", "oggi", "nuova", "senza", "err")]
    assert [x["id"] for x in scegli_domande(p, q, G, 3)] == ["err", "senza", "nuova"]
    assert [x["id"] for x in scegli_domande(p, q, G, 9)] == ["err", "senza", "nuova", "ok", "oggi"]
    registra_quiz(p, "err", True, G)
    assert [x["id"] for x in scegli_domande(p, q, G, 1)] == ["senza"]


def prova_essenziali():
    numero = {}
    for c in carica_flashcard():
        if c["area"] not in ("parole", "legami"):
            numero.setdefault(c["lezione"], []).append(c["ess"])
    assert all(sum(v) == 4 for v in numero.values()), [k for k, v in numero.items() if sum(v) != 4]
    assert set(carica_essenziali()) == set(numero), "dati/essenziali.json va aggiornato con le nuove lezioni"


def simula(giorni=182, sapute=.9):
    """Un ciclo intero: 4 essenziali per lezione (sei giorni su sette) più la parola. Restituisce i ripassi al giorno."""
    random.seed(1)
    p, conta = {}, []
    tutte = [carta(f"{g}-{i}", g) for g in range(giorni) for i in range(1 if g % 7 == 6 else 5)]
    for g in range(giorni):
        coda, _ = coda_carte(p, tutte, G + timedelta(days=g))
        for c in coda:
            aggiorna_carta(p, c["id"], random.random() < sapute, G + timedelta(days=g))
        conta.append(len(coda))
    assert len(p["carte"]) == len(tutte)  # nessuna carta resta mai vista
    return conta


if __name__ == "__main__":
    for f in (prova_ordine, prova_scatole, prova_quiz, prova_essenziali):
        f()
    for s in (.95, .9, .8):
        n = simula(sapute=s)
        print(f"sapute {s:.0%}: ripassi al giorno per mese", [round(sum(n[i:i + 30]) / 30) for i in range(0, 180, 30)], "massimo", max(n))
    print("ok, intervalli", list(INTERVALLI.values()))
