tid: 7.12
## Cosa cambia
Downloads risolta in un solo modulo; unbundler blocca drive letter, `:` e fuga via symlink/junction, validando tutto prima di scrivere.
## Per chi
both
## File e comandi toccati
downloads_path.py (nuovo), from-llm-watcher.py 1.8, process-from-llm.py 1.12, process-zip-and-scripts 1.9, unbundler.py 1.2, Readme.md, 00-Indice. Riavviare il watcher.
## Decisioni e motivo
Helper condiviso: la stessa funzione era duplicata e il watcher divergeva. Incluso process-from-llm (terzo anello della catena).
## Documenti da aggiornare
Architettura/sicurezza di .turbo-ai/artifacts (assenti).
