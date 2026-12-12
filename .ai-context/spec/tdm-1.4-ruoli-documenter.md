# Decisioni TDM 1.4: ruoli parametrici e documenter (da usare in M3.0 e nei task di M3)

Stato: decisioni di disegno del 2026-12-12; l'implementazione NON esiste ancora. `documenter` non è nei ruoli di `tai-state.py` e non va descritto nel TDM finché non esiste nel codice.

## D7 Ruolo e competenza

- Un ruolo cambia il flusso: chi può toccare il piano, se serve un tid, dove si torna. Pochi ruoli, stabili.
- Una competenza cambia cosa l'LLM sa fare dentro un flusso (documentazione database, flussi dati, manuale utente). Sono molte e crescono: si aggiungono come file, senza toccare il codice.

## D8 Sintassi

- `role` e `role-recover` accettano `<ruolo>` oppure `<ruolo>:<plug-in>`, per ora solo per `documenter`. Esempio: `documenter:database`.
- Senza plug-in, `documenter` materializza anche l'indice dei plug-in e propone all'utente quale usare.

## D9 Plug-in

- Cartella `.turbo-ai/aux-skills/documenters/`, un file `<nome>.md` per plug-in, scoperti dinamicamente.
- Front matter facoltativo; `description:` alimenta l'indice.
- Il ruolo base `documenter` (skill in `skills/default/documenter.md`) porta le regole che nessun plug-in può indebolire: nessun riferimento AI nella documentazione delle solution cliente (TDM §6); il Canale A non scrive in `Documentation/` (TDM §2). Il plug-in aggiunge competenza.

## D10 Task di documentazione

- Un task = un solo plug-in. Database e security sono due task distinti, in sequenza, ciascuno subito dopo la parte che documenta.
- Parti funzionalmente indipendenti della solution = milestone distinte.
- Spetta a plan-definer e plan-updater inserire questi task; il testo del task dichiara `Role: documenter:<plug-in>` e gli `##### Extra Startup Files` con le note D4 dei tid coperti.

## D11 Il documenter ha un tid

- Esegue task del piano come l'executor: `advance` lo deve ammettere. Dopo l'avanzamento il ruolo torna a quello in `role-recover` (da verificare in M3.0 come comportamento esatto).
- Ingresso manuale all'inizio: `enter-role documenter:<plug-in> --recover plan-executor`. L'ingresso automatico dichiarato dal task richiede di modificare l'estrattore: da valutare dopo aver visto se la manualità pesa.

## D12 Elenco dei ruoli

- Oggi: tupla fissa `ROLES` in `tai-state.py`, e opzioni "senza task" duplicate come stringa in `startup-llm-session.py`.
- M3.0 decide se passare alla scoperta dalle skill (front matter `role:` più un flag "serve un tid", con controllo nome file = role). Raccomandazione: scoperta da file; la tupla ha il vantaggio dell'esplicito, ma M3 aggiunge ruoli e il documenter altri.

## D13 Domande aperte per M3.0

- La bozza di M3 non specifica `prepare-expert-system` (oggi stub): M3.0 lo definisce con l'utente.
- Collocazione del documenter: dentro M3, oppure milestone nuova M7 in coda se M3 diventa troppo grande (nessuna rinumerazione delle esistenti).
- `aux-skills.cmd` (bozza M3) elenca i `.md` di `aux-skills`: raccomandazione, solo i file diretti; i plug-in non sono micro-skill da allegare a mano.
