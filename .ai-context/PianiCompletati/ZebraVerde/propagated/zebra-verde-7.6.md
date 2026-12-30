tid: 7.6
## TO 7.7
- Interventi applicati: git log/status in parallelo con stderr drenato; un solo parse JSON per i .json senza range; con session directive trim finale direttamente su fileBlocks. Pipeline a stadi: non realizzata (NO-GO 7.5 confermato).
- Debito tecnico risolto: possibile blocco di RunGit su stderr non letto (difetto latente, mai riprodotto). Corrispondenza con le voci di 02B-Debito-Tecnico-e-Porting.md non verificata.
- Misure finali net11.0 AOT, media delle mediane P1/P2, prima -> dopo in ms: floor 71,2 -> 48,8; medium 85,7 -> 63,9; medium-b64 87,0 -> 65,2; medium-git 93,8 -> 69,1; large 291,6 -> 265,5; large-b64 304,2 -> 278,0.
- Effetti collaterali: exe 2845696 -> 3108864 byte; picco memoria +0,2/+0,3 MiB. Output identici (bench --reference e casi session directive), test 46/46.
