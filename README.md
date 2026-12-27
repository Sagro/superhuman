<p align="center"><img src="docs/logo.svg" alt="Superhuman" width="560"></p>

# Superhuman 🏛️

Un percorso di 6 mesi di cultura generale e dialettica, con una lezione al giorno su Telegram e una dashboard web.
Il programma è in [PIANO.md](PIANO.md), il calendario completo in [CALENDARIO.md](CALENDARIO.md).

## Messa in funzione (una volta sola, circa 10 minuti)

### 1. Crea il bot Telegram
1. Su Telegram apri **@BotFather**, scrivi `/newbot`, scegli un nome (es. "Superhuman") e uno username che finisca in `bot`.
2. BotFather ti dà un **token** (tipo `123456:ABC…`). Tienilo segreto.
3. Apri il tuo nuovo bot e scrivigli `ciao`.
4. Per trovare il tuo **chat id**, apri nel browser `https://api.telegram.org/bot<TOKEN>/getUpdates` (sostituisci `<TOKEN>`). Il numero che compare in `"chat":{"id": …}` è il tuo chat id.

### 2. Crea il repository su GitHub
1. Crea un account su github.com (se non ce l'hai) e un nuovo repository **pubblico** chiamato `superhuman`, vuoto.
2. Carica questa cartella (Claude può farlo per te con `git push`).

### 3. Inserisci i segreti
Nel repository: **Settings → Secrets and variables → Actions → New repository secret**:
- `TELEGRAM_TOKEN` = il token del bot
- `TELEGRAM_CHAT_ID` = il tuo chat id

### 4. Attiva la dashboard
**Settings → Pages → Build and deployment → Source: GitHub Actions**.
Poi **Actions → Superhuman → Run workflow**. La dashboard sarà su `https://<tuo-utente>.github.io/superhuman/`.
Scrivi quell'indirizzo in `config.json` alla voce `url_dashboard`: i messaggi Telegram avranno il link alla lezione.

## Come funziona
- Ogni 5 minuti GitHub Actions resta in ascolto per 2 minuti e mezzo: risponde a pulsanti e comandi e, dopo le 07:00 (`config.json`), invia la lezione del giorno una sola volta.
- **Segnare le lezioni dal sito**: in fondo a ogni lezione ci sono i pulsanti del voto. La prima volta il sito chiede di collegare il dispositivo con il token GitHub (lo stesso di cron-job.org, con il permesso Actions in lettura e scrittura); resta salvato solo su quel dispositivo. Sito e Telegram scrivono nello stesso registro dei progressi.
- **Più persone**: ognuno ha un profilo in `config.json` (sezione `utenti`, con la sua `data_inizio` ed eventualmente i suoi orari) e un file di progressi `dati/utenti/<nome>.json`. Il primo profilo è l'amministratore (la chat di `TELEGRAM_CHAT_ID`): riceve gli avvisi tecnici e approva i nuovi iscritti. Per aggiungere qualcuno: crea il profilo in `config.json`, fai scrivere `/start` al bot da quella persona e premi «Abilita come …» nel messaggio che ti arriva. Il suo sito è `…/superhuman/?u=<nome>`. Lo stato del bot condiviso (ultimo messaggio letto, richieste, diagnostica) sta in `dati/bot.json`.
- **Ripasso condiviso**: flashcard (a scatole, 1-4-10-25-60-120 giorni) e quiz sono gli stessi sul sito (sezione Ripasso, schede Flashcard e Quiz) e su Telegram (la sera, oppure con `/ripasso` e `/quiz`). Lo stato sta in `dati/utenti/<nome>.json` (`carte`, `quiz`); le risposte date sul sito arrivano al bot a lotti e lui le conferma in chat. Se fai il quiz sul sito, la sera il bot non lo rimanda.
- **Che cosa esce nel ripasso**: prima le carte scadute, dalla più in ritardo, poi al massimo 8 nuove al giorno (`carte_nuove`). Entrano da sole solo 4 flashcard essenziali per lezione (`dati/essenziali.json`), le parole del giorno e le carte personali; le altre sono facoltative (`/altre`, o il pulsante a fine ripasso sul sito). Nel quiz tornano per prime le domande sbagliate e quelle rimaste senza risposta. Le regole stanno in `scripts/comune.py` e, uguali, in `docs/app.js`.
- **Prima di leggere**: la mattina, prima della lezione, il bot fa due domande da indovinare (le prime due del quiz della lezione); sul sito sono in cima alla lezione. Le risposte non entrano nelle statistiche del quiz.
- **Flashcard personali**: sul sito selezioni una frase della lezione e premi «Crea flashcard»; su Telegram `/carta domanda :: risposta`. Entrano nel ripasso a scatole insieme alle altre (`carte_mie` nei progressi).
- **Tre cose che ricordi**: dalle 18:30 (`ora_richiamo`), almeno tre ore dopo aver segnato una lezione o il giorno dopo, il bot chiede tre cose a memoria; poi mostra i punti chiave e chiede quante erano giuste. Quando vuoi: `/ricordi`, o il pulsante in fondo alla lezione sul sito.
- **Collegamenti**: domande che uniscono due lezioni (`dati/collegamenti.json`). Entrano nel ripasso come flashcard quando arriva la seconda lezione.
- **Verifica ogni 30 giorni**: due domande per area sulle lezioni fatte, una recente e una vecchia; sul sito (Ripasso, scheda Verifica) o su Telegram la sera, dove quel giorno sostituisce quiz e flashcard. Alla fine risultati per area e lezioni da riprendere. `/verifica` la manda subito o mostra l'ultimo risultato.
- **Parole**: la sezione Parole del sito raccoglie tutte le parole del giorno arrivate finora, con pronuncia da ascoltare, significato, origine, frasi e sinonimi; si ripassano nei due versi (dalla parola al significato e viceversa). Su Telegram `/parole` le elenca e `/parola serendipità` apre una scheda. I risultati sono gli stessi del ripasso quotidiano.
- **Lezioni in chat**: ogni lezione comincia con una copertina (striscia del colore dell'area, numero, titolo, pulsante per il sito) che il bot fissa in alto, e finisce con «🏁 Fine della lezione», che rimanda all'inizio e ha di nuovo il pulsante. I capitoli arrivano richiusi e si aprono con un tocco (`capitoli_richiusi` in `config.json`: `false` per averli aperti). Toccando `#lezione`, `#settimana3` o `#filosofia` Telegram elenca gli inizi delle lezioni.
- **Podcast della domenica**: l'audio della lezione della domenica è il ripasso della settimana (riassunti, due domande per lezione con qualche secondo di silenzio per rispondere, parole della settimana), generato da `scripts/audio.py`.
- **Appunti**: scrivi al bot un messaggio qualsiasi o mandagli un vocale e diventa un appunto della lezione di oggi (per un'altra lezione comincia con il codice, es. `s01g3 …`; `/annulla` toglie l'ultimo). Li ritrovi sotto la lezione sul sito, dove puoi anche scriverne di nuovi. Il testo sta in `dati/utenti/<nome>.json`, i vocali in `appunti/voce/` (sul sito convertiti in mp3).
- **Bilancio della domenica** (alle 20:00, `ora_bilancio`): lezioni fatte, voti, quiz, flashcard, appunti, aree da rinforzare e lezioni da riprendere. Gli stessi numeri sono nella pagina Progressi del sito.
- **Avvisi**: il bot ti avverte se cron-job.org smette di avviarlo e, se in `config.json` metti la data di scadenza del token GitHub (`scadenza_token_github`, es. `"2027-12-12"`), 30, 14, 7, 3, 2 e 1 giorni prima.
- **Sito installabile**: dal telefono, *Aggiungi a schermata Home* (Safari: tasto Condividi; Chrome: menu ⋮). Le lezioni già aperte e quelle dei prossimi 7 giorni, con le immagini, si leggono anche senza rete.
- Comandi del bot: `/oggi` (lezione di oggi), `/lezione s01g1` (lezione a scelta), `/parola` (parola del giorno, o `/parola s01g1`), `/quiz` (3 domande di ripasso), `/ripasso` (le flashcard in scadenza), `/altre` (5 flashcard facoltative), `/cerca Machiavelli` (in quali lezioni compare), `/bilancio`, `/appunti` (o `/appunti s01g1`), `/stato` (progressi). Di solito risponde in pochi secondi, al massimo in qualche minuto.
- Le lezioni sono file Markdown in `lezioni/`. Per aggiungerne: generale con Claude o con [PROMPT-LEZIONE.md](PROMPT-LEZIONE.md) e fai push.

## Comandi utili in locale
```
python scripts/build_site.py                    # costruisce la dashboard in _site/
python -m http.server 8000 --directory _site    # la apre su http://localhost:8000
python scripts/test_memoria.py                       # prove di richiamo, collegamenti e verifica
python scripts/test_telegram.py                      # prove dei messaggi delle lezioni
python scripts/invia_telegram.py --prova --id s01g1   # anteprima dei messaggi Telegram
python scripts/genera_programma.py              # rigenera programma e calendario dopo modifiche
```
