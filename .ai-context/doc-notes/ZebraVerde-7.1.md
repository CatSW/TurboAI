tid: 7.1
## Cosa cambia
Il watcher riconosce anche i download AI Studio `Generated File *.x-python` e li rinomina in `FromC-*.py`.
## Per chi
developer e user (Canale C)
## File e comandi toccati
`.turbo-ai/artifacts/aistudio-rename.py` (1.1), `from-llm-watcher.py` (1.7), `test_aistudio_x_python.py`; rimosso `test-tw-writer.py`
## Decisioni e motivo
Serve il marker come per `.py`; esclusi `.octet-stream` ed euristiche. `test-tw-writer.py` era uno script manuale senza asserzioni per `tw.py`: obsoleto.
## Documenti da aggiornare
Documentazione del Canale C dove cita solo `ai_studio_code*`.
