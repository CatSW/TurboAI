tid: 5.5
## Cosa cambia
Gate dei download di TAIGUI: la shell cattura i download della chat, li classifica e li instrada. Tetto 25 MB.
## Per chi
both
## File e comandi toccati
TAIGUI.Core: ApprovalPolicy, PendingArtifact, ArtifactFiles. TAIGUI: DownloadInterceptor, DownloadSelfTest. Comando: `--selftest download --downloads <cartella temporanea>`.
## Decisioni e motivo
context-request sempre approvata; ZIP e script chiedono conferma (OneClick) o passano (Autopilot, da 5.13). Mai estrarre né eseguire: solo anteprima dei nomi delle voci ZIP. Host consentiti = allowedHosts del profilo attivo (match esatto); host non consentito o oltre 25 MB = rifiuto; nome non riconosciuto = comportamento predefinito del browser.
## Documenti da aggiornare
Changelog TAIGUI (delta nel messaggio); guida utente TAIGUI sul gate di approvazione.
