#!/usr/bin/env python3
# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
# Licensed under the MIT License. See LICENSE file in the project root for full license information.
# Version 1.1
"""Tipi condivisi, eccezioni, redazione segreti e retry per i plugin provider del canale G."""
from __future__ import annotations

import re
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from typing import Any, TypeVar

_T = TypeVar("_T")

_REDACTED = "[REDACTED]"

_QUOTED_KEY_VALUE_RE = re.compile(
    r"""(?i)(["'])(x-goog-api-key|authorization)\1(\s*[:=]\s*)(["'])(?!\[REDACTED\]\4)[^\r\n]+?\4"""
)
_UNQUOTED_KEY_QUOTED_VALUE_RE = re.compile(
    r"""(?i)\b(x-goog-api-key|authorization)(\s*[:=]\s*)(["'])(?!\[REDACTED\]\3)[^\r\n]+?\3"""
)
_X_GOOG_API_KEY_RE = re.compile(
    r"""(?i)\b(x-goog-api-key)(\s*[:=]\s*)(?!\[REDACTED\](?:$|[\s,;'"&}\])\r\n]))(?:\[REDACTED\]|[^\s,;'"&}\])\r\n])+"""
)
_AUTHORIZATION_RE = re.compile(
    r"""(?i)\b(authorization)(\s*[:=]\s*)(?!\[REDACTED\](?:$|[\s,;'"&}\])\r\n]))(?:(?:bearer|basic|token)\s+)?(?:\[REDACTED\]|[^\s,;'"&}\])\r\n])+"""
)
_BEARER_RE = re.compile(
    r"""(?i)\b(bearer\s+)(?!\[REDACTED\](?:$|[\s,;'"&}\])\r\n]))(?:\[REDACTED\]|[^\s,;'"&}\])\r\n])+"""
)
_QUERY_KEY_RE = re.compile(
    r"""(?i)([?&]key=)(?!\[REDACTED\](?:$|[&#\s'"\r\n)]))(?:\[REDACTED\]|[^&#\s'"\r\n)])+"""
)

@dataclass
class ProviderRequest:
    """Richiesta normalizzata passata dal bridge al plugin provider.

    Ogni messaggio in ``messages`` e' ``{"role": "user"|"assistant", "content": str}``;
    un messaggio ``assistant`` puo' includere ``provider_steps`` (lista opaca di dict
    da ripassare invariata al provider in modalita' stateless).
    """

    model: str
    system_instruction: str
    messages: list[dict[str, Any]]
    timeout_s: int
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class ProviderResponse:
    """Risposta normalizzata restituita dal plugin provider al bridge."""

    text: str
    model: str
    finish_reason: str | None = None
    usage: dict[str, int] | None = None
    raw_id: str | None = None
    provider_steps: list[dict[str, Any]] | None = None


class ProviderError(Exception):
    """Classe base per tutti gli errori dei plugin provider."""


class AuthError(ProviderError):
    """Chiave assente/invalida o permessi negati (nessun retry)."""


class RateLimitError(ProviderError):
    """HTTP 429 o quota temporanea esaurita (retry con backoff o retry_after_s)."""

    def __init__(self, message: str, retry_after_s: int | None = None) -> None:
        super().__init__(message)
        self.retry_after_s: int | None = retry_after_s


class TransientError(ProviderError):
    """Timeout, errore di rete o HTTP 5xx (retry con backoff)."""


class FatalError(ProviderError):
    """Richiesta invalida, errore di configurazione o risposta non recuperabile (nessun retry)."""


def redact_secrets(text: str, secrets: Iterable[str] = ()) -> str:
    """Sostituisce con ``[REDACTED]`` solo le occorrenze letterali dei segreti noti.

    Da usare per contenuti che devono restare integri byte per byte (bundle iniziale,
    context bundle, messaggi utente, risposte del modello e anteprime MitM).
    Ignora stringhe vuote o ``None`` e sostituisce per lunghezza decrescente.
    """
    result = text
    clean_secrets = sorted({s for s in secrets if s}, key=len, reverse=True)
    for secret in clean_secrets:
        result = result.replace(secret, _REDACTED)
    return result


def redact_patterns(text: str, secrets: Iterable[str] = ()) -> str:
    """Sostituisce con ``[REDACTED]`` segreti letterali e pattern sensibili noti.

    Da usare per log, errori, eccezioni, esiti e output degli script.
    Redige:
    - ogni stringa non vuota in ``secrets`` via ``redact_secrets()``;
    - valori di ``x-goog-api-key`` e ``Authorization`` (header, dict/JSON, key=value);
    - token ``Bearer``;
    - parametri query ``?key=`` e ``&key=``.
    """
    result = redact_secrets(text, secrets)
    result = _QUOTED_KEY_VALUE_RE.sub(rf"\1\2\1\3\4{_REDACTED}\4", result)
    result = _UNQUOTED_KEY_QUOTED_VALUE_RE.sub(rf"\1\2\3{_REDACTED}\3", result)
    result = _X_GOOG_API_KEY_RE.sub(rf"\1\2{_REDACTED}", result)
    result = _AUTHORIZATION_RE.sub(rf"\1\2{_REDACTED}", result)
    result = _BEARER_RE.sub(rf"\1{_REDACTED}", result)
    result = _QUERY_KEY_RE.sub(rf"\1{_REDACTED}", result)
    return result


def redact(text: str, secrets: Iterable[str] = ()) -> str:
    """Alias retrocompatibile di ``redact_patterns()`` per plugin, test e log."""
    return redact_patterns(text, secrets)


def call_with_retry(
    fn: Callable[[], _T],
    retry_max: int,
    sleep: Callable[[float], Any] = time.sleep,
) -> _T:
    """Esegue ``fn()`` ritentando solo ``RateLimitError`` e ``TransientError``.

    Effettua al massimo ``retry_max`` retry dopo il tentativo iniziale.
    L'attesa prima del retry ``n`` (0, 1, 2, ...) e' ``retry_after_s`` se presente
    su ``RateLimitError``, altrimenti ``min(2**n, 60)``. Esauriti i retry rilancia
    l'ultima eccezione.
    """
    if retry_max < 0:
        raise ValueError("retry_max deve essere >= 0")

    attempt = 0
    while True:
        try:
            return fn()
        except (RateLimitError, TransientError) as exc:
            if attempt >= retry_max:
                raise
            if isinstance(exc, RateLimitError) and exc.retry_after_s is not None:
                delay = exc.retry_after_s
            else:
                delay = min(2**attempt, 60)
            sleep(delay)
            attempt += 1