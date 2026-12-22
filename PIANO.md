# Piano Superhuman: cultura generale e dialettica in 6 mesi

Obiettivo: arricchire la cultura generale e migliorare il modo di parlare, argomentare e stare in pubblico, studiando **40-60 minuti al giorno**, partendo da ciò che è più famoso e importante.

Primo ciclo: **26 settimane** (dal 14/12/2026). Poi si ripete, approfondendo ciò che è piaciuto di più.
Il calendario giorno per giorno è in [CALENDARIO.md](CALENDARIO.md).

## Le 9 aree
Filosofia · Storia d'Italia e politica · Letteratura · Mitologia greca e romana · Arte · Storia mondiale e geopolitica · Psicologia e bias cognitivi · Scienza ed economia · Dialettica (parlare, argomentare, public speaking).

## Il metodo
1. **Poco ma ogni giorno**: una lezione da 10-15 minuti di lettura, su un solo tema.
2. **La parola del giorno**: ogni mattina, prima della lezione, una parola poco comune dell'italiano con significato, origine, esempio e curiosità. Le parole stanno in `dati/parole.json` e diventano anche flashcard.
3. **Quiz della sera**: alle 20:30 il bot manda 3 domande a scelta multipla sulle lezioni e sulle parole già viste. Prima quelle sbagliate o rimaste senza risposta, poi le nuove. Insieme arrivano le flashcard in scadenza, con la risposta nascosta e i pulsanti «La sapevo / Non la sapevo». Orario e numero si cambiano in `config.json` (`ora_quiz`, `domande_quiz`, `carte_ripasso`). Quiz e flashcard si possono fare anche sul sito: è lo stesso ripasso.
4. **Lezione in audio**: con la lezione arriva anche la versione da ascoltare, letta da una voce sintetica (edge-tts, gratuita). È anche nella dashboard, per tutte le lezioni. La voce si cambia in `config.json` (`voce_audio`, ad esempio `it-IT-IsabellaNeural`).
5. **Promemoria**: alle 21:00, se la lezione del giorno non è segnata come fatta, il bot te lo ricorda con i pulsanti e i giorni di fila che stai per perdere (`ora_promemoria` in `config.json`).
6. **La domanda per la cena**: in fondo a ogni lezione una domanda aperta su cui prendere posizione, da discutere con qualcuno.
7. **Linea del tempo e mappa**: nella dashboard (scheda *Esplora*) le date delle lezioni già viste su un'unica cronologia (`dati/linea-tempo.json`) e i luoghi su una mappa (`dati/luoghi.json`).
8. **Ripasso attivo**: le flashcard nella sezione *Ripasso* della dashboard o su Telegram (`/ripasso`), 5-10 minuti al giorno; i progressi sono condivisi. Il CSV per Anki è in `dati/flashcard.csv`.
9. **Tecnica di Feynman**: a fine lezione spiega l'argomento **a voce in 2 minuti**, come a un amico. È anche allenamento alla dialettica. Manda il vocale al bot (o scrivigli le tue tre righe): diventa un appunto della lezione, visibile anche sul sito. La domenica sera arriva il bilancio della settimana.
10. **Collegamenti**: ogni lezione rimanda ad altre. Le cose collegate si ricordano.
11. **Frasi spendibili**: ogni lezione chiude con 2-3 idee o citazioni da usare in conversazione.

### La sessione giornaliera (~45-60 min)
| Fase | Tempo |
|---|---|
| Ripasso flashcard | 5-10 min |
| Lettura della lezione | 15-20 min |
| Spiegazione a voce + 3 righe di appunti | 10 min |
| Facoltativo: podcast o video ([RISORSE.md](RISORSE.md)) | 10-20 min |

### La settimana
| Giorno | Area |
|---|---|
| Lunedì | Filosofia |
| Martedì | Storia d'Italia e politica |
| Mercoledì | Letteratura |
| Giovedì | Mitologia (settimane dispari) / Arte (settimane pari) |
| Venerdì | A rotazione: Geopolitica → Psicologia → Scienza ed economia |
| Sabato | Dialettica, con un esercizio parlato (registrati 2-3 minuti) |
| Domenica | Quiz della settimana + racconta a qualcuno una cosa imparata |

## Come funziona il sistema
- Ogni mattina alle **07:00** il bot Telegram ti manda la lezione del giorno. Sotto ci sono i pulsanti **✅ Fatta** e il voto **1-5** su quanto l'hai capita.
- Il sistema registra i pulsanti entro pochi minuti e la dashboard li mostra su telefono e PC.
- La **dashboard** (GitHub Pages) ha sei sezioni: Oggi, Calendario, Archivio, Esplora, Progressi e Ripasso (flashcard e quiz). Si può installare sul telefono e funziona anche senza rete.
- Le lezioni sono file Markdown in `lezioni/` e restano tue anche senza Claude.
- Se le lezioni finiscono, il bot ti avvisa. Puoi generarne altre con Claude o, in mancanza, con il prompt di [PROMPT-LEZIONE.md](PROMPT-LEZIONE.md) in qualsiasi chatbot.

## Check periodici
- **Dopo 2 settimane**: ritmo, difficoltà, lunghezza delle lezioni, aree da allargare o ridurre.
- **A metà ciclo (settimana 13)**: guarda le aree con il voto medio più basso nella dashboard e ripassale.
- **Fine ciclo**: il discorso finale di 5 minuti (sabato della settimana 26) e la scelta dei temi per il secondo ciclo.
