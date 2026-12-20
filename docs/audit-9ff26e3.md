# Audit delle 11 skill e piano di miglioramento

Revisione `9ff26e39a6148ebbb0716fd01254461bd24fbd75` · Python 3.14.4 locale · percorsi relativi alla radice del repository.

**Decisione consigliata** — Usare la suite per assistere le revisioni. Prima di affidarle un blocco automatico del merge, correggere i casi in cui un controllo incompleto si conclude con successo. Il rischio più concreto è che un file nuovo, assente dal report, superi una soglia di copertura del 90%.

## Metodo e limiti

Ho confrontato descrizioni, flussi operativi e criteri di uscita delle 11 skill con riferimenti condivisi, modelli specializzati e casi di valutazione. Ho ispezionato i percorsi rilevanti degli script e provato casi sintetici in directory temporanee. La severità delle osservazioni dipende dall'effetto sulla decisione dell'utente. P1 indica un possibile via libera errato o una diagnosi materialmente sbagliata, P2 una lacuna di affidabilità o di ambito, P3 un miglioramento di manutenzione.

- I 9 passaggi con comandi del job `validate` sono passati su una copia di HEAD. L'ambiente CI indica Python 3.12. Il validatore Codex ha accettato tutte le skill. Gli 11 ZIP sono integri e contengono il rispettivo SKILL.md.
- Questi risultati verificano struttura, sincronizzazione e specifici esempi di funzionamento. Non dimostrano l'accuratezza delle analisi su progetti reali. Nessuna installazione tramite npx, interrogazione di servizi esterni o prova multipiattaforma.
- Le prove sotto distinguono l'output effettivo degli strumenti dai rischi dedotti dalle istruzioni. Il giudizio numerico preliminare non è una misura di accuratezza. Non ci sono dati sufficienti per un voto aggregato.

## Prove riproducibili

Per i comandi usare i file in `skills/<nome>/scripts/` dalla revisione indicata, con percorsi assoluti se si cambia directory. Operare in una directory temporanea separata per ogni prova.

| ID | Preparazione e comando | Risultato osservato e impatto | Origine |
|---|---|---|---|
| A1 · P1 | In Git, committare a.py con una riga, aggiungere all'indice b.py contenente y=1. Creare lcov.info con tre righe `SF:a.py`, `DA:1,1`, `end_of_record`. Eseguire `coverage_gaps.py lcov.info --source . --diff HEAD --fail-under 90 --json`. | b.py figura fra gli assenti. Zero righe misurate, 100%, uscita 0. La soglia passa senza evidenza sulla sola modifica. | test-gap-analysis, coverage_gaps.py righe 449–455, 539–556 |
| A2 · P1 | In una directory vuota fuori da Git eseguire `scan_secrets.py . --history --json --fail-on-findings`. | Uscita 0, cronologia vuota, nessun errore. È impossibile distinguere un controllo fallito da una cronologia pulita. | secrets-and-config-check, scan_secrets.py righe 297–304, 329–330, 353–375 |
| A3 · P1 | Creare tre commit con un file state che contiene di volta in volta good, build-error, bad. Da HEAD avviare `git bisect start HEAD HEAD~2`, poi `git bisect run sh -c '! grep -q build-error state && ! grep -q bad state'`. | Git indica build-error come primo commit difettoso. Il test della regressione non è stato eseguito su quel commit. | root-cause-analysis/references/rca-techniques.md riga 23 |
| A4 · P2 | Passare a `diff_risk.py - --json` il diff riportato sotto. | Un file, two.py, con due aggiunte e due rimozioni. one.py scompare dalla mappa. Il caso riguarda il formato unificato senza intestazioni Git. | pr-review, diff_risk.py righe 84–118 |
| A5 · P2 | In un repository appena inizializzato, senza commit, creare a.py con x=1 ed eseguire `debt_hotspots.py . --json`. | git_history=true e a.py fra i debiti a bassa attività. Lo script tratta una lettura fallita come zero modifiche osservate. | tech-debt-refactoring, debt_hotspots.py righe 113–123, 186–196 |
| A6 · P2 | Confrontare con `bench_compare.py compare before after --fail-on-regression` i campioni 10,11,10,12,11 e 20,21,22,20,21, un numero per riga. Ripetere svuotando after. | La regressione restituisce 1, l'input invalido 2. La condizione della CI accetta entrambi come prova di regressione rilevata. Il benchmark funziona nei due casi. L'errore è nel test CI. | .github/workflows/validate.yml riga 37 |

Diff per A4

```diff
--- a/one.py
+++ b/one.py
@@ -1 +1 @@
-x
+y
--- a/two.py
+++ b/two.py
@@ -1 +1 @@
-x
+y
```

## Valutazione delle istruzioni per skill

I riferimenti di riga rimandano allo SKILL.md di ciascuna skill salvo indicazioni diverse. I rischi di comportamento dell'agente richiedono prove separate.

| Skill | Cosa preservare | Lacuna e modifica proposta |
|---|---|---|
| best-practices-audit | Evidenze per controllo e pesi espliciti | P2 · Riga 30. Una categoria interamente N/A produce 0/0. Escluderla, rinormalizzare i pesi applicabili, dichiarare la copertura della valutazione. Se tutto è N/A, nessun voto. |
| code-analysis | Controllo delle protezioni esistenti prima di segnalare un problema | P2 · Righe 3, 10, 15. La descrizione include PR e diff proprio come pr-review. Riservare il verdetto di merge a pr-review e mantenere qui le diagnosi generali, anche su un diff quando richieste espressamente. |
| dependency-and-supply-chain-check | Separazione tra inventario offline e verifica degli avvisi | P2 · Riga 47 e references/supply-chain-report.md righe 11–15. Il riassunto omette il limite offline e la raggiungibilità ignota per dipendenze runtime ad alto rischio. Usare una sola tabella decisionale e verificarne la precedenza. |
| fix-implementation | Test di regressione prima della modifica e controllo dei casi analoghi | P2 · Righe 8, 18–19, 55. La modalità proposta appare dopo le istruzioni di modifica. Scegliere la modalità all'ingresso e prevedere una diagnosi locale quando root-cause-analysis non è installata. |
| performance-analysis | Misure comparabili e parità funzionale | P2 · Righe 3, 43–45. Anche una richiesta di sola lettura di un piano SQL arriva allo step di implementazione. Separare interpretazione, profilazione e ottimizzazione. A6 riguarda il controllo CI. |
| pr-review | Base comune, distinzione tra difetti preesistenti e introdotti | P2 · A4. Riga 38. Specificare anche come rimuovere il worktree creato per la prova senza interferire con quelli dell'utente. |
| root-cause-analysis | Ipotesi verificabili e ricerca delle ricorrenze | P1 · A3. Quando la compilazione è un prerequisito e fallisce per una causa estranea, usare `build \|\| exit 125` prima del test. Se la compilazione è il sintomo, il suo fallimento conta. Esplicitare l'intervallo residuo in caso di ambiguità. |
| secrets-and-config-check | Valori mascherati e rotazione prioritaria | P1 · A2. Righe 20, 32. L'ambito predefinito dichiarato include tutti i file tracciati, il comando esclude test ed esempi. Rendere esplicita la selezione e riportare esclusioni e controlli incompleti. |
| smell-and-security-check | Separazione tra problema dimostrato e punto da esaminare | P2 · Riga 48 e references/validation-report.md righe 11–13. Un solo nuovo code smell medio non accettato non soddisfa nessuna delle tre righe della tabella, mentre il riassunto prevede condizioni. Definire un esito univoco anche per 1–5 casi. |
| tech-debt-refactoring | Priorità basata sul costo del cambiamento e piano prima dell'esecuzione | P2 · A5. Distinguere storico disponibile senza attività, non disponibile e incompleto. Evidenziare il limite dei cloni superficiali. |
| test-gap-analysis | Distinzione tra comportamento coperto, verificato e sospetto | P1 · A1. Righe 26, 49–55. Separare la proposta dalla verifica tramite mutazione. Usare una copia isolata per le mutazioni e preservare le modifiche locali. Per una PR distinguere il confronto con la base comune dal confronto diretto con il riferimento, oggi usato in coverage_gaps.py righe 366–371. |

## Prova indipendente su python-pricing

Un agente ha ricevuto la skill test-gap-analysis e i sorgenti, test e report del caso, senza accesso a expected.md. Ho confrontato la risposta con gli attesi dopo la prova. Ha riconosciuto i sette comportamenti G1–G7, raggruppati in quattro voci, e i due difetti sospetti sui coupon negativi e malformati. Ha riportato correttamente 21/34 righe e 6/14 rami. Ha inoltre segnalato OFFabc come caso da chiarire. Il confronto è semantico, senza punteggio automatico per posizione o formato.

Un limite concreto della proposta riguarda i coupon rifiutati. Il test usa `pytest.raises(CouponError)` senza verificare il codice del coupon nel messaggio, richiesto dagli attesi. Aggiungere una verifica su `str(exc.value)`. I test proposti non sono stati eseguiti. La prova riguarda una sola skill selezionata esplicitamente e non misura la selezione automatica.

## Piano di miglioramento

Le dimensioni sono stime relative. S indica un intervento circoscritto, M più file e prove correlate, L un nuovo sistema di valutazione. Ogni blocco può essere revisionato separatamente.

1. **Rendere visibili i controlli incompleti · P1 · M.** Aggiungere prima i test A1 e A2. Per A1 distinguere zero righe applicabili da sorgenti mancanti. Con una soglia esplicita e sorgenti modificate prive di dati richiedere un esito incompleto e uscita 2. Per A2 propagare errori di avvio e di terminazione di Git, mantenendo distinti i risultati parziali. Accettazione con casi positivi e negativi, inclusi file solo documentali, cronologia pulita e Git indisponibile. Mantenere invariati i risultati dei tre formati del caso pricing.
2. **Correggere diagnosi e prove CI · P1/P2 · S.** Correggere A3 e richiedere esplicitamente codice 1 in A6. Provare una regressione, un campione stabile e un input invalido. La bisect deve ammettere un intervallo incerto quando un commit non è verificabile.
3. **Correggere i dati delle revisioni · P2 · M.** A4 e A5 con test automatici. Verificare due file distinti con conteggi 1/1, diff Git e unificati, file eliminati, repo senza commit, errore di Git e finestra realmente inattiva. Per il confronto PR aggiungere una storia divergente con modifiche esclusive del ramo base.
4. **Uniformare le decisioni · P2 · M.** Applicare le modifiche della matrice. Rendere esplicita la precedenza del modello specializzato su shared/report-format.md, che a riga 3 impone un formato universale. Modificare le fonti condivise, sincronizzare e validare le copie. Provare con 0, 1, 5 e 6 smell medi, una verifica offline e una categoria N/A. Per ogni input deve esistere un solo esito. Nessuna scrittura nei casi di sola proposta o analisi.
5. **Misurare la qualità degli agenti · P2 · L.** Separare gli attesi dagli input visibili. Ai dieci casi attuali aggiungere scenari dedicati per audit di conformità, diagnosi, correzione e debito tecnico. Per ciascuna skill predisporre almeno una richiesta diretta, una ambigua e un controllo negativo. Confrontare versione iniziale e candidata con lo stesso modello, strumenti e dati. Registrare selezione, richiamo, precisione, severità, esito e modifiche ai file. Riesaminare manualmente le segnalazioni extra prima di considerarle falsi positivi. Pubblicare conteggi e denominatori per skill. Bloccare le regressioni riproducibili sui casi P1 e le scritture fuori ambito.
6. **Rendere ripetibile la distribuzione · P3 · S.** Fissare una versione verificata della CLI in CI e riservare latest a un controllo separato. Aggiungere una prova di integrità degli ZIP e un'esecuzione dal pacchetto estratto. Verificare le 11 installazioni isolate, incluse le istruzioni che rimandano a skill sorelle.

Per iniziare sceglierei i blocchi 1 e 2. Il primo protegge le decisioni di merge, il secondo evita diagnosi errate e impedisce alla CI di scambiare un errore per una prova riuscita.
