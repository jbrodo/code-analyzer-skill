# code-analyzer-skill

Skill per agenti LLM che analizzano codice in **qualsiasi linguaggio**: trovano difetti, fanno root cause analysis, propongono e implementano correzioni, e verificano l'applicazione delle best practice.

Le skill seguono il formato aperto **Agent Skills** (una cartella con `SKILL.md` + risorse), quindi funzionano con Claude Code, Claude.ai / Claude API e con gli altri agenti che leggono `SKILL.md`. I testi delle skill sono in inglese, perché è la lingua in cui gli agenti le attivano e le seguono in modo più affidabile; i report possono essere chiesti in italiano.

## Le skill

| Skill | Quando si attiva | Cosa produce |
|---|---|---|
| [`code-analysis`](skills/code-analysis/SKILL.md) | "analizza / revisiona questo codice, file, PR, repo" | Report di finding con severità, confidenza, evidenza, fix proposto e verifica |
| [`root-cause-analysis`](skills/root-cause-analysis/SKILL.md) | "perché fallisce?", stack trace, test flaky, regressioni, incidenti | Catena causale trigger → difetto → causa radice, evidenze, fix, prevenzione |
| [`fix-implementation`](skills/fix-implementation/SKILL.md) | "correggi / sistema / proponi come implementare" | Test che riproduce il bug, diff minimo e idiomatico, verifica, analisi d'impatto |
| [`best-practices-audit`](skills/best-practices-audit/SKILL.md) | "segue le best practice?", valutazione qualità/maturità | Scorecard per 9 categorie con evidenze e piano di miglioramento prioritizzato |

Le skill si richiamano tra loro: l'analisi passa i finding a `fix-implementation`, la RCA cerca i "fratelli" del bug con `code-analysis`, l'audit consegna i difetti trovati alle altre due.

## Copertura dei linguaggi

Guide dedicate (toolchain, bug pattern ad alto segnale, insidie di sicurezza, checklist best practice, fix idiomatici, testing):

Python · JavaScript/TypeScript · Java · Kotlin · C# / .NET · Go · Rust · C/C++ · PHP · Ruby · Swift · SQL · Shell

Per **qualsiasi altro linguaggio** (Scala, Dart, Elixir, Haskell, COBOL, ABAP, Solidity, Terraform, PowerShell…) c'è [`generic.md`](shared/languages/generic.md): classi di difetti universali, come trovare la toolchain del progetto e come restare accurati in un linguaggio meno noto.

Lo script [`detect_stack.py`](shared/scripts/detect_stack.py) (solo libreria standard Python, sola lettura) rileva linguaggi, manifest, tool già configurati, test e CI, e suggerisce i comandi da eseguire, così l'agente legge solo le guide che servono.

## Struttura del repository

```
skills/                    # le 4 skill, ognuna autosufficiente e installabile da sola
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

## Sviluppo

```bash
python3 scripts/sync_shared.py        # dopo ogni modifica in shared/
python3 scripts/validate_skills.py    # controlli che girano anche in CI
```

Per verificare la qualità dopo una modifica, eseguire le skill sui casi di [`evals/`](evals/README.md) e confrontare con `expected.md` (recall, precisione, calibrazione della severità).

Per aggiungere un linguaggio: creare `shared/languages/<id>.md` con le stesse sezioni delle altre guide, aggiungerlo a `shared/languages/README.md` e alle tabelle `EXTENSIONS`/`COMMANDS` di `detect_stack.py`, poi sincronizzare.
