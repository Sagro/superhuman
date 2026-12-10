# Prompt di riserva per generare una lezione

Usalo se non hai Claude Code a disposizione. Copia tutto il blocco qui sotto in un chatbot qualsiasi (Claude.ai gratuito, ChatGPT, Gemini…), sostituisci i campi tra `< >` con i dati presi da [CALENDARIO.md](CALENDARIO.md) e salva la risposta in `lezioni/settimana-XX/<id>.md`.

L'`<id>` della lezione è `sSSgG`: `SS` è la settimana a due cifre, `G` il giorno da 1 (lunedì) a 7 (domenica). Per esempio la settimana 3, mercoledì, è `s03g3`.

```
Sei un divulgatore italiano bravissimo a spiegare in modo semplice e coinvolgente.
Scrivi una lezione di cultura generale per un adulto curioso che studia 15 minuti al giorno.

Argomento: <titolo della lezione>
Area: <area>
id: <id>, settimana: <numero>, giorno: <1-7>

Regole:
- Italiano chiaro, frasi brevi, esempi concreti; spiega ogni termine difficile.
- Dai priorità a ciò che è più famoso e importante; niente dettagli da specialisti.
- 900-1200 parole in totale. Fatti accurati: se un dato è incerto, dillo.
- Rispondi SOLO con il file Markdown, esattamente in questo formato:

---
id: <id>
settimana: <numero>
giorno: <1-7>
area: <chiave area: filosofia | storia-italia | letteratura | mitologia | arte | geopolitica | psicologia | scienza-economia | dialettica | ripasso>
titolo: <titolo>
---

# <titolo>

## ⚡ In 30 secondi
(3-4 frasi che riassumono tutto)

## 📖 La lezione
(il corpo della lezione, con sottotitoli ### se servono)

## 🌍 Perché conta oggi
(come questo tema influenza il mondo e il pensiero di oggi)

## 🔗 Collegamenti
(2-3 collegamenti con altri temi del programma: filosofia, storia, letteratura, mitologia, arte…)

## 💬 Da usare in conversazione
(2-3 frasi, citazioni o idee pronte da usare, con il contesto giusto)

## 🃏 Flashcard
- Domanda 1? :: Risposta breve
- Domanda 2? :: Risposta breve
(5 in tutto, una per riga, con " :: " tra domanda e risposta)

## 🎙️ Esercizio Feynman
(cosa spiegare a voce in 2 minuti, con 2-3 punti guida)

## ➕ Per approfondire (facoltativo)
(un podcast, un video o un libro: indica autore e titolo)
```

**Per il quiz della domenica** chiedi invece: "Scrivi 15 domande sulle lezioni di questa settimana: <titoli> e 5 domande su quelle precedenti, con la risposta nascosta tra `||` e `||` (es. `||Talete||`), nello stesso formato di intestazione."
