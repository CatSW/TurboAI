# ContextBundler - Profilo dei costi e go/no-go sulla pipeline a stadi

## Verdetto: NO-GO

Sul dataset medium il guadagno massimo raggiungibile è circa 15,3 ms (17,6%).
La soglia richiede almeno 50 ms e almeno il 20% (17,4 ms): mancano entrambe.
Per guadagnare 50 ms, medium dovrebbe scendere a 37 ms, sotto il caso floor (71,8 ms).

## Quote di costo

Fonte: `Confronto-net11.md`, net11.0, media delle mediane P1/P2. Nessuna misura nuova.

| Caso | Totale ms | Floor ms | git, extra con repo ms | Elaborazione file ms |
|---|---:|---:|---:|---:|
| medium | 87,1 | 71,8 (82%) | - | 15,3 (18%) |
| medium-git | 95,7 | 71,8 (75%) | 8,6 (9%) | 15,3 (16%) |
| medium-b64 | 88,4 | 71,8 (81%) | - | 16,6 (19%) |
| large (informativo) | 296,0 | 71,8 (24%) | - | 224,2 (76%) |

Anche su medium-git, contando tutto ciò che supera floor (23,9 ms, 25%), restano meno di 50 ms.

Limite del metodo: floor non è il solo avvio del processo. Include due avvii di `git` che
falliscono (`log` e `status` fuori da un repo). Il costo assoluto di `git` non è misurato;
8,6 ms è solo la differenza tra repo e non repo. Pipeline, pooling e backpressure non
eliminano quegli avvii, quindi il verdetto non cambia.

## Copie in memoria (lettura del codice)

| Passo | Dove | Allocazione |
|---|---|---|
| `ReadAllBytes` | `FileBlockBuilder.Build` | byte[] del file |
| `GetString` | idem | stringa UTF-16 (circa 2x dei byte, per testo quasi ASCII) |
| Solo range: `SplitLines`, `segment`, `builder` | idem | stringhe per riga, poi 2 copie per segmento e `content` |
| `GetBytes(content)` | idem | byte[] usato solo per lunghezza e SHA-256 |
| `fileBlock.Append` + `ToString` | idem | 2 copie del contenuto |
| `fileBlocks.Append` | `BundleGenerator.Generate` | copia nel buffer complessivo |
| `header + fileBlocks.ToString()` | idem | 2 stringhe grandi quanto il bundle |
| Con session directive: `ToString().TrimEnd()` + concatenazione | idem | 3 stringhe grandi |
| Base64: `GetBytes` + `ToBase64String` | idem | byte[] del bundle, poi stringa di circa 4/3 dei caratteri |

Non ispezionati: `EncodingDiagnostics.StripBom`, `JsonValidator`, scrittura finale in `Program.cs`.

Effetto su large (circa 15,6 MiB nominali di input): il picco sopra floor è circa 6x l'input
in testo (111,5 MiB) e circa 10x in Base64 (164,9 MiB). È memoria, non tempo, e su un caso
non realistico.

## Micro-ottimizzazioni sicure (non implementate)

1. `git log` e `git status` in parallelo, mantenendo l'ordine di scrittura nell'header.
   Guadagno non misurato, al massimo circa la durata di una chiamata.
   Insieme va drenato stderr: `RunGit` lo redirige ma non lo legge, quindi con molto output
   su stderr il processo può bloccarsi (difetto latente, dedotto dal codice, non riprodotto).
2. File `.json` senza range: `content` è `fullText`, riusare l'esito del primo parse.
3. Con session directive: rimuovere gli spazi finali direttamente in `fileBlocks` invece di
   `ToString().TrimEnd()`. Riduce solo la memoria.

Vincolo per tutte: output identico (golden test e `bench_contextbundler.py --reference`).
