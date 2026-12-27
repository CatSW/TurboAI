tid: 6.6
## TO 6.7, 6.8
- Documento sintetico esclusivo del sistema esperto: Tools/ContextBundler/.ai-context/EXPERT_KB.md
- Gap documentali ContextBundler (Tools/ContextBundler/ContextBundler/Documentation/): architettura, flussi file, sicurezza, specifica del formato bundle (header, attributi, marker di omissione, warning, exit code), env TURBOAI_CONTEXTBUNDLER_OUTPUT_BASE64, TurboAiWorkingRoot, session_directive/appsettings.json; Indice e Guida CLI fermi alla 1.2
- Regola in .turbo-ai/skills/default/prepare-expert-system.md (v1.3.0, §3): con Documentation/ assente, incompleta o stantia, elencare i gap e proporre `.\tais enter-role documenter:<plug-in> --recover prepare-expert-system` o la pianificazione dei task documenter, prima di letture estese del codice; solo se il riuso ripaga il costo token
