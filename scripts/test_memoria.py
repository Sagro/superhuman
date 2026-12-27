"""Prove di richiamo libero, collegamenti e verifica, con un Telegram finto: python scripts/test_memoria.py"""
import argparse
from datetime import date, datetime, timedelta

import invia_telegram as bot
from comune import (ID_CARTA, carica_collegamenti, carica_flashcard, carica_programma, carica_quiz, crea_verifica,
                    lezione_da_ricordare, mappa_lezioni, profili, registra_verifica, segna_lezione)
from test_telegram import Bilanciato, Finto

programma, file_lezioni, quiz = carica_programma(), mappa_lezioni(), carica_quiz()
config = next(iter(profili().values()))
INIZIO = date.fromisoformat(config["data_inizio"])
VUOTO = argparse.Namespace(id=None, forza=False, segna=None, ripasso=None)


def persona(progressi, config=config):
    p = object.__new__(bot.Persona)
    p.nome, p.config, p.prova, p.progressi = "prova", {**config, "admin": False}, False, {"lezioni": {}, **progressi}
    p.programma, p.tg = carica_programma(config["data_inizio"]), Finto()
    return p


def testi(p):
    out = [x["text"] for m, x in p.tg.chiamate if m == "sendMessage"]
    for t in out:
        Bilanciato(t)
        assert len(t) <= 4096
    return out


def premi(p, dati, oggi):
    bot.gestisci_update(p.tg, {"callback_query": {"id": "1", "data": dati, "message": {"message_id": 1, "chat": {"id": 1}}}},
                        p.progressi, p.config, p.programma, file_lezioni, oggi)


def scrivi(p, testo, oggi):
    bot.gestisci_update(p.tg, {"message": {"chat": {"id": 1}, "text": testo}}, p.progressi, p.config, p.programma, file_lezioni, oggi)


def prova_quando_ricordare():
    ora = datetime(2027, 1, 5, 18, 30)
    p = {"lezioni": {}}
    segna_lezione(p, "s03g1", ora - timedelta(hours=1))
    assert lezione_da_ricordare(p, ora) is None  # appena letta: è presto
    assert lezione_da_ricordare(p, ora + timedelta(hours=2)) == "s03g1"
    assert lezione_da_ricordare(p, ora + timedelta(days=1)) == "s03g1"  # segnata la sera: la chiede il giorno dopo
    assert lezione_da_ricordare(p, ora + timedelta(days=2)) is None
    p["richiami"] = {"s03g1": {"data": "2027-01-05"}}
    assert lezione_da_ricordare(p, ora + timedelta(days=1)) is None  # una volta sola
    assert lezione_da_ricordare({"lezioni": {"s02g7": {"fatta": "2027-01-04"}}}, ora) is None  # non i quiz


def prova_richiamo():
    sera, oggi = datetime(2027, 1, 5, 18, 35), date(2027, 1, 5)
    fatto = {"ultimo_invio": "2027-01-05", "lezioni": {"s04g2": {"fatta": "2027-01-05", "ora": "08:10", "voto": 4}}}
    p = persona(fatto)
    bot.esegui(VUOTO, p, file_lezioni, sera)
    assert sum("Tre cose che ricordi" in t for t in testi(p)) == 1
    bot.esegui(VUOTO, p, file_lezioni, sera + timedelta(minutes=5))
    assert len(testi(p)) == 1, "chiesto due volte"
    scrivi(p, "I Medici, Lorenzo, il 1494", oggi)
    assert p.progressi["appunti"]["s04g2"][0]["testo"].startswith("I Medici") and "I punti chiave" in testi(p)[-1]
    premi(p, "r:s04g2:2", oggi)
    assert p.progressi["richiami"]["s04g2"] == {"data": "2027-01-05", "n": 2} and "richiamo_aperto" not in p.progressi
    scrivi(p, "un appunto qualsiasi", oggi)  # dopo il richiamo i messaggi tornano semplici appunti
    assert "I punti chiave" not in testi(p)[-1]
    # chi non scrive niente vede i punti chiave con il pulsante; un appunto per un'altra lezione resta un appunto
    p = persona(fatto)
    bot.esegui(VUOTO, p, file_lezioni, sera)
    scrivi(p, "s01g1 Talete", oggi)
    assert "s01g1" in p.progressi["appunti"] and "richiamo_aperto" in p.progressi
    premi(p, "m:s04g2", oggi)
    assert "I punti chiave" in testi(p)[-1] and "richiamo_aperto" not in p.progressi
    for id_l in file_lezioni:  # i punti chiave di ogni lezione sono messaggi validi
        if not id_l.endswith("g7"):
            bot.mostra_punti(p.tg, id_l, config, file_lezioni)
    assert all("•" in t for t in testi(p)[-90:])


def prova_dal_sito():
    p, oggi = persona({}), date(2027, 1, 5)
    invio = lambda t: bot.applica_ripasso(p.tg, p.progressi, t, oggi, p.config, p.programma)
    assert invio("lotto=abc;carte=lega-1:1,s01g1-1:0;richiamo=s01g1:3")
    assert p.progressi["richiami"]["s01g1"]["n"] == 3 and p.progressi["carte"]["lega-1"]["box"] == 1
    assert not invio("lotto=abc;richiamo=s01g1:0") and p.progressi["richiami"]["s01g1"]["n"] == 3  # lotto ripetuto
    invio("lotto=abd;richiamo=s01g1:7,s01g7:1")
    assert p.progressi["richiami"]["s01g1"]["n"] == 3 and "s01g7" not in p.progressi["richiami"]


def prova_verifica():
    def fatte(giorni):
        return {l["id"]: {"fatta": l["data"]} for l in programma["lezioni"][:giorni] if l["id"] in file_lezioni}
    area = {l["id"]: l for l in programma["lezioni"]}
    assert crea_verifica({"lezioni": fatte(29)}, programma, quiz, INIZIO + timedelta(days=29)) is None
    assert crea_verifica({"lezioni": fatte(2)}, programma, quiz, INIZIO + timedelta(days=30)) is None  # troppo poche
    viste = set()
    prog = {"lezioni": fatte(110)}
    for n in (1, 2, 3):
        g = INIZIO + timedelta(days=30 * n)
        prog["lezioni"] = fatte(30 * n)
        v = crea_verifica(prog, programma, quiz, g)
        assert v["n"] == n and crea_verifica(prog, programma, quiz, g) is None
        assert not viste & set(v["domande"]) and len(set(v["domande"])) == len(v["domande"])
        viste |= set(v["domande"])
        lez = [area[q.rsplit("-", 1)[0]] for q in v["domande"]]
        assert len(v["domande"]) == 18 and all(sum(l["area"] == a for l in lez) == 2 for a in {l["area"] for l in lez})
        vecchie = sum(l["data"] < (g - timedelta(days=30)).isoformat() for l in lez)
        assert vecchie == 0 if n == 1 else vecchie >= 7, vecchie

    # la giornata intera: annuncio la mattina, tre risposte dal sito, il resto la sera su Telegram, poi i risultati
    g = INIZIO + timedelta(days=30)
    p = persona({"lezioni": fatte(30), "ultimo_invio": g.isoformat(), "ultimo_richiamo": g.isoformat(), "ultimo_promemoria": g.isoformat()})
    bot.esegui(VUOTO, p, file_lezioni, datetime(g.year, g.month, g.day, 7, 5))
    v = p.progressi["verifiche"][0]
    assert len(testi(p)) == 1 and "verifica dei 30 giorni" in testi(p)[0]
    bot.applica_ripasso(p.tg, p.progressi, "lotto=x1;verifica=" + ",".join(f"{q}:0" for q in v["domande"][:3]), g, p.config, p.programma)
    for minuto in (31, 36):
        bot.esegui(VUOTO, p, file_lezioni, datetime(g.year, g.month, g.day, 20, minuto))
    sondaggi = [i for i, (m, _) in enumerate(p.tg.chiamate, 1) if m == "sendPoll"]
    assert len(sondaggi) == 15, "la sera arrivano solo le domande mancanti, senza quiz né flashcard"
    for i in sondaggi:
        bot.gestisci_update(p.tg, {"poll_answer": {"user": {"id": 1}, "poll_id": str(i), "option_ids": [
            p.progressi["quiz_aperti"][str(i)]["giusta"]]}}, p.progressi, p.config, p.programma, file_lezioni, g)
    esito = testi(p)[-1]
    assert "15/18" in esito and "Da riprendere" in esito and v["chiusa"], esito
    assert registra_verifica(p.progressi, v["domande"][0], True, g) is None and v["esiti"][v["domande"][0]] == 0  # vale la prima
    print(esito)

    # lasciata a metà: dopo tre giorni arrivano comunque i risultati, una volta sola
    p = persona({"lezioni": fatte(30), "verifiche": [{"n": 1, "data": g.isoformat(), "domande": v["domande"],
                 "esiti": {v["domande"][0]: 1}, "inviata": True}], "ultimo_invio": (g + timedelta(days=3)).isoformat()})
    for _ in range(2):
        bot.esegui(VUOTO, p, file_lezioni, datetime(g.year, g.month, g.day, 9, 0) + timedelta(days=3))
    assert sum("senza risposta" in t for t in testi(p)) == 1 and len(testi(p)) == 1


def prova_collegamenti():
    import re
    leghe, carte = carica_collegamenti(), {c["id"]: c for c in carica_flashcard()}
    assert len({c["id"] for c in leghe}) == len(leghe)
    per_settimana = {}
    for c in leghe:
        a, b = c["lezioni"]
        assert a < b and a in file_lezioni and b in file_lezioni and re.fullmatch(ID_CARTA, c["id"]), c["id"]
        assert carte[c["id"]]["data"] == next(l["data"] for l in programma["lezioni"] if l["id"] == b)
        per_settimana[b[:3]] = per_settimana.get(b[:3], 0) + 1
    scritte = {i[:3] for i in file_lezioni}
    assert all(per_settimana.get(s, 0) >= 2 for s in scritte), "servono almeno due collegamenti per settimana"


def prova_parole():
    parole, oggi = bot.carica_parole().values(), INIZIO + timedelta(days=9)
    for p in parole:
        assert len(p.get("frasi", [])) >= 2 and p["sinonimi"] and p["accento"], p["parola"]
        radice = bot.senza_accenti(p["parola"].split()[0])
        radice = radice[:max(4, len(radice) - 4)]
        assert all(radice in bot.senza_accenti(f) for f in p["frasi"]), p["parola"]
    p = persona({"carte": {"parola-s01g1": {"box": 3, "due": "2027-01-01"}}})
    scrivi(p, "/parole", oggi)
    assert "10 finora" in testi(p)[0] and "abulìa" in testi(p)[0] and "elzevìro" not in testi(p)[0]  # niente anticipazioni
    premi(p, "p:5", oggi)
    assert len(testi(p)) == 6 and not any("serendipità" in t for t in testi(p)[1:])  # prima quelle mai ripassate
    premi(p, "c:parola-s02g1:0", oggi)
    assert p.progressi["carte"]["parola-s02g1"]["box"] == 1
    for comando, attesa in (("/parola Abulia", "abulìa"), ("/parola", "sibillino"), ("/parola elzeviro", "non c'è")):
        scrivi(p, comando, oggi if comando != "/parola" else INIZIO + timedelta(days=16))
        assert attesa in bot.senza_accenti(testi(p)[-1]) or attesa in testi(p)[-1], (comando, testi(p)[-1])
    p = persona({})
    scrivi(p, "/parole", INIZIO + timedelta(days=181))  # anche con tutte le parole i messaggi restano nei limiti
    assert sum(t.count("•") for t in testi(p)) == len(parole)


for f in (prova_parole, prova_quando_ricordare, prova_richiamo, prova_dal_sito, prova_verifica, prova_collegamenti):
    f()
for comando in ("/ricordi", "/verifica", "/bilancio", "/aiuto", "/stato", "/ripasso"):
    p = persona({"lezioni": {"s02g1": {"fatta": "2026-12-27"}}, "richiami": {"s01g1": {"data": "2026-12-26", "n": 2}}})
    scrivi(p, comando, date(2026, 12, 27))
    assert testi(p), comando
assert not bot.ERRORI, bot.ERRORI
print("Tutto bene")
