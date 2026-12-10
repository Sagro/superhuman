"""Genera dati/programma.json e CALENDARIO.md a partire dalle liste qui sotto.

Modifica le liste e rilancia:  python scripts/genera_programma.py
"""
import json
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

AREE = {
    "filosofia": "Filosofia",
    "storia-italia": "Storia d'Italia e politica",
    "letteratura": "Letteratura",
    "mitologia": "Mitologia",
    "arte": "Arte",
    "geopolitica": "Storia mondiale e geopolitica",
    "psicologia": "Psicologia e bias",
    "scienza-economia": "Scienza ed economia",
    "dialettica": "Dialettica",
    "ripasso": "Ripasso e quiz",
}

FILOSOFIA = [
    "I Presocratici: la nascita della filosofia",
    "Socrate: so di non sapere",
    "Platone: il mito della caverna e le idee",
    "Aristotele: logica, etica e la via di mezzo",
    "Epicurei e Stoici: come vivere bene (Seneca, Marco Aurelio)",
    "Agostino: tempo, interiorità e la città di Dio",
    "Tommaso d'Aquino: fede e ragione",
    "Machiavelli: il fine e i mezzi",
    "Cartesio: penso, dunque sono",
    "Hobbes e Locke: Stato, contratto sociale e libertà",
    "Spinoza: Dio, natura e libertà",
    "Hume: abitudine, causalità e scetticismo",
    "Illuminismo e Rousseau: il coraggio di sapere",
    "Kant: cosa posso conoscere, cosa devo fare",
    "Hegel: la dialettica e la storia",
    "Marx: lavoro, classi e capitale",
    "Schopenhauer: la volontà e il dolore",
    "Kierkegaard: la scelta e l'angoscia",
    "Nietzsche: Dio è morto e il superuomo",
    "Mill e l'utilitarismo: la massima felicità",
    "Freud: l'inconscio",
    "L'esistenzialismo: Sartre e Camus",
    "Wittgenstein: i limiti del linguaggio",
    "Popper: la scienza e la società aperta",
    "Hannah Arendt: la banalità del male",
    "La filosofia di oggi: Rawls, Singer, Byung-Chul Han",
]

STORIA_ITALIA = [
    "Roma 1: dalla fondazione alla Repubblica",
    "Roma 2: l'Impero e la sua caduta",
    "Medioevo, Comuni e Signorie",
    "Il Rinascimento: l'Italia culla d'Europa",
    "Le dominazioni straniere (1500-1800)",
    "Risorgimento 1: Mazzini e i moti",
    "Risorgimento 2: Cavour e la diplomazia",
    "Risorgimento 3: Garibaldi e l'Unità",
    "L'Italia liberale e l'età giolittiana",
    "L'Italia nella Prima guerra mondiale",
    "Il fascismo 1: la presa del potere",
    "Il fascismo 2: il regime",
    "Seconda guerra mondiale e Resistenza",
    "Il referendum del 1946 e la Costituzione",
    "Come funzionano le istituzioni italiane",
    "I partiti della Prima Repubblica 1: DC e PCI",
    "I partiti della Prima Repubblica 2: PSI, MSI e partiti laici",
    "Il boom economico",
    "Gli anni di piombo",
    "Mani Pulite e la fine della Prima Repubblica",
    "Seconda Repubblica 1: Berlusconi e la discesa in campo",
    "Seconda Repubblica 2: Ulivo, Prodi e il bipolarismo",
    "Crisi del 2011, governi tecnici e Movimento 5 Stelle",
    "I partiti di oggi 1: la destra e il centrodestra",
    "I partiti di oggi 2: la sinistra, il centro e il M5S",
    "L'Italia nell'UE e i temi di oggi (debito, PNRR, demografia)",
]

LETTERATURA = [
    "Dante 1: la vita e l'Inferno",
    "Dante 2: Purgatorio e Paradiso",
    "Petrarca e Boccaccio",
    "Shakespeare 1: le tragedie (Amleto, Romeo e Giulietta, Macbeth)",
    "Shakespeare 2: Otello, Re Lear e le commedie",
    "Cervantes: Don Chisciotte",
    "Manzoni: I promessi sposi",
    "Leopardi: l'infinito e il pessimismo",
    "Jane Austen: Orgoglio e pregiudizio",
    "Le sorelle Brontë: Jane Eyre e Cime tempestose",
    "Dickens: Oliver Twist e Canto di Natale",
    "Victor Hugo: I miserabili",
    "Melville: Moby Dick",
    "Flaubert: Madame Bovary",
    "Tolstoj: Guerra e pace e Anna Karenina",
    "Dostoevskij 1: Delitto e castigo",
    "Dostoevskij 2: I fratelli Karamazov",
    "Verga e il Verismo: I Malavoglia",
    "Pirandello: Il fu Mattia Pascal e le maschere",
    "Kafka: La metamorfosi e Il processo",
    "Proust e Joyce: il flusso della memoria",
    "Fitzgerald e Hemingway: Il grande Gatsby e Il vecchio e il mare",
    "Orwell: 1984 e La fattoria degli animali",
    "Primo Levi: Se questo è un uomo",
    "García Márquez: Cent'anni di solitudine",
    "Calvino ed Eco: Le città invisibili e Il nome della rosa",
]

MITOLOGIA = [
    "Dal Caos agli dei: Urano, Crono, Zeus",
    "Gli dei dell'Olimpo",
    "Prometeo e Pandora",
    "Persefone, Demetra e gli amori degli dei",
    "Eracle e le dodici fatiche",
    "Perseo, Teseo e Giasone",
    "La guerra di Troia: le origini",
    "L'Iliade: l'ira di Achille",
    "L'Odissea: il viaggio di Ulisse",
    "I miti tragici: Edipo, Antigone, Medea",
    "Le Metamorfosi: Orfeo, Narciso, Icaro",
    "Roma: Enea, Romolo e Remo e gli dei romani",
    "La mitologia nella lingua di oggi",
]

ARTE = [
    "L'arte greca e romana",
    "Giotto e la rivoluzione dello spazio",
    "Brunelleschi, Donatello, Masaccio",
    "Botticelli: la Primavera e la Venere",
    "Leonardo da Vinci",
    "Michelangelo",
    "Raffaello e Tiziano",
    "Caravaggio e Bernini: il Barocco",
    "L'Impressionismo",
    "Van Gogh e il Post-impressionismo",
    "Picasso e le avanguardie",
    "Il Novecento: Dalí, Magritte, Pollock, Warhol",
    "Come leggere un quadro al museo",
]

GEOPOLITICA = [
    "Le rivoluzioni americana e francese",
    "La Rivoluzione industriale",
    "Il colonialismo",
    "Le due guerre mondiali in sintesi",
    "La Guerra fredda",
    "La nascita dell'Unione Europea",
    "Il Medio Oriente spiegato semplice",
    "Cina e Stati Uniti",
    "Russia, Ucraina e l'ordine mondiale di oggi",
]

PSICOLOGIA = [
    "Sistema 1 e Sistema 2 (Kahneman)",
    "Il bias di conferma",
    "Ancoraggio ed effetto Dunning-Kruger",
    "Le 6 leve della persuasione di Cialdini",
    "La dissonanza cognitiva",
    "Esperimenti famosi: Milgram, Asch, Stanford",
    "Maslow e la motivazione",
    "L'intelligenza emotiva",
    "Il potere delle abitudini",
]

SCIENZA = [
    "Il metodo scientifico e Galileo",
    "Newton e Darwin",
    "Einstein e la relatività in parole semplici",
    "DNA e genetica",
    "Come funziona l'intelligenza artificiale",
    "PIL, inflazione e tassi d'interesse",
    "Domanda e offerta: Adam Smith e Keynes",
    "Debito pubblico, spread, BCE e le grandi crisi (1929, 2008)",
]

DIALETTICA = [
    "Ethos, pathos e logos: la retorica di Aristotele",
    "Il messaggio chiaro: il metodo PREP",
    "Lo storytelling",
    "L'ascolto attivo",
    "L'arte di fare buone domande",
    "Fallacie logiche 1: ad hominem, uomo di paglia, falso dilemma",
    "Fallacie logiche 2: pendio scivoloso, appello all'autorità, alla maggioranza",
    "Fallacie logiche 3: correlazione e causa, generalizzazione, benaltrismo",
    "Lo steelmanning: capire davvero la tesi altrui",
    "Gestire un disaccordo senza litigare",
    "Small talk e conversazione",
    "Voce, pause e ritmo",
    "Il linguaggio del corpo",
    "L'ansia di parlare in pubblico",
    "Il discorso improvvisato in 60 secondi",
    "Presentazioni efficaci",
    "La persuasione etica",
    "Argomentare con i dati",
    "I grandi discorsi 1: Pericle e Cicerone",
    "I grandi discorsi 2: Lincoln, Churchill, Martin Luther King",
    "Rispondere a obiezioni e domande difficili",
    "Dibattito 1: pro e contro su un tema di attualità",
    "Dibattito 2: tecnologia e società",
    "Dibattito 3: etica e scelte pubbliche",
    "Usare citazioni e aneddoti",
    "Il discorso finale: 5 minuti su un tema del ciclo",
]

GIORNI = ["Lunedì", "Martedì", "Mercoledì", "Giovedì", "Venerdì", "Sabato", "Domenica"]


def main():
    config = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    inizio = date.fromisoformat(config["data_inizio"])
    assert len(FILOSOFIA) == len(STORIA_ITALIA) == len(LETTERATURA) == len(DIALETTICA) == 26
    assert len(MITOLOGIA) == len(ARTE) == 13

    venerdi = [("geopolitica", GEOPOLITICA), ("psicologia", PSICOLOGIA), ("scienza-economia", SCIENZA)]
    contatori = {k: 0 for k, _ in venerdi}
    lezioni = []
    for s in range(26):
        sett = s + 1
        giovedi = ("mitologia", MITOLOGIA[s // 2]) if s % 2 == 0 else ("arte", ARTE[s // 2])
        area_ven, lista_ven = venerdi[s % 3]
        ven = (area_ven, lista_ven[contatori[area_ven]])
        contatori[area_ven] += 1
        giornata = [
            ("filosofia", FILOSOFIA[s]),
            ("storia-italia", STORIA_ITALIA[s]),
            ("letteratura", LETTERATURA[s]),
            giovedi,
            ven,
            ("dialettica", DIALETTICA[s]),
            ("ripasso", f"Quiz della settimana {sett}"),
        ]
        for g, (area, titolo) in enumerate(giornata, start=1):
            lezioni.append({
                "id": f"s{sett:02d}g{g}",
                "settimana": sett,
                "giorno": g,
                "data": (inizio + timedelta(days=s * 7 + g - 1)).isoformat(),
                "area": area,
                "titolo": titolo,
            })

    out = {"aree": AREE, "lezioni": lezioni}
    (ROOT / "dati").mkdir(exist_ok=True)
    (ROOT / "dati" / "programma.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    righe = ["# Calendario completo (26 settimane)", "",
             f"Inizio: **{inizio.strftime('%d/%m/%Y')}**. Generato da `scripts/genera_programma.py`.", ""]
    for sett in range(1, 27):
        blocco = [l for l in lezioni if l["settimana"] == sett]
        righe += [f"## Settimana {sett} (dal {date.fromisoformat(blocco[0]['data']).strftime('%d/%m')})", "",
                  "| Giorno | Area | Lezione |", "|---|---|---|"]
        for l in blocco:
            righe.append(f"| {GIORNI[l['giorno'] - 1]} | {AREE[l['area']]} | {l['titolo']} |")
        righe.append("")
    (ROOT / "CALENDARIO.md").write_text("\n".join(righe), encoding="utf-8")
    print(f"{len(lezioni)} lezioni scritte in dati/programma.json e CALENDARIO.md")


if __name__ == "__main__":
    main()
