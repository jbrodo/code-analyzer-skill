# code-analyzer-skill

Skill per agenti LLM che analizzano codice in **qualsiasi linguaggio**: trovano difetti, fanno root cause analysis, propongono e implementano correzioni, verificano l'applicazione delle best practice e validano code smell, architectural smell, security issue e security hotspot.

Le skill seguono il formato aperto **Agent Skills** (una cartella con `SKILL.md` + risorse), quindi funzionano con Claude Code, Claude.ai / Claude API e con gli altri agenti che leggono `SKILL.md`. I testi delle skill sono in inglese, perché è la lingua in cui gli agenti le attivano e le seguono in modo più affidabile; i report possono essere chiesti in italiano.

## Le skill

| Skill | Quando si attiva | Cosa produce |
|---|---|---|
| [`code-analysis`](skills/code-analysis/SKILL.md) | "analizza / revisiona questo codice, file, PR, repo" | Report di finding con severità, confidenza, evidenza, fix proposto e verifica |
| [`root-cause-analysis`](skills/root-cause-analysis/SKILL.md) | "perché fallisce?", stack trace, test flaky, regressioni, incidenti | Catena causale trigger → difetto → causa radice, evidenze, fix, prevenzione |
| [`fix-implementation`](skills/fix-implementation/SKILL.md) | "correggi / sistema / proponi come implementare" | Test che riproduce il bug, diff minimo e idiomatico, verifica, analisi d'impatto |
| [`best-practices-audit`](skills/best-practices-audit/SKILL.md) | "segue le best practice?", valutazione qualità/maturità | Scorecard per 9 categorie con evidenze e piano di miglioramento prioritizzato |
| [`smell-and-security-check`](skills/smell-and-security-check/SKILL.md) | "valida code smell / architectural smell", "ci sono vulnerabilità o security hotspot?", quality gate su PR | Esito del quality gate (FAIL / PASS WITH CONDITIONS / PASS) con code smell, architectural smell, security issue (CWE, OWASP Top 10 2021 e 2025) e hotspot revisionati (safe / to-fix / to-review) |
| [`tech-debt-refactoring`](skills/tech-debt-refactoring/SKILL.md) | "quanto debito tecnico abbiamo?", "cosa rifattorizzo per primo?", piano di refactoring, modernizzazione di codice legacy | Inventario del debito con interesse e costo stimati da evidenze (churn × complessità, difetti), priorità per quadranti e piano a fasi con passi di refactoring sicuri, test di caratterizzazione e criteri di uscita misurabili |
| [`performance-analysis`](skills/performance-analysis/SKILL.md) | "è lento", "ottimizza", query lente, timeout, troppa CPU o memoria, regressioni di performance | Colli di bottiglia con evidenze (profilo, piano di esecuzione, numero di query), modifiche e misure prima → dopo sullo stesso carico, con mediana, p95 e intervallo di confidenza |
| [`secrets-and-config-check`](skills/secrets-and-config-check/SKILL.md) | "ci sono chiavi o password nel codice?", "controlla le configurazioni", Dockerfile, Kubernetes, Terraform, CI, prima di rendere pubblico un repo | Segreti con valore mascherato e piano rotazione → rimozione → prevenzione, configurazioni insicure con ambiente effettivo e CWE, esito del gate |

Le skill si richiamano tra loro: l'analisi passa i finding a `fix-implementation`, la RCA cerca i "fratelli" del bug con `code-analysis`, l'audit consegna i difetti trovati alle altre due, il check di smell e sicurezza passa le vulnerabilità confermate a `fix-implementation`.

## Copertura dei linguaggi

Guide dedicate (toolchain, bug pattern ad alto segnale, insidie di sicurezza, checklist best practice, fix idiomatici, testing):

Python · JavaScript/TypeScript · Java · Kotlin · C# / .NET · Go · Rust · C/C++ · PHP · Ruby · Swift · SQL · Shell

Per **qualsiasi altro linguaggio** (Scala, Dart, Elixir, Haskell, COBOL, ABAP, Solidity, Terraform, PowerShell…) c'è [`generic.md`](shared/languages/generic.md): classi di difetti universali, come trovare la toolchain del progetto e come restare accurati in un linguaggio meno noto.

Lo script [`detect_stack.py`](shared/scripts/detect_stack.py) (solo libreria standard Python, sola lettura) rileva linguaggi, manifest, tool già configurati, test e CI, e suggerisce i comandi da eseguire, così l'agente legge solo le guide che servono.

## Code smell, architectural smell e sicurezza

`smell-and-security-check` tiene separate quattro famiglie, perché chiedono prove e azioni diverse:

- **Code smell** (da rifattorizzare): funzioni lunghe e complesse, God class, duplicazioni, parametri lunghi, feature envy, stato globale… con soglie predefinite e il costo concreto di ogni smell.
- **Architectural smell** (da ristrutturare): dipendenze cicliche, violazioni dei layer, hub e god component, dipendenze instabili, astrazioni che perdono dettagli.
- **Security issue** (da correggere): vulnerabilità sfruttabili con sorgente → percorso → sink, trigger concreto, CWE e categoria OWASP Top 10 sia nell'edizione 2021 sia nella 2025.
- **Security hotspot** (da revisionare): codice sensibile (crypto, random, cookie, CORS, regex, deserializzazione, esecuzione di processi, permessi, log…) che riceve sempre uno stato `safe`, `to-fix`, `to-review` o `accepted`.

Il report si chiude con un **quality gate** (quello del progetto se esiste, altrimenti uno predefinito) e funziona sia sull'intero repository sia solo sul codice nuovo di una PR. Lo script [`dependency_graph.py`](skills/smell-and-security-check/scripts/dependency_graph.py) (solo libreria standard, sola lettura) costruisce il grafo delle dipendenze interne per 11 linguaggi e riporta cicli, fan-in/fan-out, instabilità, hub e, con `--layers`, le violazioni dei layer; `--fail-on-cycles` lo rende utilizzabile in CI.

## Debito tecnico e refactoring

`tech-debt-refactoring` tratta il debito come un costo con **interesse** (quanto costa oggi a ogni modifica) e **capitale** (lo sforzo per eliminarlo), e accetta solo voci con evidenze. Copre otto categorie (codice, design e architettura, test, dipendenze e piattaforma, build e CI, documentazione, operatività, dati e schema), assegna a ogni voce un punteggio di priorità e un quadrante (subito, da pianificare, opportunistico, accettato) e produce un piano a fasi: quick win, prossimi sprint, interventi strutturali. Ogni passo di refactoring ha prima la sua rete di sicurezza (test esistenti o di caratterizzazione), è piccolo e non cambia il comportamento; per i cambi grandi la skill usa strangler fig, branch by abstraction, expand-contract e metodo Mikado. Lo script [`debt_hotspots.py`](skills/tech-debt-refactoring/scripts/debt_hotspots.py) (solo libreria standard, sola lettura) ordina i file per churn × complessità da `git log` e conta TODO/FIXME, soppressioni dei linter e deprecazioni.

## Segreti e configurazioni

`secrets-and-config-check` cerca due famiglie di problemi:

- **Segreti** (`SC`): chiavi API, password, token, chiavi private, connection string con credenziali, segreti dei framework, nel codice, nei file di configurazione, nei Dockerfile, nei manifest Kubernetes e Terraform, nei workflow di CI e, su richiesta, nella history git. Ogni candidato viene classificato come segreto reale o come placeholder, valore di esempio, identificatore pubblico o fixture di test. Il valore non viene mai stampato per intero (primi 4 caratteri e lunghezza) e la correzione segue sempre l'ordine rotazione → rimozione → decisione sulla history → prevenzione.
- **Configurazioni insicure** (`IC`): debug attivo, credenziali di default, verifica TLS disattivata, CORS e cookie permissivi, endpoint di amministrazione esposti, container privilegiati, bucket pubblici, regole di rete aperte, IAM con wildcard, workflow di CI a rischio (`pull_request_target`, input non fidato in `run:`). Per ognuna la skill stabilisce in quale ambiente ha effetto, perché un `DEBUG=True` nel profilo di sviluppo non è un problema.

Lo script [`scan_secrets.py`](skills/secrets-and-config-check/scripts/scan_secrets.py) (solo libreria standard, sola lettura, nessuna chiamata ai provider) trova formati noti, assegnazioni a nomi da segreto, stringhe ad alta entropia e impostazioni insicure; `--history` scansiona tutti i commit, `--fail-on-findings` lo rende utilizzabile in CI, il commento `scan-secrets: allow` sopprime un falso positivo già revisionato.

## Struttura del repository

```
skills/                    # le skill, ognuna autosufficiente e installabile da sola
  <skill>/SKILL.md
  <skill>/references/      # riferimenti specifici + copie dei file condivisi
  <skill>/scripts/detect_stack.py
shared/                    # sorgente unica dei file comuni (guide linguaggi, rubrica, formato report, script)
scripts/
  sync_shared.py           # copia shared/ dentro ogni skill (--check in CI)
  validate_skills.py       # valida front matter e riferimenti di ogni SKILL.md
  package_skills.py        # crea dist/<skill>.zip per l'upload
evals/cases/               # programmi con bug seminati + finding attesi
.claude-plugin/            # manifest plugin e marketplace per Claude Code
```

**Si modifica sempre `shared/`**, poi `python3 scripts/sync_shared.py`: ogni skill deve contenere i propri file perché viene installata come cartella singola.

## Installazione

### Con `npx skills add` (qualsiasi agente)

Il repository è compatibile con la CLI [`skills`](https://github.com/vercel-labs/skills), che installa le skill per Claude Code, Codex, Cursor, OpenCode e molti altri agenti. Serve solo Node.js.

```bash
# vedere le skill disponibili senza installare
npx skills add https://github.com/jbrodo/code-analyzer-skill --list

# installare una sola skill
npx skills add https://github.com/jbrodo/code-analyzer-skill --skill code-analysis

# solo la validazione di smell e sicurezza
npx skills add jbrodo/code-analyzer-skill --skill smell-and-security-check

# solo il piano di riduzione del debito tecnico e refactoring
npx skills add jbrodo/code-analyzer-skill --skill tech-debt-refactoring

# solo l'analisi delle performance (colli di bottiglia e query lente)
npx skills add jbrodo/code-analyzer-skill --skill performance-analysis

# solo segreti e configurazioni insicure
npx skills add jbrodo/code-analyzer-skill --skill secrets-and-config-check

# installarne alcune
npx skills add jbrodo/code-analyzer-skill --skill code-analysis --skill root-cause-analysis

# installarle tutte
npx skills add jbrodo/code-analyzer-skill --all
```

Opzioni utili:
- `-a claude-code` (o `-a codex`, `-a cursor`, …) sceglie l'agente; senza, la CLI chiede.
- `-g` installa per l'utente invece che nel progetto corrente.
- `-y` salta le conferme (utile negli script e in CI).
- `jbrodo/code-analyzer-skill@<tag>` installa una versione precisa.

Esempio non interattivo per Claude Code, solo nel progetto corrente:
```bash
npx skills add jbrodo/code-analyzer-skill --skill code-analysis -a claude-code -y
```

Ogni skill si installa da sola con tutte le sue guide e il suo script: non serve installare le altre. Per aggiornare: `npx skills update`.

| Nome per `--skill` | Cosa fa |
|---|---|
| `code-analysis` | Analisi del codice e report dei difetti |
| `root-cause-analysis` | Root cause analysis da un sintomo |
| `fix-implementation` | Implementazione di correzioni testate |
| `best-practices-audit` | Verifica delle best practice con scorecard |
| `smell-and-security-check` | Validazione di code smell, architectural smell, security issue e hotspot con quality gate |
| `tech-debt-refactoring` | Piano di riduzione del debito tecnico con priorità e refactoring incrementale |
| `performance-analysis` | Colli di bottiglia e query lente, con misure prima e dopo |
| `secrets-and-config-check` | Segreti nel codice e nella history, configurazioni insicure, con gate |

### Claude Code (plugin)
```
/plugin marketplace add jbrodo/code-analyzer-skill
/plugin install code-analyzer@code-analyzer-skill
```

### Copia manuale
Copiare le cartelle di `skills/` in `~/.claude/skills/` (personali), in `.claude/skills/` del progetto, o dove l'agente cerca le skill (per molti `.agents/skills/`).

### Claude.ai
`python3 scripts/package_skills.py`, poi caricare i file `dist/*.zip` in Impostazioni → Capabilities → Skills.

## Uso

Esempi di richieste:
- "Analizza `src/payments/` e dimmi i problemi più gravi."
- "Questo test fallisce a intermittenza in CI: trova la causa." (incollare l'output)
- "Correggi F1 e F3 del report."
- "Il modulo `billing` segue le best practice Go? Dammi una scorecard."
- "Valida questa PR per code smell, architectural smell, vulnerabilità e security hotspot."
- "L'endpoint `/reports` è lento: trova il collo di bottiglia e misura prima e dopo la correzione."
- "Questa query ci mette 4 secondi: ecco l'`EXPLAIN ANALYZE`, cosa manca?"
- "Ci sono dipendenze cicliche o violazioni dei layer `api → service → domain` in `src/`?"
- "Dove si concentra il debito tecnico di questo repository? Dammi un piano di riduzione con priorità per il 20% di due sprint."
- "Esegui il passo 1 del piano per TD1, senza cambiare il comportamento."
- "Prima di rendere pubblico il repo, controlla che non ci siano chiavi o password, anche nella history."

## Sviluppo

```bash
python3 scripts/sync_shared.py        # dopo ogni modifica in shared/
python3 scripts/validate_skills.py    # controlli che girano anche in CI
```

Per verificare la qualità dopo una modifica, eseguire le skill sui casi di [`evals/`](evals/README.md) e confrontare con `expected.md` (recall, precisione, calibrazione della severità).

Per aggiungere un linguaggio: creare `shared/languages/<id>.md` con le stesse sezioni delle altre guide, aggiungerlo a `shared/languages/README.md` e alle tabelle `EXTENSIONS`/`COMMANDS` di `detect_stack.py`, poi sincronizzare.
