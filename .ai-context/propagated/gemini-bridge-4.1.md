tid: 4.1
## TO 4.2, 4.3, 4.4
- Modulo `.turbo-ai/artifacts/provider_api.py` (v1.1):
- Redazione letterale (solo segreti noti, per contenuti/messaggi/bundle/anteprima MitM): `redact_secrets(text: str, secrets: Iterable[str] = ()) -> str`
- Redazione a pattern (segreti letterali + pattern `x-goog-api-key`, `Authorization`, `Bearer`, `?key=`/`&key=`, per log/errori/eccezioni/output script): `redact_patterns(text: str, secrets: Iterable[str] = ()) -> str`
- Wrapper retrocompatibile (delega a `redact_patterns`, invariata per plugin/test esistenti): `redact(text: str, secrets: Iterable[str] = ()) -> str`