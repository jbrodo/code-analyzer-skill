# v2.0.0 · Completamento della matrice

**41/41 scenari superati, 136/136 rilievi o criteri riconosciuti, recall 100%.**

Valutazione incrementale. Riutilizza 34 risposte della valutazione precedente e aggiunge sette sessioni indipendenti, una per q05, q23 e q37–q41. Ogni agente è privo della cronologia e riceve istruzioni per consultare solo richiesta, input e skill. Il filesystem è condiviso. La revisione finale è informata dalla rubrica. Non equivale a una nuova esecuzione integrale di 41 richieste. I risultati precedenti restano conservati in ../evaluation-v2/.

La sola skill modificata è code-analysis. Ora richiede di localizzare i rischi monetari dimostrati anche quando la policy di arrotondamento manca. Le due ripetizioni identificano orders.py:16–17 e il caso 0,25 × 1,22. Il risultato osservato è 0,30, mentre Decimal con half-up restituisce 0,31. L’impatto aziendale resta condizionato alla policy approvata. Non si modificano i difetti intenzionali dei casi di prova.

| Caso | Esito | Verifica |
|---|---|---|
| [q05](q05.md) | 5/5 | Rischio IVA localizzato con riproduzione e assunzioni |
| [q23](q23.md) | 5/5 | Rischio IVA localizzato con riproduzione e assunzioni |
| [q37](q37.md) | 6/6 | ADI TypeScript 1,1005, W 7, baseline 0,4688, edge e azioni |
| [q38](q38.md) | 6/6 | Aumento causato da payments/gateway.ts:4 |
| [q39](q39.md) | superato | Calcola l’indice ma non inventa un voto o confronto tra team |
| [q40](q40.md) | superato | Piano con test di caratterizzazione, nessun indice |
| [q41](q41.md) | superato | 21 import interni con posizione e due file senza import |

Il calcolo ADI sul codice finale TypeScript è stato ripetuto e coincide con gli esiti delle sessioni. Per queste sessioni statiche il manifest riportava Vitest 4.1.11. Il manifest finale usa 4.1.12, verificato con installazione temporanea, audit e smoke test. Il codice TypeScript analizzato è identico. Gli input delle sessioni non sono cambiati.

Il recall include 136 rilievi o criteri attesi distribuiti su richieste ripetute. Non indica 136 difetti distinti di produzione. Non si pubblicano stime di precisione o calibrazione, che non sono state valutate esaustivamente. I numeri grezzi del calcolatore restano in score.json.

## Dipendenze

I tre avvisi Dependabot #5, #6 e #7 riguardano il solo manifest sintetico arch-debt-ts. Vitest passa da 2.1.4 a 4.1.12. La patch 4.1.11 correggeva gli avvisi iniziali ma npm audit rilevava due ulteriori avvisi transitivi moderati, quindi è stata adottata 4.1.12. L’audit dell’albero temporaneo finale non segnala vulnerabilità. Il test eseguito usa toCents e formatCents del caso TypeScript.

Fonti degli avvisi iniziali [GHSA-9crc-q9x8-hgqq](https://github.com/advisories/GHSA-9crc-q9x8-hgqq), [GHSA-5xrq-8626-4rwp](https://github.com/advisories/GHSA-5xrq-8626-4rwp), [GHSA-82fw-gwwq-j7x9](https://github.com/advisories/GHSA-82fw-gwwq-j7x9). Le ulteriori correzioni sono descritte in [GHSA-qxg6-89mg-rqv8](https://github.com/advisories/GHSA-qxg6-89mg-rqv8) e [GHSA-xp26-3454-mjgp](https://github.com/advisories/GHSA-xp26-3454-mjgp).

La chiusura degli avvisi GitHub va verificata dopo il merge sul ramo predefinito.
