# TDM_ToDo — Bozza capitolo: costo-token di piani e skill

Bozza di lavoro, non un capitolo finito. Punti da valutare/integrare nel documento TDM che riceverò in sessione dedicata.

## 1. Il problema

- Free tier (Claude/Grok) bloccano dopo poche richieste se il contesto per turno è grande. Ogni artefatto che viene ricaricato ad ogni sessione (skill, governance, piano) è "zavorra" pagata ad ogni roundtrip, non solo alla lettura iniziale.
- Distinzione da rendere esplicita: contesto **ricorrente** (skill, governance — caricati ad ogni sessione) vs contesto **occasionale** (context-request mirate — caricate solo quando servono). Solo il primo va tenuto sotto stretto controllo dimensionale; il secondo può essere più ampio perché è puntuale.
- Sintomo concreto osservato: un piano di ~1000 righe non è più leggibile/modificabile dall'LLM senza costo proibitivo — lo spostamento di un singolo marker `<next_task>` non è più un'operazione a basso costo.

## 2. Principi emersi (da formalizzare)

- **Le skill istruiscono, non spiegano.** Solo operatività: come lavorare con l'utente, come usare i tool TurboAI. Niente prosa, motivazioni, esempi ridondanti — quelli vivono nella documentazione TDM per l'utente umano, non nel contesto ricorrente per l'LLM.
- **La governance è sintetica per costruzione, non per disciplina occasionale.** Contiene identità/configurazione stabile della solution, non stato di avanzamento — quello si deduce da fonti già economiche da leggere (`git log`, `next_task` estratto dal piano).
- **Il piano è di proprietà dell'utente.** L'LLM non lo legge né lo modifica mai direttamente in una sessione operativa — solo `info_next_task.md` (l'estratto del task corrente) entra nel contesto. Le modifiche strutturali al piano (spostare il marker, aggiungere/chiudere milestone) restano un'operazione umana, o di un tool dedicato che fa un'edit mirata senza mai far transitare l'intero file nel contesto LLM.
- **Principio guida generale di TurboAI** ("massimo risultato con minimo sforzo") si applica anche al design degli artefatti stessi, non solo al codice prodotto.

## 3. Possibili sezioni per il documento TDM

- Un capitolo/sotto-capitolo dedicato: "Disciplina token: perché piani e skill grandi rompono il metodo sui canali a risorse limitate" — spiega il sintomo, il principio, le contromisure adottate (skill concise, governance sintetica, piano fuori dal contesto ricorrente).
- Possibile checklist di revisione periodica per skill/governance: dimensione, presenza di prosa non operativa, presenza accidentale di stato di piano.
- Riferimento incrociato al nuovo sistema di test di verifica interpretazione skill (in preparazione) come strumento per misurare oggettivamente se una skill compattata resta comprensibile, non solo se resta piccola.

## 4. Aperto

- Se/come normare la dimensione massima "di fatto" per skill e governance (soglia indicativa in token o KB, da tarare sui canali free tier reali).
- Se il futuro tool di editing automatico del piano (spostamento marker, chiusura milestone) debba vivere in `.catsw-utility/artifacts/` come gli altri script operativi o altrove.
