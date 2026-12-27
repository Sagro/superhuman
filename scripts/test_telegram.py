"""Prove dei messaggi delle lezioni su Telegram, senza contattare Telegram: python scripts/test_telegram.py"""
import html
import re
from html.parser import HTMLParser

import invia_telegram as bot
from comune import carica_programma, leggi_lezione, mappa_lezioni, profili


class Bilanciato(HTMLParser):
    """Telegram rifiuta i messaggi con etichette non chiuse o citazioni una dentro l'altra."""
    def __init__(self, testo):
        super().__init__()
        self.aperti = []
        self.feed(testo)
        assert not self.aperti, f"non chiusi: {self.aperti}"

    def handle_starttag(self, tag, attrs):
        assert not (tag == "blockquote" and tag in self.aperti), "citazione dentro una citazione"
        self.aperti.append(tag)

    def handle_endtag(self, tag):
        assert self.aperti and self.aperti.pop() == tag, f"chiusura fuori posto: {tag}"


class Finto(bot.Telegram):
    def __init__(self):
        super().__init__("token", "1")
        self.chiamate = []

    def chiama(self, metodo, **params):
        self.chiamate.append((metodo, params))
        return {"ok": True, "result": {"message_id": len(self.chiamate), "poll": {"id": str(len(self.chiamate))}}}

    def audio(self, url, titolo, didascalia="", autore=""):
        self.chiama("sendAudio", audio=url)


def parole(testo):
    return re.findall(r"\w+", html.unescape(re.sub(r"<[^>]+>|" + bot.CAPITOLO, "", testo)))


programma, file_lezioni = carica_programma(), mappa_lezioni()
messaggi = 0
for nome, config in profili().items():
    for id_l, path in file_lezioni.items():
        tg, progressi = Finto(), {}
        bot.invia_lezione(tg, id_l, config, programma, file_lezioni, parola=True, progressi=progressi, fissa=True)
        testi = [p["text"] for m, p in tg.chiamate if m == "sendMessage"]
        messaggi += len(testi)
        for t in testi:
            Bilanciato(t)
            assert len(t) <= 4096, f"{id_l}: messaggio di {len(t)} caratteri"
            assert bot.CAPITOLO not in t and "<blockquote expandable></" not in t, id_l
        # copertina per prima e fissata, chiusura per ultima: entrambe con il pulsante del sito del profilo giusto
        link = f"{config['url_sito']}lezione/{id_l}"
        (m1, primo), (m2, fissato), (mu, ultimo) = tg.chiamate[0], tg.chiamate[1], tg.chiamate[-1]
        assert "#lezione" in primo["text"] and primo["reply_markup"]["inline_keyboard"][0][0]["url"] == link
        assert m2 == "pinChatMessage" and fissato["message_id"] == 1 and fissato["disable_notification"]
        assert "Fine della lezione" in ultimo["text"] and ultimo["reply_markup"]["inline_keyboard"][0][0]["url"] == link
        assert ultimo["reply_parameters"]["message_id"] == 1
        assert sum("#lezione" in t for t in testi) == 1, id_l
        # richiudere i capitoli non deve far perdere neanche una parola
        corpo = re.sub(r"\A\s*# .*\n", "", leggi_lezione(path)[1])
        paragrafi = bot.md_a_telegram(corpo)
        prima = [w for p in paragrafi if isinstance(p, str) for w in parole(p)]
        dopo = [w for p in bot.dividi(bot.capitoli(paragrafi)) if isinstance(p, str) for w in parole(p)]
        assert prima == dopo, f"{id_l}: testo perso o spostato"

tg = Finto()
bot.invia_lezione(tg, "s01g1", next(iter(profili().values())), programma, file_lezioni)
assert not any(m in ("pinChatMessage", "sendPoll") for m, _ in tg.chiamate)  # /lezione non fissa e non fa domande
print(f"Tutto bene: {len(file_lezioni)} lezioni per {len(profili())} profili, {messaggi} messaggi")
