---
name: lezione-superhuman
description: Scrive o riscrive una lezione del percorso Superhuman (cultura generale, 26 settimane) nello stile approvato dall'utente, con aneddoti verificati, immagini di pubblico dominio e un riepilogo visivo SVG. Usala ogni volta che si genera, riscrive o corregge una lezione in lezioni/settimana-XX/, compreso il quiz della domenica.
---

# Lezione Superhuman

Il modello di riferimento è `lezioni/settimana-01/s01g1-filosofia.md`: rileggilo prima di scrivere. Argomento, area e collegamenti di ogni giorno stanno in `CALENDARIO.md` (generato da `scripts/genera_programma.py`).

## Il lettore
Un adulto curioso, intelligente, non specialista, che legge dal telefono in 15-20 minuti e vuole poi raccontare quello che ha letto a cena o in una riunione. Vuole cultura generale solida e spendibile, non un manuale.

## Lo stile (la cosa più importante)
- **Prosa narrativa da divulgatore**, 2000-2600 parole. Paragrafi veri, non elenchi: gli elenchi puntati solo dove sono davvero una lista (i sette re, i tre elementi della retorica), mai per raccontare.
- **Apri con una scena**, non con una definizione: un personaggio, un luogo, un momento preciso (Talete che cade nel pozzo). Il primo titolo dopo "In breve" è il titolo di quella scena.
- **Aneddoti**: almeno 5-6 per lezione, concreti e memorabili. Devono essere attestati da fonti (antiche o storiche). Se sono leggende o dubbi, dillo con naturalezza ("la tradizione racconta", "probabilmente falso, ma…"). Mai inventare citazioni, date o dettagli.
- **Titoli dei paragrafi parlanti**, senza emoji: "Talete, l'uomo che misurava le piramidi", non "Talete". Le sezioni fisse finali hanno i titoli standard (vedi sotto).
- **Poco grassetto**: solo per i nomi chiave alla prima comparsa e i 3-4 concetti da ricordare. Corsivo per parole straniere, titoli di opere e frasi da usare.
- **Niente tic da IA**: no "in un mondo in cui", "non solo… ma anche" a ripetizione, "è importante notare", "immergiamoci", "affascinante viaggio", trattini lunghi come inciso, triadi di aggettivi, frasi riassuntive a fine paragrafo che ripetono quanto appena detto. Frasi di lunghezza variabile, verbi concreti, qualche battuta.
- **Spiega ogni termine** difficile la prima volta, in mezza frase.
- **Le date** solo quando servono, e quelle importanti ripetute in modo che restino.
- Italiano corretto, registro colloquiale-colto; si dà del tu al lettore solo negli esercizi e nei collegamenti.

## Struttura del file
```
---
id: sSSgG
settimana: N
giorno: G
area: <filosofia | storia-italia | letteratura | mitologia | arte | geopolitica | psicologia | scienza-economia | dialettica | ripasso>
titolo: <titolo dal calendario>
---

# <titolo>

## In breve
(4-5 frasi: il succo e perché vale la pena)

## <Titolo della scena d'apertura>
## <Titoli parlanti del corpo: 5-8 sezioni>
(con 2-4 immagini inserite dove servono)

## Riepilogo visivo
![<didascalia>](img/sSSgG-<nome>.svg)

## Perché ci riguarda ancora
## Collegamenti
(prosa, rimanda a lezioni del calendario con giorno o settimana)
## La domanda per la cena
(una domanda aperta in grassetto su cui prendere posizione, poi in un paragrafo le due posizioni migliori e un invito a scegliere)
## Da usare in conversazione
(3 frasi in corsivo, ognuna preceduta dalla situazione in cui usarla)
## Flashcard
- Domanda? :: Risposta breve
(6-8 righe, formato esatto "- domanda :: risposta", servono a dashboard e Anki)
## Esercizio
(spiegazione a voce di 2 minuti, con il percorso suggerito; il sabato un esercizio pratico da registrare)
## Per approfondire
(1-2 consigli reali: autore e titolo di un video, podcast o libro italiano)
```

## Immagini
- **2-4 immagini vere** di pubblico dominio da Wikimedia Commons: opere d'arte, foto storiche, mappe, reperti. Su ognuna una didascalia che spiega cosa guardare (autore, *titolo*, data, museo + il dettaglio interessante).
- Trova il file con l'API di Commons (`generator=search`, `gsrnamespace=6`, `prop=imageinfo`, `iiurlwidth=1280`) usando **curl** (il Python locale ha certificati SSL scaduti). L'API limita le richieste: una alla volta con qualche secondo di pausa.
- Usa l'URL `https://upload.wikimedia.org/wikipedia/commons/thumb/x/xy/Nome.jpg/1280px-Nome.jpg` (oppure l'originale se è già sotto i 1600 px) e **verifica che risponda 200** con `curl -sI`.
- Sintassi: `![didascalia](url)` su una riga da sola, con una riga vuota prima e dopo.

## Riepilogo visivo (SVG)
- File `lezioni/settimana-XX/img/sSSgG-<nome>.svg`, `viewBox="0 0 1080 1350"` (formato verticale da telefono). Riprendi lo stile di `img/s01g1-presocratici.svg`: sfondo `#fbf7ef`, testo `#1f1b16`, grigio `#6f665a`, titoli in serif (`Georgia, 'DejaVu Serif', serif`), testi piccoli in sans (`'Segoe UI', 'DejaVu Sans', sans-serif`), colori d'accento `#2e5f9a`, `#9a3b1b`, `#2f6f4f`, `#b8860b`.
- Contenuto: una linea del tempo, uno schema o una mappa concettuale che riassume la lezione in un colpo d'occhio. Testo minimo 19 px, niente testo che esce dai riquadri (stima circa 0,5 × font-size px per carattere).
- In CI `scripts/build_site.py` lo converte in PNG con `rsvg-convert`, così arriva anche su Telegram: usa solo SVG semplice (niente filtri, foreignObject o font esterni).

## Il quiz della domenica (giorno 7)
Stesso tono, niente emoji. 15 domande sulla settimana + 5 di collegamento o di ripasso delle settimane precedenti; risposta nascosta tra `||` e `||`. Le domande devono richiamare le storie, non solo le definizioni. Chiudi con "La sfida della domenica" (raccontare un aneddoto a qualcuno) e una breve riflessione.

## La parola del giorno
Ogni giorno ha anche una parola, in `dati/parole.json` (una voce per id `sSSgG`, indipendente dal tema della lezione). Quando generi una nuova settimana di lezioni, aggiungi anche le sue 7 parole.
- Scegli parole poco comuni ma utili in una conversazione colta (icastico, sibillino, iattura), non tecnicismi o arcaismi inservibili. Niente doppioni: controlla quelle già presenti.
- Campi: `id`, `parola`, `accento` (con l'accento tonico segnato: «pleonàstico»), `tipo`, `significato` (una frase), `etimologia` (vera e verificata; se incerta, dillo), `esempio` (una frase d'uso quotidiano, letta anche nell'audio della pronuncia), `frasi` (altre due, in situazioni diverse, con la parola o una sua forma), `curiosita` (un aneddoto o una storia della parola), `sinonimi`.
- Usa le virgolette basse « » dentro i testi, così il JSON resta valido; il corsivo si scrive `*così*`.

## Quiz e linea del tempo
Per ogni lezione (tranne il quiz della domenica) aggiungi anche:
- **4 domande a scelta multipla** in `dati/quiz.json`: `id` (`sSSgG-1`…), `lezione`, `domanda` (max 300 caratteri), `giusta` e tre `sbagliate` (max 100 caratteri ciascuna, plausibili e della stessa lunghezza circa della giusta), `spiegazione` (max 200 caratteri, aggiunge un dettaglio). Le domande richiamano le storie della lezione. Le parole del giorno generano il loro quiz da sole.
- **4-15 eventi** in `dati/linea-tempo.json`: `anno` (negativo per a.C.), `circa` (true se approssimato), `testo` (breve, max 60 caratteri circa), `lezione`. Anche opere d'arte e libri citati, se hanno una data. I miti non datati non vanno in linea del tempo, le loro fonti sì (Esiodo, c. 700 a.C.).
- **3-9 luoghi** in `dati/luoghi.json`: `nome`, `lat`, `lon` (decimali, verificati), `testo` (che cosa è successo lì, max 70 caratteri circa), `lezione`. Città, battaglie, musei dove si trovano le opere citate.
- **4 flashcard essenziali** in `dati/essenziali.json`: per ogni lezione i numeri (1-8) delle carte che entrano da sole nel ripasso. Scegli i concetti e gli eventi da ricordare per anni, non gli aneddoti di contorno; le altre restano facoltative.
- **3-4 domande di collegamento per settimana** in `dati/collegamenti.json`: `id` (`lega-N`, progressivo), `lezioni` ([prima, seconda] in ordine di calendario), `d` (una domanda aperta che si può rispondere solo conoscendo tutte e due, max 200 caratteri) e `r` (la traccia di risposta, max 330). Solo fatti presenti nelle due lezioni. `scripts/test_memoria.py` controlla che ce ne siano almeno due per settimana.
- L'audio si genera da solo dal testo della lezione (`scripts/audio.py`): scrivi le date come «753 a.C.» e non usare abbreviazioni strane.

## Prima di consegnare
1. Rileggi cercando i tic da IA elencati sopra e toglili.
2. Controlla fatti, date e attribuzioni delle citazioni; segnala come leggenda ciò che non è certo.
3. Conta le parole (`wc -w`) e le flashcard; verifica gli URL delle immagini.
4. `python scripts/build_site.py` deve girare senza errori; `python scripts/invia_telegram.py --prova --id <id>` mostra come arriva su Telegram.
