# code-analyzer-skill

Skill per agenti LLM che analizzano codice in **qualsiasi linguaggio**: trovano difetti, fanno root cause analysis, propongono e implementano correzioni, verificano l'applicazione delle best practice e validano code smell, architectural smell, security issue e security hotspot, trovano il codice non testato e propongono i test mancanti.

Le skill seguono il formato aperto **Agent Skills** (una cartella con `SKILL.md` + risorse), quindi funzionano con Claude Code, Claude.ai / Claude API e con gli altri agenti che leggono `SKILL.md`. I testi delle skill sono in inglese, perché è la lingua in cui gli agenti le attivano e le seguono in modo più affidabile; i report possono essere chiesti in italiano.

## Le skill

| Skill | Quando si attiva | Cosa produce |
|---|---|---|
| [`code-analysis`](skills/code-analysis/SKILL.md) | "analizza / revisiona questo codice, file, PR, repo" | Report di finding con severità, confidenza, evidenza, fix proposto e verifica |
| [`root-cause-analysis`](skills/root-cause-analysis/SKILL.md) | "perché fallisce?", stack trace, test flaky, regressioni, incidenti | Catena causale trigger → difetto → causa radice, evidenze, fix, prevenzione |
| [`fix-implementation`](skills/fix-implementation/SKILL.md) | "correggi / sistema / proponi come implementare" | Test che riproduce il bug, diff minimo e idiomatico, verifica, analisi d'impatto |
| [`best-practices-audit`](skills/best-practices-audit/SKILL.md) | "segue le best practice?", valutazione qualità/maturità | Scorecard per 9 categorie con evidenze e piano di miglioramento prioritizzato |
| [`dependency-and-supply-chain-check`](skills/dependency-and-supply-chain-check/SKILL.md) | "le dipendenze sono sicure?", audit delle librerie, PR di Dependabot/Renovate, "posso aggiungere questo pacchetto?" | Esito del gate supply chain con vulnerabilità note (raggiungibili o no, upgrade minimo), pacchetti sospetti (typosquatting, dependency confusion, install script), versioni non fissate, lock file, action e immagini non pinnate |
| [`smell-and-security-check`](skills/smell-and-security-check/SKILL.md) | "valida code smell / architectural smell", "ci sono vulnerabilità o security hotspot?", quality gate su PR | Esito del quality gate (FAIL / PASS WITH CONDITIONS / PASS) con code smell, architectural smell, security issue (CWE, OWASP Top 10 2021 e 2025) e hotspot revisionati (safe / to-fix / to-review) |
| [`tech-debt-refactoring`](skills/tech-debt-refactoring/SKILL.md) | "quanto debito tecnico abbiamo?", "cosa rifattorizzo per primo?", piano di refactoring, modernizzazione di codice legacy | Inventario del debito con interesse e costo stimati da evidenze (churn × complessità, difetti), priorità per quadranti e piano a fasi con passi di refactoring sicuri, test di caratterizzazione e criteri di uscita misurabili |
| [`performance-analysis`](skills/performance-analysis/SKILL.md) | "è lento", "ottimizza", query lente, timeout, troppa CPU o memoria, regressioni di performance | Colli di bottiglia con evidenze (profilo, piano di esecuzione, numero di query), modifiche e misure prima → dopo sullo stesso carico, con mediana, p95 e intervallo di confidenza, output identico verificato e ogni numero del report ricondotto a una misura |
| [`test-gap-analysis`](skills/test-gap-analysis/SKILL.md) | "cosa non è testato?", "aggiungi i test mancanti", copertura di una PR, report di coverage | Gap di test ordinati per rischio, test proposti o scritti nello stile del progetto, copertura prima/dopo e verifica che ogni test fallisca se il comportamento si rompe |
| [`pr-review`](skills/pr-review/SKILL.md) | "revisiona questa PR", "è sicuro fare merge?", diff o branch prima del merge | Verdetto di merge (BLOCK / MERGE AFTER CHANGES / MERGE), mappa dei rischi del diff e commenti ancorati alle righe modificate, con domande per l'autore |
| [`secrets-and-config-check`](skills/secrets-and-config-check/SKILL.md) | "ci sono chiavi o password nel codice?", "controlla le configurazioni", Dockerfile, Kubernetes, Terraform, CI, prima di rendere pubblico un repo | Segreti con valore mascherato e piano rotazione → rimozione → prevenzione, configurazioni insicure con ambiente effettivo e CWE, esito del gate |
| [`architectural-debt-index`](skills/architectural-debt-index/SKILL.md) | "quanto debito architetturale abbiamo?", "sta peggiorando dall'ultima release?", confronto tra versioni o progetti, "dove il debito architetturale incontra i problemi trovati?" | Architectural Debt Index (Roveda et al., SEAA 2018) con contributo di ogni smell (severità, PageRank, history), trend rispetto a una versione precedente, punteggio 1–5 con un riferimento e tabella dei moduli che incrocia il debito con i finding delle altre skill |

Le skill si richiamano tra loro: l'analisi passa i finding a `fix-implementation`, la RCA cerca i "fratelli" del bug con `code-analysis`, l'audit consegna i difetti trovati alle altre due, il check di smell e sicurezza passa le vulnerabilità confermate a `fix-implementation`, l'analisi dei test mancanti passa i comportamenti sospetti a `code-analysis` invece di fissarli in un test, l'indice del debito architetturale legge i report di tutte le altre e consegna i moduli più critici a `tech-debt-refactoring`.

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

## Dipendenze e supply chain

`dependency-and-supply-chain-check` guarda ciò che il progetto prende dall'esterno e come lo prende:

- **Vulnerabilità nelle librerie**: usa l'audit nativo di ogni ecosistema (`npm audit`, `pip-audit`, `govulncheck`, `cargo audit`, `composer audit`, `bundle audit`, `dotnet list package --vulnerable`, OWASP Dependency-Check, `osv-scanner`) e per ogni advisory dice se il codice vulnerabile è raggiungibile, se è solo di sviluppo e qual è l'upgrade minimo (anche per le dipendenze transitive, con override/resolutions). Senza rete lo dice, non inventa CVE.
- **Pacchetti sospetti**: typosquatting, dependency confusion, nomi "allucinati" da un LLM, install script, account compromessi, protestware; ogni candidato riceve uno stato `trusted`, `suspicious` o `malicious`.
- **Versioni non fissate e integrità**: lock file presenti e usati in CI, versioni flottanti, dipendenze git senza commit, registry in HTTP, GitHub Actions non pinnate a SHA, immagini senza digest, `curl | sh`, con regole diverse per applicazioni e librerie.

Lo script [`supply_chain_scan.py`](skills/dependency-and-supply-chain-check/scripts/supply_chain_scan.py) (solo libreria standard, sola lettura, offline) legge manifest e lock file di npm, PyPI, Go, Cargo, RubyGems, Composer, Maven, Gradle e NuGet, i workflow GitHub e i Dockerfile, e riporta i rischi con `file:riga`; `--fail-on high` lo rende utilizzabile in CI e `--osv` (opzionale, invia solo nomi e versioni a osv.dev) elenca le vulnerabilità note delle versioni bloccate.

## Debito tecnico e refactoring

`tech-debt-refactoring` tratta il debito come un costo con **interesse** (quanto costa oggi a ogni modifica) e **capitale** (lo sforzo per eliminarlo), e accetta solo voci con evidenze. Copre otto categorie (codice, design e architettura, test, dipendenze e piattaforma, build e CI, documentazione, operatività, dati e schema), assegna a ogni voce un punteggio di priorità e un quadrante (subito, da pianificare, opportunistico, accettato) e produce un piano a fasi: quick win, prossimi sprint, interventi strutturali. Ogni passo di refactoring ha prima la sua rete di sicurezza (test esistenti o di caratterizzazione), è piccolo e non cambia il comportamento; per i cambi grandi la skill usa strangler fig, branch by abstraction, expand-contract e metodo Mikado. Lo script [`debt_hotspots.py`](skills/tech-debt-refactoring/scripts/debt_hotspots.py) (solo libreria standard, sola lettura) ordina i file per churn × complessità da `git log` e conta TODO/FIXME, soppressioni dei linter e deprecazioni.

## Performance e verifica dei numeri

`performance-analysis` sceglie la modalità dalla richiesta: interpreta un piano `EXPLAIN` senza eseguire nulla, profila e raccomanda senza modificare i file, oppure ottimizza e misura prima → dopo. Lo script [`bench_compare.py`](skills/performance-analysis/scripts/bench_compare.py) (solo libreria standard) misura un comando più volte e salva campioni, mediana, p95, tempo CPU, RSS di picco e l'hash dell'output; `compare` calcola speedup, intervallo di confidenza al 95% e test di Mann-Whitney, e con `--require-same-output` fallisce se l'ottimizzazione ha cambiato il risultato.

Dalla v1.5 i numeri del report non vengono più ricopiati a mano: `table` stampa le righe prima/dopo da incollare e `verify` legge il report finito e segnala ogni tempo, rapporto, percentuale o memoria che non corrisponde a nessuna misura salvata o all'output del profiler passato con `--evidence`. In modalità solo profilazione si passa solo la misura iniziale, così ogni numero "dopo" inventato viene segnalato. Le misure stanno in una cartella temporanea fuori dal checkout.

## Test mancanti e copertura

`test-gap-analysis` misura la copertura con il comando del progetto (righe e branch), legge il report, guarda oltre la copertura (codice eseguito ma senza asserzioni, error path, valori limite, integrazioni solo mockate), ordina i gap per rischio e propone i test, oppure li scrive se richiesto. Poi verifica: i test passano in più esecuzioni, la copertura sale sulle righe promesse e ogni test fallisce se si rompe la riga che protegge. Se il comportamento attuale sembra sbagliato non lo fissa in un test ma lo segnala come difetto sospetto.

Lo script [`coverage_gaps.py`](skills/test-gap-analysis/scripts/coverage_gaps.py) (solo libreria standard, sola lettura) legge LCOV, Cobertura, JaCoCo, Clover, Go coverprofile, coverage.py JSON, Istanbul e SimpleCov e riporta righe e branch non coperti per file; `--diff origin/main` calcola la copertura delle sole righe cambiate, `--source` elenca i file mai caricati dai test, `--compare` mostra cosa hanno coperto i nuovi test e `--fail-under` lo rende utilizzabile in CI.

## Revisione delle pull request

`pr-review` guarda **solo quello che la PR cambia** (diff rispetto al merge base) e cerca cosa può rompersi dopo il merge: cambi di comportamento rispetto all'intento dichiarato, contratti rotti (API, schema, eventi, config) cercando i chiamanti fuori dal diff, migrazioni non sicure con deploy a rotazione o rollback, regressioni di sicurezza, retry non idempotenti, test rimossi o indeboliti, dipendenze cambiate. Lo script [`diff_risk.py`](skills/pr-review/scripts/diff_risk.py) (solo libreria standard, sola lettura) legge un diff (`gh pr diff 42 | python3 diff_risk.py -` o `--base origin/main`) e ordina i file per rischio; `--json` e `--fail-on high` lo rendono utilizzabile in CI. I problemi preesistenti non bloccano il merge e vanno in una lista separata.

## Segreti e configurazioni

`secrets-and-config-check` cerca due famiglie di problemi:

- **Segreti** (`SC`): chiavi API, password, token, chiavi private, connection string con credenziali, segreti dei framework, nel codice, nei file di configurazione, nei Dockerfile, nei manifest Kubernetes e Terraform, nei workflow di CI e, su richiesta, nella history git. Ogni candidato viene classificato come segreto reale o come placeholder, valore di esempio, identificatore pubblico o fixture di test. Il valore non viene mai stampato per intero (primi 4 caratteri e lunghezza) e la correzione segue sempre l'ordine rotazione → rimozione → decisione sulla history → prevenzione.
- **Configurazioni insicure** (`IC`): debug attivo, credenziali di default, verifica TLS disattivata, CORS e cookie permissivi, endpoint di amministrazione esposti, container privilegiati, bucket pubblici, regole di rete aperte, IAM con wildcard, workflow di CI a rischio (`pull_request_target`, input non fidato in `run:`). Per ognuna la skill stabilisce in quale ambiente ha effetto, perché un `DEBUG=True` nel profilo di sviluppo non è un problema.

Lo script [`scan_secrets.py`](skills/secrets-and-config-check/scripts/scan_secrets.py) (solo libreria standard, sola lettura, nessuna chiamata ai provider) trova formati noti, assegnazioni a nomi da segreto, stringhe ad alta entropia e impostazioni insicure; `--history` scansiona tutti i commit, `--fail-on-findings` lo rende utilizzabile in CI, il commento `scan-secrets: allow` sopprime un falso positivo già revisionato.

## Indice del debito architetturale

`architectural-debt-index` calcola l'**Architectural Debt Index** descritto in R. Roveda, F. Arcelli Fontana, I. Pigazzini, M. Zanoni, *Towards an Architectural Debt Index*, SEAA 2018 ([BOA Unimib](https://boa.unimib.it/handle/10281/215588), doi:10.1109/SEAA.2018.00073). Le metriche:

| Metrica | Come si calcola |
|---|---|
| **Smell** | Cyclic Dependency (componenti fortemente connesse), Hub-Like Dependency (fan-in e fan-out sopra la mediana e bilanciati), Unstable Dependency (oltre il 30 % delle dipendenze verso moduli meno stabili, I = Ce / (Ca + Ce)); con `--icpd`, Implicit Cross-Package Dependency (file di moduli diversi che cambiano insieme in git senza import tra loro) |
| **Severity score** | quantile della severità grezza nel riferimento: elementi del ciclo × occorrenze minime di un arco (CD), dipendenze totali (HL), dipendenze instabili (UD) |
| **PageRank score** | quantile del PageRank (d = 0,85) del modulo più centrale toccato dallo smell |
| **ASIS** | severity score × PageRank score |
| **History** | 0,5 se lo smell si riduce, 1 se è stabile o nuovo, 2 se cresce rispetto alla versione precedente (`--previous-rev` o `--previous`) |
| **w, W** | vertici del sottografo dello smell; vertici toccati da almeno uno smell |
| **ADI** | Σ ASIS × w × History / W |
| **Punteggio 1–5** | quintile dell'ADI in una distribuzione di riferimento costruita con `--build-reference` (servono almeno 5 progetti) |

Con `--findings` lo script [`adi.py`](skills/architectural-debt-index/scripts/adi.py) (solo libreria standard, sola lettura) legge i report Markdown delle altre skill e il JSON dei loro script (`scan_secrets.py`, `supply_chain_scan.py`, `diff_risk.py`, `debt_hotspots.py`, `coverage_gaps.py`), associa ogni finding al suo modulo e segnala come **hotspot** i moduli che hanno debito architetturale e almeno un finding `critical` o `high`. I finding non cambiano l'indice, tranne un `AS` di `smell-and-security-check` marcato come falso positivo, che toglie lo smell. `--fail-on-increase` e `--fail-above` lo rendono utilizzabile in CI. Le differenze rispetto al paper (grafo a livello di modulo per 11 linguaggi, quantili calcolati sul progetto se manca un riferimento, PageRank scalato per N, un ciclo per componente) sono elencate in [`adi-method.md`](skills/architectural-debt-index/references/adi-method.md).

## Struttura del repository

```
skills/                    # le skill, ognuna autosufficiente e installabile da sola
  <skill>/SKILL.md
  <skill>/references/      # riferimenti specifici + copie dei file condivisi
  <skill>/scripts/detect_stack.py
shared/                    # sorgente unica dei file comuni (guide linguaggi, rubrica, formato report, script;
                           # dependency_graph.py va solo in smell-and-security-check e architectural-debt-index)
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

# solo il controllo di dipendenze e supply chain
npx skills add jbrodo/code-analyzer-skill --skill dependency-and-supply-chain-check

# solo la validazione di smell e sicurezza
npx skills add jbrodo/code-analyzer-skill --skill smell-and-security-check

# solo il piano di riduzione del debito tecnico e refactoring
npx skills add jbrodo/code-analyzer-skill --skill tech-debt-refactoring

# solo la ricerca dei test mancanti con verifica della copertura
npx skills add jbrodo/code-analyzer-skill --skill test-gap-analysis

# solo l'analisi delle performance (colli di bottiglia e query lente)
npx skills add jbrodo/code-analyzer-skill --skill performance-analysis

# solo la revisione delle pull request
npx skills add jbrodo/code-analyzer-skill --skill pr-review

# solo segreti e configurazioni insicure
npx skills add jbrodo/code-analyzer-skill --skill secrets-and-config-check

# solo l'indice del debito architetturale
npx skills add jbrodo/code-analyzer-skill --skill architectural-debt-index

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
| `dependency-and-supply-chain-check` | Vulnerabilità nelle dipendenze, pacchetti sospetti e versioni non fissate con gate supply chain |
| `smell-and-security-check` | Validazione di code smell, architectural smell, security issue e hotspot con quality gate |
| `tech-debt-refactoring` | Piano di riduzione del debito tecnico con priorità e refactoring incrementale |
| `performance-analysis` | Colli di bottiglia e query lente, con misure prima e dopo |
| `test-gap-analysis` | Test mancanti ordinati per rischio, con verifica della copertura |
| `pr-review` | Revisione del solo diff di una PR con i rischi prima del merge |
| `secrets-and-config-check` | Segreti nel codice e nella history, configurazioni insicure, con gate |
| `architectural-debt-index` | Architectural Debt Index con trend e collegamento ai finding delle altre skill |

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
- "Le dipendenze di questo servizio hanno vulnerabilità note? Ci sono pacchetti sospetti o versioni non fissate?"
- "Questa PR di Dependabot è sicura da unire?"
- "L'endpoint `/reports` è lento: trova il collo di bottiglia e misura prima e dopo la correzione."
- "Questa query ci mette 4 secondi: ecco l'`EXPLAIN ANALYZE`, cosa manca?"
- "Revisiona la PR #42: ci sono rischi a fare merge?"
- "Ci sono dipendenze cicliche o violazioni dei layer `api → service → domain` in `src/`?"
- "Dove si concentra il debito tecnico di questo repository? Dammi un piano di riduzione con priorità per il 20% di due sprint."
- "Esegui il passo 1 del piano per TD1, senza cambiare il comportamento."
- "Cosa non è testato in `src/billing/`? Proponi i test che mancano."
- "Questa PR ha test sufficienti? Calcola la copertura delle righe cambiate rispetto a `main`."
- "Prima di rendere pubblico il repo, controlla che non ci siano chiavi o password, anche nella history."
- "Calcola l'Architectural Debt Index rispetto al tag `v2.3` e incrocialo con i report di sicurezza e dei test mancanti."

## Sviluppo

```bash
python3 scripts/sync_shared.py        # dopo ogni modifica in shared/
python3 scripts/validate_skills.py    # controlli che girano anche in CI
```

Per preparare i 41 scenari senza esporre le risposte attese, usare `python3 scripts/evaluate.py --prepare /tmp/skill-run` con una cartella nuova. La [guida alle valutazioni](evals/README.md) spiega come misurare selezione, precisione, richiamo e calibrazione e confrontare due versioni. I risultati della v1.6 (41/41 scenari superati, 8 dei quali per `architectural-debt-index`, recall 100%, sessioni indipendenti) sono in [`docs/eval-v1.6.md`](docs/eval-v1.6.md); quelli della v1.5 in [`docs/eval-v1.5.md`](docs/eval-v1.5.md).

Dopo il packaging, `python3 scripts/check_distribution.py` verifica gli ZIP estratti. Con `--cli 1.9.0` verifica invece la scoperta e le installazioni isolate tramite npm.

I casi di `evals/` contengono **difetti e configurazioni volutamente insicuri**: non vanno installati, eseguiti né corretti. `evals/cases/node-supply-chain` usa solo nomi sintetici o riferimenti locali per i typosquat, così non dichiara pacchetti malevoli reali e non genera avvisi Dependabot; la CI legge questi file senza mai installarli.

Per aggiungere un linguaggio: creare `shared/languages/<id>.md` con le stesse sezioni delle altre guide, aggiungerlo a `shared/languages/README.md` e alle tabelle `EXTENSIONS`/`COMMANDS` di `detect_stack.py`, poi sincronizzare.

### Typecheck Python

Eseguire `uvx ty@1.5.0 check` dalla radice oppure `ty check` con la versione installata in CI. Il file `ty.toml` include gli script, le skill e i test. I casi di valutazione contengono difetti intenzionali e restano fuori dal typecheck.
