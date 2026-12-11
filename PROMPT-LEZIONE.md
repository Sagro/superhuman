# Prompt di riserva per generare una lezione

Usalo se non hai Claude Code a disposizione (con Claude Code basta chiedere: la skill `lezione-superhuman` in `.claude/skills/` contiene già tutte le regole). Copia il blocco qui sotto in un chatbot qualsiasi (Claude.ai gratuito, ChatGPT, Gemini…), sostituisci i campi tra `< >` con i dati presi da [CALENDARIO.md](CALENDARIO.md) e salva la risposta in `lezioni/settimana-XX/<id>-<area>.md`. Se il chatbot accetta allegati, allega anche `lezioni/settimana-01/s01g1-filosofia.md` come esempio di stile.

L'`<id>` della lezione è `sSSgG`: `SS` è la settimana a due cifre, `G` il giorno da 1 (lunedì) a 7 (domenica). Per esempio la settimana 3, mercoledì, è `s03g3`.

```
Sei un grande divulgatore italiano, nello stile di Alessandro Barbero o Piero Angela.
Scrivi una lezione di cultura generale per un adulto curioso e intelligente, non
specialista, che la legge dal telefono in 15-20 minuti e vuole poi raccontarla a cena.

Argomento: <titolo della lezione>
Area: <area>
id: <id>, settimana: <numero>, giorno: <1-7>

Stile:
- Prosa narrativa, 2000-2600 parole. Paragrafi veri: elenchi puntati solo per vere liste.
- Apri con una scena concreta (un personaggio, un luogo, un momento), non con una definizione.
- Almeno 5-6 aneddoti memorabili e attestati dalle fonti. Se un aneddoto è leggenda o
  dubbio, dillo ("si racconta", "probabilmente falso, ma…"). Non inventare mai citazioni o date.
- Titoli dei paragrafi parlanti, senza emoji. Poco grassetto: solo nomi e concetti chiave.
- Evita i tic da IA: "in un mondo in cui", "è importante notare", "immergiamoci",
  "affascinante viaggio", triadi di aggettivi, frasi finali che riassumono il paragrafo.
- Spiega ogni termine difficile in mezza frase. Frasi di lunghezza variabile, qualche battuta.
- Suggerisci 2-3 immagini di pubblico dominio (opere d'arte, foto storiche, mappe) con
  autore, titolo, data e museo, scritte come ![didascalia che spiega cosa guardare](URL)
  se conosci l'URL di Wikimedia Commons, altrimenti come [IMMAGINE: descrizione].

Rispondi SOLO con il file Markdown, in questo formato:

---
id: <id>
settimana: <numero>
giorno: <1-7>
area: <filosofia | storia-italia | letteratura | mitologia | arte | geopolitica | psicologia | scienza-economia | dialettica | ripasso>
titolo: <titolo>
---

# <titolo>

## In breve
(4-5 frasi: il succo e perché vale la pena)

## <Titolo della scena d'apertura>
(…poi 5-8 sezioni con titoli parlanti…)

## Perché ci riguarda ancora
## Collegamenti
(in prosa: 2-3 collegamenti con altre lezioni del calendario)
## Da usare in conversazione
(3 frasi in corsivo, ognuna preceduta dalla situazione in cui usarla)
## Flashcard
- Domanda? :: Risposta breve
(6-8 righe, esattamente in questo formato, con " :: " tra domanda e risposta)
## Esercizio
(cosa raccontare a voce in 2 minuti e con quale percorso; il sabato un esercizio pratico da registrare)
## Per approfondire
(1-2 consigli reali: autore e titolo di un video, podcast o libro in italiano)
```

Dopo aver salvato il file, controlla le immagini: sostituisci ogni `[IMMAGINE: …]` con un'immagine trovata su commons.wikimedia.org (usa il link "Original file" o una miniatura da 1280 px) oppure cancellalo. Il riepilogo visivo in SVG è facoltativo quando generi le lezioni senza Claude Code.

**Per le parole del giorno** chiedi: "Proponi 7 parole italiane poco comuni ma utili in una conversazione colta, diverse da queste: <elenco delle parole già in dati/parole.json>. Per ciascuna scrivi un oggetto JSON con i campi id (sSSgG, da <primo id> a <ultimo id>), parola, accento (con l'accento tonico segnato), tipo, significato, etimologia (verificata), esempio, curiosita, sinonimi. Usa le virgolette « » dentro i testi." Poi aggiungi gli oggetti in fondo alla lista di `dati/parole.json`.

**Per il quiz della domenica** chiedi invece: "Scrivi 15 domande sulle lezioni di questa settimana (<titoli>) e 5 domande di collegamento o di ripasso delle settimane precedenti. Le domande devono richiamare le storie raccontate, non solo le definizioni. Metti la risposta nascosta tra `||` e `||` (es. `||Talete||`). Usa la stessa intestazione, titoli senza emoji, e chiudi con 'La sfida della domenica' e una breve 'Riflessione'."
