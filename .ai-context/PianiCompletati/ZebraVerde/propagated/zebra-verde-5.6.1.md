tid: 5.6.1
plan: zebra-verde
## TO 5.16
- La voce di 5.6.1 sotto `## [Unreleased]` del changelog di TurboAI (propagazione automatica dei valori tra task, TDM 1.5) e la voce sui percorsi espliciti `.turbo-ai/artifacts/tai-state.py` e `.turbo-ai/artifacts/extract-next-task.py` nelle skill dei canali `B`, `AB`, `C` e `default` confluiscono nella sezione `## [1.6.0]`.
- Il TDM passa da 1.4 a 1.5: l'azione 1 di 5.16 ("Il TDM resta 1.4 salvo che il documento indichi altro") va letta come TDM 1.5. Descrizione in `.turbo-ai/docs/TurboAI.md` §7.1.6, decisioni in `.ai-context/spec/tdm-1.5-propagazione.md`.
- `TDM-version` nel front matter di `TurboAI.md` è la versione del metodo: 1.5 dopo 5.6.1 (si incrementa solo per modifiche funzionali del metodo).
