---
id: s15g5
settimana: 15
giorno: 5
area: scienza-economia
titolo: Come funziona l'intelligenza artificiale
---

# Come funziona l'intelligenza artificiale

## In breve
L'**intelligenza artificiale** è entrata nella vita di tutti in pochissimi anni: risponde alle nostre domande, traduce, scrive testi, riconosce i volti nelle foto, guida auto, aiuta i medici a leggere le radiografie. Ma come funziona davvero? Non c'è un piccolo cervello dentro il computer, né un programmatore che ha scritto tutte le risposte. La maggior parte dei sistemi di oggi **impara dagli esempi**: si chiama **apprendimento automatico**, e il suo strumento principale sono le **reti neurali**, programmi ispirati, molto alla lontana, ai neuroni del cervello. I chatbot come quelli che usiamo ogni giorno sono **modelli linguistici**: hanno letto una quantità enorme di testi, e hanno imparato a prevedere quale parola viene dopo. Oggi vediamo la storia, i principi semplici dietro la tecnologia, e i suoi limiti.

## La mossa 37
Seul, 10 marzo 2016. In una sala di un grande albergo, davanti alle telecamere che trasmettono in diretta per decine di milioni di spettatori, soprattutto in Asia, si gioca la seconda partita di una sfida a **go**, l'antico gioco da tavolo cinese, con pedine bianche e nere su una griglia di diciannove linee per diciannove. Il go è molto più complesso degli scacchi: il numero di posizioni possibili è maggiore del numero di atomi nell'universo. Per decenni si era pensato che nessun computer avrebbe mai battuto un campione umano.

Da una parte del tavolo c'è **Lee Sedol**, sudcoreano, trentatré anni, uno dei più grandi giocatori della storia. Dall'altra c'è un uomo che muove le pedine seguendo le istruzioni di uno schermo: le mosse le decide un programma, **AlphaGo**, sviluppato da una società di ricerca britannica, DeepMind.

Alla trentasettesima mossa, AlphaGo mette una pedina in un punto che nessun giocatore umano avrebbe mai scelto: una mossa sulla quinta linea dal bordo, che secondo secoli di esperienza era un errore. I commentatori pensano a un errore del programma. Lee Sedol si alza, esce dalla sala, e resta fuori quasi un quarto d'ora. Quando torna, la partita è cambiata. Quella mossa, si capirà più tardi, era geniale. AlphaGo vinse la partita, e la sfida per quattro a uno.

Lee Sedol vinse una sola partita, la quarta, con una mossa che i commentatori chiamarono "divina". Tre anni dopo si ritirò dal gioco professionistico, spiegando che l'intelligenza artificiale era un'entità che non poteva essere sconfitta.

La cosa più sorprendente era un'altra. Nessuno aveva insegnato ad AlphaGo quella mossa. Il programma aveva **imparato** a giocare da solo, studiando milioni di partite e giocando milioni di volte contro se stesso.

## Una domanda del 1950
L'idea di macchine intelligenti è antica, ma la sua storia moderna comincia con un matematico inglese, **Alan Turing**. Durante la Seconda guerra mondiale Turing aveva contribuito a decifrare i codici segreti della marina tedesca, la macchina Enigma, a Bletchley Park. Nel 1950 pubblicò un articolo che si apriva con una domanda: *le macchine possono pensare?*

Siccome la domanda era troppo vaga, Turing propose di sostituirla con un gioco, che chiamò **gioco dell'imitazione** e che oggi chiamiamo **test di Turing**. Una persona conversa per iscritto con due interlocutori nascosti, un essere umano e una macchina. Se non riesce a capire quale dei due è la macchina, dobbiamo ammettere che la macchina si comporta in modo intelligente. Turing prevedeva che entro una cinquantina d'anni le macchine ci sarebbero andate vicino.

Nel 1956, in un seminario estivo al Dartmouth College, negli Stati Uniti, un gruppo di scienziati coniò l'espressione **intelligenza artificiale**. Erano ottimisti: pensavano che in una generazione avrebbero costruito macchine capaci di fare tutto ciò che fa un uomo. Ci vollero molto più tempo, e diversi periodi di delusione, che gli esperti chiamano gli **inverni dell'IA**, quando i finanziamenti sparivano perché le promesse non erano state mantenute.

![Alan Turing fotografato nel 1951. Nel 1950 si era chiesto se le macchine possano pensare, e aveva proposto il «gioco dell'imitazione», oggi noto come test di Turing.](https://upload.wikimedia.org/wikipedia/commons/f/f8/Alan_Turing_%281951%29.jpg)

## Regole o esempi?
Per decenni l'intelligenza artificiale cercò di funzionare con le **regole**. Per insegnare a un computer a fare il medico, si intervistavano i medici e si scrivevano migliaia di regole: se il paziente ha la febbre e la tosse e questo e quello, allora probabilmente ha questa malattia. Funzionava in campi limitati, ma si inceppava di fronte alla complessità del mondo reale.

Pensa a come faresti a scrivere le regole per riconoscere un gatto in una foto. Ha due orecchie a punta? Anche i cani a volte. Ha i baffi? Non sempre si vedono. E se è girato, nascosto in parte, al buio, disegnato? Un bambino di tre anni riconosce un gatto in un attimo, ma nessuno sa spiegare con regole precise come fa.

La svolta fu cambiare approccio: invece di dare al computer le regole, gli si danno moltissimi **esempi**, e lo si lascia scoprire da solo le regole. Mostri al programma centomila foto di gatti e centomila di altre cose, ognuna con l'etichetta giusta, e il programma impara a distinguerle. È l'**apprendimento automatico**, in inglese *machine learning*.

## I neuroni artificiali
Lo strumento più potente per imparare dagli esempi sono le **reti neurali artificiali**. Sono ispirate, molto alla lontana, al cervello, in cui miliardi di neuroni sono collegati tra loro e si mandano segnali.

Un neurone artificiale è una cosa semplicissima: riceve dei numeri in entrata, li moltiplica ciascuno per un "peso", che indica quanto quell'informazione è importante, li somma, e se il risultato supera una certa soglia manda un segnale ai neuroni successivi. Da solo non fa quasi niente. Ma se metti insieme milioni o miliardi di neuroni, organizzati in tanti strati uno dopo l'altro, possono imparare cose molto complicate. Quando gli strati sono molti, si parla di **apprendimento profondo**, in inglese *deep learning*.

Come imparano? All'inizio i pesi sono casuali, e la rete sbaglia tutto. Le mostri una foto di gatto, e dice "cane". Allora si calcola di quanto ha sbagliato, e si correggono un pochino tutti i pesi, nella direzione che avrebbe reso la risposta un po' meno sbagliata. Poi si passa all'esempio successivo, e si corregge di nuovo. Milioni di volte. A poco a poco, gli errori diminuiscono.

Gli esperti usano un'immagine: è come scendere da una montagna nella nebbia, senza vedere la valle. A ogni passo, senti con i piedi da che parte il terreno scende, e fai un passo in quella direzione. Alla fine arrivi in basso. Il "basso" è il punto in cui la rete sbaglia il meno possibile.

L'idea delle reti neurali esisteva già alla fine degli anni Cinquanta, ma per decenni non funzionò bene: servivano troppi dati e troppa potenza di calcolo. Intorno al **2012** arrivarono entrambi: internet aveva prodotto miliardi di foto e testi, e i processori grafici, nati per i videogiochi, si rivelarono perfetti per fare i calcoli delle reti neurali. In pochi anni le reti neurali cominciarono a riconoscere le immagini, a capire la voce, a tradurre meglio di qualsiasi programma precedente.

![Schema di una rete neurale artificiale: i neuroni dello strato di ingresso ricevono i dati, quelli degli strati nascosti li elaborano, quelli dello strato di uscita danno la risposta. Ogni linea è una connessione con un suo «peso», che la rete regola imparando dagli esempi.](https://upload.wikimedia.org/wikipedia/commons/b/b2/Artificial_neural_network_colored.svg)

## Prevedere la parola successiva
E i **chatbot**, i programmi con cui si conversa? Sono basati su un tipo particolare di rete neurale: i **grandi modelli linguistici**. Nel 2017 alcuni ricercatori di Google proposero un nuovo tipo di architettura, chiamata *transformer*, molto più capace di capire il rapporto tra le parole di un testo lungo. Da lì sono nati i modelli di oggi.

Il principio di base è sorprendentemente semplice: il modello viene addestrato a **prevedere la parola successiva**. Gli si fa leggere una quantità immensa di testi, libri, articoli, siti, conversazioni, e per ogni frase gli si nasconde la parola che segue, chiedendogli di indovinarla. "Il gatto è salito sul..." La risposta più probabile è "tetto", o "divano", non "frigorifero". Ogni volta che sbaglia, i suoi pesi, che sono centinaia di miliardi, vengono corretti un poco.

Il risultato è che, per prevedere bene la parola successiva in qualsiasi testo, il modello deve aver assorbito, in qualche modo, una quantità enorme di conoscenze sulla lingua e sul mondo: la grammatica, i fatti, il modo in cui si costruisce un ragionamento, lo stile di una lettera o di una poesia. Dopo questo addestramento di base, i modelli vengono ulteriormente "educati", anche con il giudizio di persone che valutano le risposte, perché diventino utili e rispondano in modo appropriato.

Quando gli fai una domanda, il modello genera la risposta una parola alla volta, scegliendo ogni volta una parola probabile dato tutto ciò che viene prima. Non va a cercare la risposta in un archivio: la costruisce.

## Che cosa non sa fare
Proprio per questo, i modelli linguistici hanno un difetto importante: a volte producono risposte che **sembrano** perfette, scritte con sicurezza, e sono **false**. Inventano una citazione, una data, il titolo di un libro che non esiste. Gli esperti chiamano questo fenomeno, con una metafora, **allucinazioni**. Il modello non mente, nel senso umano: genera ciò che è plausibile, e il plausibile non sempre coincide con il vero.

Una confessione utile: anche queste lezioni sono scritte con l'aiuto di un modello linguistico, e proprio per questo ogni data, citazione e aneddoto va controllato, e le leggende vanno indicate come tali. È lo stesso principio di **Hume**, che hai incontrato tre settimane fa: proporzionare la fiducia alle prove.

Ci sono altri limiti e rischi. I modelli imparano dai dati, e se i dati contengono pregiudizi, per esempio sul genere o sull'origine delle persone, il modello li assorbe e li ripete. Possono essere usati per produrre falsi molto convincenti, testi, voci, immagini e video, i cosiddetti ***deepfake***. Addestrarli consuma enormi quantità di energia. Pochissime grandi aziende hanno le risorse per costruirli. E pongono domande enormi sul lavoro: quali mestieri cambieranno, quali spariranno, quali nasceranno.

## Le promesse
Ma ci sono anche promesse straordinarie. Nel 2020 un sistema di intelligenza artificiale di DeepMind, **AlphaFold**, ha risolto un problema su cui i biologi lavoravano da cinquant'anni: prevedere la forma tridimensionale delle **proteine** a partire dalla sequenza dei loro amminoacidi. Ricordi la lezione sul DNA? Le proteine sono le macchine della vita, e la loro forma determina che cosa fanno. Oggi AlphaFold ha previsto la struttura di centinaia di milioni di proteine, aiutando la ricerca di nuovi farmaci e vaccini.

Nel 2024 il premio Nobel per la chimica è andato in parte ai creatori di AlphaFold, e quello per la fisica a due pionieri delle reti neurali, John Hopfield e Geoffrey Hinton. Hinton, uno dei padri del *deep learning*, ha lasciato il suo lavoro a Google nel 2023 per poter parlare liberamente dei rischi della tecnologia che aveva contribuito a creare.

L'intelligenza artificiale sta già aiutando a leggere le mammografie, a prevedere il meteo, a scoprire nuovi materiali, a tradurre lingue rare, a rendere accessibili i testi a chi non vede. Come quasi ogni grande tecnologia, dal fuoco alla stampa all'energia nucleare, può essere usata bene o male. Capire come funziona è il primo passo per decidere come usarla.

## Riepilogo visivo
![L'intelligenza artificiale in un colpo d'occhio: la storia da Turing ai chatbot, come impara una rete neurale, come funziona un modello linguistico, limiti e promesse.](img/s15g5-ia.svg)

## Perché ci riguarda ancora
L'intelligenza artificiale è già dentro le cose che usiamo ogni giorno, spesso senza che ce ne accorgiamo: i suggerimenti di film e canzoni, i filtri antispam, il riconoscimento del volto per sbloccare il telefono, i traduttori, i navigatori, gli assistenti vocali. E sempre più persone la usano per lavorare, studiare, scrivere, programmare.

Per usarla bene serve un atteggiamento che è, in fondo, quello di questo percorso: curiosità e spirito critico insieme. Chiedere, ma verificare. Usarla per imparare più in fretta, non per smettere di pensare. Kant, la settimana scorsa, ti ha ricordato che è comodo avere qualcuno che pensa per noi, ma che *sapere aude*, avere il coraggio di servirsi della propria intelligenza, resta un dovere. Vale anche per l'intelligenza artificiale.

## Collegamenti
Nella settimana 9 hai visto **Einstein** e nella settimana 12 il **DNA**: AlphaFold unisce la potenza di calcolo e la biologia delle proteine. **Cartesio**, nella settimana 9, era convinto che una macchina non avrebbe mai potuto rispondere a tono a tutto ciò che le si dice: il test di Turing è la sua domanda, trecento anni dopo. **Hume** e la sua regola sulle prove sono il miglior antidoto alle allucinazioni. **Turing** lavorò durante la Seconda guerra mondiale, che hai visto nelle **guerre mondiali**. E il **bias di conferma** e le **leve di Cialdini** spiegano perché le informazioni generate dall'IA possono convincerci anche quando sono sbagliate.

## La domanda per la cena
**Che cosa non dovremmo mai lasciar fare a una macchina?**

Oggi l'intelligenza artificiale può scrivere, disegnare, diagnosticare, tradurre, guidare. Ci sono decisioni che dovrebbero restare sempre a un essere umano? Condannare qualcuno in tribunale, scegliere un bersaglio in guerra, decidere chi assumere, insegnare a un bambino, fare compagnia a un anziano? E perché proprio quelle? Prova a chiederlo a tavola: le risposte dicono molto su che cosa consideriamo davvero umano.

## Da usare in conversazione
Per spiegare in una frase come funziona un chatbot: *"In fondo è un sistema addestrato a prevedere la parola successiva, su una quantità enorme di testi. Per questo scrive bene, e a volte inventa."*

Quando qualcuno si fida ciecamente di una risposta generata: *"Attento alle allucinazioni: suona convincente, ma va verificato. Come diceva Hume, la fiducia va proporzionata alle prove."*

Per raccontare la creatività delle macchine: *"La mossa 37 di AlphaGo: nessun umano l'avrebbe mai giocata, e nessuno gliel'aveva insegnata."*

## Flashcard
- Che cosa accadde nella partita a go del 2016 tra Lee Sedol e AlphaGo? :: AlphaGo vinse quattro partite su cinque, con mosse geniali come la 37 della seconda partita, imparate da solo
- Che cos'è il test di Turing? :: Il "gioco dell'imitazione" proposto da Turing nel 1950: se non distinguiamo la macchina da un umano conversando, la macchina si comporta in modo intelligente
- Quando e dove nacque l'espressione "intelligenza artificiale"? :: Nel 1956, a un seminario al Dartmouth College, negli Stati Uniti
- Che differenza c'è tra l'IA a regole e l'apprendimento automatico? :: La prima segue regole scritte dagli umani; il secondo scopre le regole da solo a partire da moltissimi esempi
- Come impara una rete neurale? :: Correggendo un poco i suoi pesi dopo ogni errore, milioni di volte, finché sbaglia il meno possibile
- Su che cosa sono addestrati i grandi modelli linguistici? :: A prevedere la parola successiva in un'enorme quantità di testi
- Che cosa sono le "allucinazioni" dell'IA? :: Risposte plausibili e scritte con sicurezza, ma false, come citazioni o fatti inventati
- Che cosa ha fatto AlphaFold? :: Ha risolto il problema di prevedere la forma delle proteine; nel 2024 i suoi creatori hanno avuto il Nobel per la chimica

## Esercizio
Spiega a voce in due minuti come funziona un chatbot a una persona anziana che non l'ha mai usato. Percorso suggerito: niente cervello nascosto né risposte già scritte; impara dagli esempi come un bambino che sente parlare; è addestrato a indovinare la parola successiva; per questo scrive bene, ma a volte inventa. Chiudi con un consiglio pratico su come usarlo bene.

## Per approfondire
*Vita 3.0* di Max Tegmark (Raffaello Cortina) racconta in modo chiaro le possibilità e i rischi dell'intelligenza artificiale. Il documentario *AlphaGo* (2017), disponibile gratuitamente in rete, racconta la sfida di Seul e la mossa 37 in modo appassionante. E l'articolo originale di Alan Turing del 1950, *Macchine calcolatrici e intelligenza*, è sorprendentemente leggibile e pieno di intuizioni.
