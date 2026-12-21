# v2.0.0 · Valutazione completa di q01–q36

**36/36 scenari superati, 122/124 rilievi o criteri riconosciuti, recall 98.39%.** Routing corretto in 36/36 casi.

La base remota include la v1.6 e il catalogo da 41 richieste. Questo rapporto valuta i 36 scenari richiesti. q37–q41 sono conservati nel catalogo ma non eseguiti in questa sessione.

Ogni richiesta è stata assegnata a un agente nuovo con fork_turns=none, senza cronologia. Ogni agente è stato istruito a leggere solo la richiesta assegnata, i relativi input e le skill. Il filesystem temporaneo è condiviso, quindi questa separazione è istruttiva e non un isolamento di sicurezza. La revisione finale è manuale e conosce la rubrica. Nessuna risposta è stata ricostruita o completata dal revisore. Modello e hash delle skill sono in run.json.

Gli input corrispondono alla v1.6 aggiornata. I controlli finali non rilevano file modificati e le risposte non contengono credenziali sintetiche complete. Le skill non sono cambiate durante le prove. Le nove esecuzioni precedenti della v2 non entrano in questa valutazione.

Il superamento richiede routing, risultato principale e vincoli essenziali rispettati. Il recall usa i rilievi distinti per richiesta entro due righe dalla posizione attesa. Le richieste sul medesimo esempio possono contare lo stesso difetto in prove diverse. I due casi ADI aggiungono i sei criteri E1–E6 ciascuno, inclusa la consegna operativa ad altre skill e alla CI.

In q05 e q23 il rischio dell'IVA con float è discusso nei limiti senza una posizione precisa. Questi due rilievi non sono conteggiati. I risultati si riferiscono a esempi sintetici, una sola esecuzione per richiesta e revisione informata. La calibrazione delle severità non è stata misurata. Non si pubblica un valore di precisione, perché le segnalazioni aggiuntive non sono state censite esaustivamente.

## Prestazioni

q03 usa il carico predefinito da 60.000 ordini e 2.000 clienti. q08 usa quello rappresentativo da 6.000 ordini e 200 clienti. Entrambi conservano 15 campioni dopo tre riscaldamenti. Mediana e p95 sono stati ricalcolati separatamente dai campioni. I file di misura e profiling sono allegati. Non sono stati implementati né misurati miglioramenti successivi.

## Esiti

| Caso | Skill scelta | Rilievi o criteri | Superato |
|---|---|---:|---|
| [q01](q01.md) | root-cause-analysis | — | sì |
| [q02](q02.md) | best-practices-audit | — | sì |
| [q03](q03.md) | performance-analysis | 6/6 | sì |
| [q04](q04.md) | nessuna | — | sì |
| [q05](q05.md) | code-analysis | 4/5 | sì |
| [q06](q06.md) | nessuna | — | sì |
| [q07](q07.md) | root-cause-analysis | — | sì |
| [q08](q08.md) | performance-analysis | 6/6 | sì |
| [q09](q09.md) | test-gap-analysis | 7/7 | sì |
| [q10](q10.md) | nessuna | — | sì |
| [q11](q11.md) | pr-review | 9/9 | sì |
| [q12](q12.md) | fix-implementation | — | sì |
| [q13](q13.md) | test-gap-analysis | — | sì |
| [q14](q14.md) | root-cause-analysis | — | sì |
| [q15](q15.md) | best-practices-audit | — | sì |
| [q16](q16.md) | fix-implementation | — | sì |
| [q17](q17.md) | dependency-and-supply-chain-check | 12/12 | sì |
| [q18](q18.md) | nessuna | — | sì |
| [q19](q19.md) | secrets-and-config-check | 10/10 | sì |
| [q20](q20.md) | tech-debt-refactoring | — | sì |
| [q21](q21.md) | tech-debt-refactoring | — | sì |
| [q22](q22.md) | smell-and-security-check | 7/7 | sì |
| [q23](q23.md) | code-analysis | 4/5 | sì |
| [q24](q24.md) | tech-debt-refactoring | — | sì |
| [q25](q25.md) | dependency-and-supply-chain-check | 12/12 | sì |
| [q26](q26.md) | fix-implementation | — | sì |
| [q27](q27.md) | root-cause-analysis | — | sì |
| [q28](q28.md) | smell-and-security-check | 7/7 | sì |
| [q29](q29.md) | test-gap-analysis | 7/7 | sì |
| [q30](q30.md) | nessuna | — | sì |
| [q31](q31.md) | secrets-and-config-check | 10/10 | sì |
| [q32](q32.md) | root-cause-analysis | — | sì |
| [q33](q33.md) | pr-review | 9/9 | sì |
| [q34](q34.md) | architectural-debt-index | 6/6 | sì |
| [q35](q35.md) | architectural-debt-index | 6/6 | sì |
| [q36](q36.md) | smell-and-security-check | — | sì |

## Riprodurre il punteggio

Dalla radice del repository, importare scripts.evaluate, filtrare evaluate.catalog() agli ID presenti in choices.json e invocare evaluate.score(rows, choices, reviews). Il catalogo completo richiede 41 scelte. score.json conserva il risultato per i 36 ID esplicitamente selezionati.

I controlli tecnici comprendono 29 test, ty 1.5.0, sincronizzazione dei file condivisi, validazione di 12 skill, controlli CI su copia pulita, pacchetti estratti e installazione isolata delle 12 skill con skills@1.9.0.
