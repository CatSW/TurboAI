# Benchmark M6: Baseline monolitica (`d7394ed`) vs Flusso multi-ruolo (`1.5.2-alpha`) su ContextBundler

- **Task**: `ZebraVerde-6.17`
- **Target applicativo**: `Tools/ContextBundler/` (`.NET 10`, `PublishAot=True`, suite `ContextBundler.Tests`; nessun upgrade `.NET 11`)
- **Baseline Git**: commit `d7394ed` (TurboAI `1.2.1`)
- **Confronto attuale**: commit `4dc8411` (`1.5.2-alpha`, pre-snellimento) vs post-snellimento `6.17`

## 1. Baseline monolitica `d7394ed` (TurboAI `1.2.1`)

Recuperata in sola lettura tramite `git ls-tree -r -l d7394ed` e `git show d7394ed:<path>`:

- `.turbo-ai/docs/skill-uso-tools.md`: **assente** dal tree Git di `d7394ed` (file locale generato da `switch-skill.py` a partire dai file sotto `.turbo-ai/docs/tool-skillsets/`, richiesto da `startup-llm-session.py` v2.1).
- `.turbo-ai/docs/tool-skillsets/skill-tools-use-channels-b_en.md`: **12.067 B**
- `.turbo-ai/docs/tool-skillsets/skill-tools-use-channels-c_en.md`: **13.452 B**
- `.turbo-ai/docs/tool-skillsets/skill-tools-use-channels-a-b_en.md`: **13.761 B**
- Micro-skill associata: `.turbo-ai/docs/tool-skillsets/gemini-micro-skill-markdown-encapsulation.md` (**805 B**, già incorporata in `channels-c_en.md` §13).
- Manifest `startup-llm-session.py` v2.1 in `d7394ed`:
  - `SOLUTION_GOVERNANCE.md` (`1.988 B` in `d7394ed`) + `info_git.txt` + `info_Changelog.md` + `info_next_task.md` + `.turbo-ai/docs/skill-uso-tools.md` (`12.067–13.761 B`).
  - Inoltre la sezione `At startup` della baseline imponeva di leggere l'intero piano attivo (`52.602 B` in `d7394ed` per `.ai-context/PianiCompletati/Piano-Multi-Task.md`; oggi `.ai-context/Piano-Multi-Task.md` pesa **281.382 B**).
  - Nessun isolamento per ruoli, nessuna `EXPERT_KB.md`, nessun plug-in `documenter:*`, nessun `task_gate` / `TAI-DIAGNOSTICS` / `PROPAGATE TO`.

## 2. Configurazione multi-ruolo `1.5.2-alpha` (`4dc8411`) e impatto degli snellimenti `6.17`

In `1.5.2-alpha`, `startup-llm-session.py` v2.8 carica `info_skill_turbo-core.md` + il solo ruolo attivo (`info_skill_<role>.md`) + eventuale plug-in `documenter:<plug-in>` (oppure `info_documenter_plugins.md`), inietta `##### Ereditato dai task chiusi` e `TAI-DIAGNOSTICS`, ed **esclude il piano attivo** (`281.382 B`) per tutti i ruoli operativi (`plan-executor`, `documenter`, `prepare-expert-system`, `expert-system`, `bug-hunter-killer`).

Metadati fissi misurati sullo startup bundle corrente (`4dc8411`, esclusi `Extra Startup Files`):
- `SOLUTION_GOVERNANCE.md` (`1.338 B`) + `info_git.txt` (`496 B`) + `info_Changelog.md` (`6.763 B`) + `info_next_task.md` (`2.858 B`) = **11.455 B**.

### 2.1 Peso in byte delle sole skill caricate allo startup (misura deterministica)

Confronto diretto rispetto alla baseline monolitica `d7394ed` (`B = 12.067 B`, `C = 13.452 B`, `AB = 13.761 B`), includendo l'espansione reale di `AB/turbo-core.md` (`B` senza frontmatter + intestazione/§12 `AB` = `+1.658 B` oltre `B`):

| Canale | Configurazione (`turbo-core` + ruolo/plug-in) | `d7394ed` (B) | `1.5.2-alpha` pre (B) | Delta vs base | `1.5.2-alpha` post-6.17 (B) | Delta vs base | Risparmio 6.17 |
|---|---|---:|---:|---:|---:|---:|---:|
| B | `plan-executor` | 12.067 | 20.368 | +68,8% | 17.160 | +42,2% | -3.208 B |
| B | `documenter` (solo indice) | 12.067 | 13.715 | +13,7% | 9.951 | -17,5% | -3.764 B |
| B | `documenter:architecture` | 12.067 | 15.320 | +27,0% | 11.556 | -4,2% | -3.764 B |
| B | `documenter:file-flows` | 12.067 | 15.423 | +27,8% | 11.659 | -3,4% | -3.764 B |
| B | `documenter:security` | 12.067 | 15.421 | +27,8% | 11.657 | -3,4% | -3.764 B |
| B | `documenter:database` | 12.067 | 15.846 | +31,3% | 12.082 | +0,1% | -3.764 B |
| B | `documenter:bug-hunter-killer` | 12.067 | 16.022 | +32,8% | 12.258 | +1,6% | -3.764 B |
| B | `documenter:functional-specs` | 12.067 | 16.608 | +37,6% | 12.844 | +6,4% | -3.764 B |
| B | `documenter:technical-specs` | 12.067 | 16.741 | +38,7% | 12.977 | +7,5% | -3.764 B |
| B | `prepare-expert-system` | 12.067 | 13.929 | +15,4% | 10.422 | -13,6% | -3.507 B |
| B | `expert-system` | 12.067 | 12.322 | +2,1% | 9.054 | -25,0% | -3.268 B |
| B | `bug-hunter-killer` | 12.067 | 13.946 | +15,6% | 10.738 | -11,0% | -3.208 B |
| B | `plan-definer` (+piano) | 12.067 | 14.467 | +19,9% | 11.259 | -6,7% | -3.208 B |
| B | `plan-updater` (+piano) | 12.067 | 17.324 | +43,6% | 14.116 | +17,0% | -3.208 B |
| C | `plan-executor` | 13.452 | 26.773 | +99,0% | 20.628 | +53,3% | -6.145 B |
| C | `documenter` (solo indice) | 13.452 | 20.120 | +49,6% | 13.419 | -0,2% | -6.701 B |
| C | `documenter:architecture` | 13.452 | 21.725 | +61,5% | 15.024 | +11,7% | -6.701 B |
| C | `documenter:file-flows` | 13.452 | 21.828 | +62,3% | 15.127 | +12,5% | -6.701 B |
| C | `documenter:security` | 13.452 | 21.826 | +62,3% | 15.125 | +12,4% | -6.701 B |
| C | `documenter:database` | 13.452 | 22.251 | +65,4% | 15.550 | +15,6% | -6.701 B |
| C | `documenter:bug-hunter-killer` | 13.452 | 22.427 | +66,7% | 15.726 | +16,9% | -6.701 B |
| C | `documenter:functional-specs` | 13.452 | 23.013 | +71,1% | 16.312 | +21,3% | -6.701 B |
| C | `documenter:technical-specs` | 13.452 | 23.146 | +72,1% | 16.445 | +22,2% | -6.701 B |
| C | `prepare-expert-system` | 13.452 | 20.334 | +51,2% | 13.890 | +3,3% | -6.444 B |
| C | `expert-system` | 13.452 | 18.727 | +39,2% | 12.522 | -6,9% | -6.205 B |
| C | `bug-hunter-killer` | 13.452 | 20.351 | +51,3% | 14.206 | +5,6% | -6.145 B |
| C | `plan-definer` (+piano) | 13.452 | 20.872 | +55,2% | 14.727 | +9,5% | -6.145 B |
| C | `plan-updater` (+piano) | 13.452 | 23.729 | +76,4% | 17.584 | +30,7% | -6.145 B |
| AB | `plan-executor` | 13.761 | 22.027 | +60,1% | 18.818 | +36,7% | -3.209 B |
| AB | `documenter` (solo indice) | 13.761 | 15.374 | +11,7% | 11.609 | -15,6% | -3.765 B |
| AB | `documenter:file-flows` | 13.761 | 17.082 | +24,1% | 13.317 | -3,2% | -3.765 B |
| AB | `prepare-expert-system` | 13.761 | 15.588 | +13,3% | 12.080 | -12,2% | -3.508 B |
| AB | `expert-system` | 13.761 | 13.981 | +1,6% | 10.712 | -22,2% | -3.269 B |

Nota: per il solo `documenter` senza plug-in, `startup-llm-session.py` aggiunge anche `.ai-context/info_start_session/info_documenter_plugins.md` (~0,7 KB) al manifest di avvio.
Nota sul contesto ricorrente totale: escludendo `.ai-context/Piano-Multi-Task.md` (**281.382 B** attuali; `52.602 B` in `d7394ed`), il flusso `1.5.2-alpha` abbatte il contesto di startup dei ruoli operativi fino a **-277 KB** rispetto alla lettura del piano completo.

## 3. Set replicabile di task di prova su `ContextBundler` (`.NET 10`) e 4 metriche

Set standardizzato su `Tools/ContextBundler/` (comando di verifica: `dotnet run --project ContextBundler.Tests`):

| ID | Ruolo `1.5.2-alpha` | Task di riferimento su `ContextBundler` | Criterio di chiusura |
|---|---|---|---|
| `CB-T1` | `plan-executor` | Fix/estensione delimitata su `ContextBundler` + test xUnit (equivalente `6.6.1`/`6.6.2`) | Build AOT/test verdi, 0 regressioni Golden/PathContainment, chiusura `advance` |
| `CB-T2` | `prepare-expert-system` | Creazione/allineamento `Tools/ContextBundler/.ai-context/EXPERT_KB.md` (<180 righe, equivalente `6.6`) | Tutte le 5 sezioni obbligatorie, tag `[IMPLEMENTATO]`/`[PIANIFICATO]`, puntatori verificati |
| `CB-T3` | `documenter:<plug-in>` | Documento tecnico o specifica (`03-Flussi-File`, `04-Sicurezza`, `Specifiche/01\|02`, equivalente `6.11`–`6.15`) | Struttura `Documentation/`, indice allineato, zero riferimenti AI, `doc-notes` spostate in `processed/` |
| `CB-T4` | `expert-system` | Q&A architetturale/sicurezza su `ContextBundler` partendo da `EXPERT_KB.md` (equivalente `6.7`) | Risposta con file/simboli verificati e 0 dump completi del repository |

### 3.1 Tabella delle 4 metriche concordate

Le misure deterministiche in byte sono esatte e riproducibili; le metriche empiriche di sessione non sono simulate e riportano sia l'evidenza oggettiva da Git (`6.6`–`6.15` su `ContextBundler`) sia i campi dedicati alla raccolta in sessione con l'utente:

| Task prova | Metrica | Baseline `d7394ed` (`1.2.1`) | `1.5.2-alpha` (osservato repo / utente) |
|---|---|---|---|
| `CB-T1` (`plan-executor`) | Consegna al primo tentativo (%) | *Da registrare con l'utente (nessun run `d7394ed` comparativo in repo)* | Osservato Git (`6.6.1`, `6.6.2`): 2/2 task chiusi con 1 commit ciascuno (`eb1a632`, `fbc4483`); *% primo prompt da confermare con l'utente* |
| `CB-T1` (`plan-executor`) | Prompt per chiudere il task | *Da registrare con l'utente* | *Da registrare con l'utente* |
| `CB-T1` (`plan-executor`) | Byte bundle/skill ricorrenti (solo skill + meta fissi `11.455 B`) | B: `23.522 B` / C: `24.907 B` (+piano `52.602 B` se letto) | Pre-6.17 -> B: `31.823 B` / C: `38.228 B`; Post-6.17 -> B: `28.615 B` / C: `32.083 B` (piano escluso: `-281.382 B`) |
| `CB-T1` (`plan-executor`) | Interventi manuali richiesti | *Da registrare con l'utente* | *Da registrare con l'utente* (watcher `FromC-` + `advance` automatizzati) |
| `CB-T2` (`prepare-expert-system`) | Consegna al primo tentativo (%) | *N/A (ruolo assente in `d7394ed`)* | Osservato Git (`6.6`): 2 commit (`fb72d54`, `12c46d9`) per deviazione `plan-updater` (`6.6.1`/`6.6.2`); *% prompt da confermare con l'utente* |
| `CB-T2` (`prepare-expert-system`) | Prompt per chiudere / Interventi manuali | *N/A (ruolo assente in `d7394ed`)* | *Da registrare con l'utente* |
| `CB-T2` (`prepare-expert-system`) | Byte bundle/skill ricorrenti (skill + meta fissi) | B: `23.522 B` / C: `24.907 B` | Pre-6.17 -> B: `25.384 B` / C: `31.789 B`; Post-6.17 -> B: `21.877 B` / C: `25.345 B` |
| `CB-T3` (`documenter:<plug-in>`) | Consegna al primo tentativo (%) | *Da registrare con l'utente* | Osservato Git (`6.11`–`6.15`): 5/5 task chiusi con 1 commit ciascuno (`a388e51`..`b2639e4`); *% primo prompt da confermare con l'utente* |
| `CB-T3` (`documenter:<plug-in>`) | Prompt per chiudere / Interventi manuali | *Da registrare con l'utente* | *Da registrare con l'utente* |
| `CB-T3` (`documenter:<plug-in>`) | Byte bundle/skill ricorrenti (skill + meta fissi, range plug-in) | B: `23.522 B` / C: `24.907 B` | Pre-6.17 -> B: `26.775–28.196 B` / C: `33.180–34.601 B`; Post-6.17 -> B: `23.011–24.432 B` / C: `26.479–27.900 B` |
| `CB-T4` (`expert-system`) | Consegna al primo tentativo (%) / Prompt / Interventi manuali | *N/A (ruolo assente in `d7394ed`)* | Osservato Git (`6.7`): 1 commit (`dbbbacd`); *prompt/interventi manuali da confermare con l'utente* |
| `CB-T4` (`expert-system`) | Byte bundle/skill ricorrenti (skill + meta fissi) | B: `23.522 B` / C: `24.907 B` | Pre-6.17 -> B: `23.777 B` / C: `30.182 B`; Post-6.17 -> B: `20.510 B` / C: `23.977 B` |

## 4. Snellimenti applicati alle skill (`6.17`)

I dati pre-snellimento hanno mostrato che il sovraccarico in byte rispetto a `d7394ed` si concentrava in `C/turbo-core.md` (`17.561 B`, di cui `6.016 B` nella sola §6 con duplicazioni tra intro, §6.2, §6.4, §6.6 e §11) e `B/turbo-core.md` (`11.156 B`):

1. `.turbo-ai/skills/C/turbo-core.md` (`2.4.1` -> `2.4.2`): **`17.561 B` -> `11.416 B` (`-6.145 B`, `-35,0%`)**. Rimossa la duplicazione dello snippet `output_path` tra intro/§6.2/§6.4, compattate le checklist ridondanti tra §6.6 e §11 e snellita la prosa di §0–§5 e §8–§12 preservando invariati numerazione `§6.1`–`§6.7`, marker AI Studio (`# filename: FromC-...`, `filename: context-request-...`), `BundleFormatVersion 3` e regola fence a 10 backtick.
2. `.turbo-ai/skills/B/turbo-core.md` (`3.1.1` -> `3.1.2`): **`11.156 B` -> `7.948 B` (`-3.208 B`, `-28,8%`)**. Unificata la regola link/allegati (`Delivering generated files` vs §2/§3.1) e sintetizzata la sequenza interna dell'orchestratore in §6, preservando esattamente la numerazione `§1`–`§11` richiesta da `AB/turbo-core.md` (`<include path="B/turbo-core.md" />` + `## 12`).
3. `.turbo-ai/skills/default/documenter.md` (`1.3.0` -> `1.3.1`): **`2.559 B` -> `2.003 B` (`-556 B`, `-21,7%`)**. Compattato il testo mantenendo tutti i vincoli non negoziabili, il ciclo `doc-notes` e tutti i percorsi verificati da `test_startup_skills.py`.
4. `.turbo-ai/skills/default/prepare-expert-system.md` (`1.3.1` -> `1.3.2`): **`2.773 B` -> `2.474 B` (`-299 B`, `-10,8%`)**. Snellita la formulazione di §1–§5 preservando le 5 sezioni obbligatorie, il limite di 180 righe e le regole `.NET` multi-progetto.
5. `.turbo-ai/skills/default/expert-system.md` (`1.3.0` -> `1.3.1`): **`1.166 B` -> `1.106 B` (`-60 B`, `-5,1%`)**. Rifinitura lessicale minima su ruolo già compatto.

Nota operativa per il passo successivo: `plan-executor.md` (`9.212 B`, fuori scope di `6.17`) resta la voce singola più pesante nei task esecutivi (`+42,2%` B / `+53,3%` C vs baseline `d7394ed` per le sole skill).

## 5. Criteri di confronto pronti per M7

Per ogni nuovo ciclo o ottimizzazione M7 (inclusa eventuale riduzione di `plan-executor.md` o aggiornamento di `ContextBundler` / workflow):
1. **Confronto a parità di task**: usare il set `CB-T1`..`CB-T4` su `ContextBundler` (`.NET 10`) o task equivalenti, misurando tutte e 4 le metriche concordate senza mescolare dati deterministici ed empirici.
2. **Soglia byte ricorrenti**: `core + ruolo` <= baseline `d7394ed` per ruoli frequenti (`documenter`, `prepare-expert-system`, `expert-system`, `bug-hunter-killer`) e riduzione progressiva di `plan-executor` mantenendo `Piano-Multi-Task.md` fuori dallo startup bundle operativo.
3. **Gate di qualità**: nessuna regressione su `ToolsTests/UnitTests/StartupSkills/test_startup_skills.py` e sull'intera suite `ToolsTests/`, né sui contratti di canale (`Allega ToLlm`, `Allega context-out`, `FromC-` / AI Studio marker, `AB` include).
4. **Riproducibilità**: eseguire lo script di misura Python sui file reali in `.turbo-ai/skills/`, `.turbo-ai/aux-skills/` e `git show d7394ed:...` prima e dopo ogni modifica alle skill.
