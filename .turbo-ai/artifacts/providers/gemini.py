#!/usr/bin/env python3
# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
# Licensed under the MIT License. See LICENSE file in the project root for full license information.
# Version 1.0
"""Plugin provider Gemini basato su Interactions API (solo stdlib, stateless)."""
from __future__ import annotations

import copy
import json
import urllib.request
from collections.abc import Callable, Mapping
from typing import Any

from provider_api import AuthError, FatalError, ProviderRequest, ProviderResponse, redact

INTERACTIONS_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
TransportFn = Callable[[urllib.request.Request, int], bytes]

_USAGE_KEY_MAP = (
    ("total_input_tokens", "input_tokens"),
    ("total_output_tokens", "output_tokens"),
    ("total_tokens", "total_tokens"),
)


def _default_transport(http_req: urllib.request.Request, timeout_s: int) -> bytes:
    """Esegue la richiesta HTTP POST tramite ``urllib.request``."""
    with urllib.request.urlopen(http_req, timeout=timeout_s) as response:
        return response.read()


class GeminiProvider:
    """Client stateless per Gemini Interactions API (``store: false``)."""

    def __init__(
        self,
        api_key: str,
        thinking_level: str | None = None,
        transport: TransportFn | None = None,
    ) -> None:
        self._api_key = api_key
        self._thinking_level = thinking_level
        self._transport: TransportFn = transport if transport is not None else _default_transport

    def __repr__(self) -> str:
        return (
            f"GeminiProvider(endpoint={INTERACTIONS_URL!r}, "
            f"thinking_level={self._thinking_level!r})"
        )

    def _redact(self, message: str) -> str:
        return redact(message, (self._api_key,))

    def _build_input(self, messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if not isinstance(messages, list) or not messages:
            raise FatalError(self._redact("Campo 'messages' vuoto o non valido"))

        input_items: list[dict[str, Any]] = []
        for idx, msg in enumerate(messages):
            if not isinstance(msg, Mapping):
                raise FatalError(self._redact(f"Messaggio non valido all'indice {idx}: atteso dict"))

            role = msg.get("role")
            if role == "user":
                content = msg.get("content")
                if not isinstance(content, str):
                    raise FatalError(
                        self._redact(f"Contenuto non valido per messaggio user all'indice {idx}")
                    )
                input_items.append(
                    {"type": "user_input", "content": [{"type": "text", "text": content}]}
                )
            elif role == "assistant":
                steps = msg.get("provider_steps")
                if steps is not None:
                    if not isinstance(steps, list) or not all(isinstance(s, dict) for s in steps):
                        raise FatalError(
                            self._redact(
                                f"Campo 'provider_steps' non valido all'indice {idx}: attesa lista di dict"
                            )
                        )
                    if steps:
                        input_items.extend(copy.deepcopy(steps))
                        continue

                content = msg.get("content")
                if not isinstance(content, str):
                    raise FatalError(
                        self._redact(
                            f"Contenuto non valido per messaggio assistant all'indice {idx}"
                        )
                    )
                input_items.append(
                    {"type": "model_output", "content": [{"type": "text", "text": content}]}
                )
            else:
                raise FatalError(
                    self._redact(f"Ruolo messaggio non supportato all'indice {idx}: {role!r}")
                )

        if messages[-1].get("role") != "user":
            raise FatalError(self._redact("L'ultimo messaggio deve avere role='user'"))

        return input_items

    def _build_payload(self, request: ProviderRequest) -> dict[str, Any]:
        if not isinstance(request.model, str) or not request.model.strip():
            raise FatalError(self._redact("Campo 'model' vuoto o non valido"))
        if (
            isinstance(request.timeout_s, bool)
            or not isinstance(request.timeout_s, (int, float))
            or request.timeout_s <= 0
        ):
            raise FatalError(self._redact("Campo 'timeout_s' non valido: atteso numero > 0"))

        payload: dict[str, Any] = {
            "model": request.model,
            "store": False,
        }
        if request.system_instruction:
            payload["system_instruction"] = request.system_instruction
        if self._thinking_level is not None:
            payload["generation_config"] = {"thinking_level": self._thinking_level}
        payload["input"] = self._build_input(request.messages)
        return payload

    def _parse_response(self, raw_bytes: bytes, fallback_model: str) -> ProviderResponse:
        if not isinstance(raw_bytes, (bytes, bytearray)):
            raise FatalError(self._redact("Risposta del trasporto non valida: attesi bytes"))

        try:
            raw_text = raw_bytes.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise FatalError(
                self._redact(f"Risposta Interactions API non decodificabile in UTF-8: {exc}")
            ) from None

        try:
            data = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            raise FatalError(
                self._redact(f"JSON non valido dalla Interactions API: {exc}")
            ) from None

        if not isinstance(data, dict):
            raise FatalError(
                self._redact("Risposta Interactions API non valida: radice JSON non e' un oggetto")
            )

        status = data.get("status")
        if status != "completed":
            raise FatalError(
                self._redact(f"Risposta Interactions API non completata: status={status!r}")
            )

        steps = data.get("steps")
        if not isinstance(steps, list):
            raise FatalError(
                self._redact(
                    f"Risposta Interactions API priva di lista 'steps' valida (status={status!r})"
                )
            )

        text_parts: list[str] = []
        for step in steps:
            if not isinstance(step, dict):
                raise FatalError(
                    self._redact(
                        f"Elemento non valido in 'steps' della risposta (status={status!r})"
                    )
                )
            if step.get("type") != "model_output":
                continue
            content_blocks = step.get("content")
            if not isinstance(content_blocks, list):
                continue
            for block in content_blocks:
                if (
                    isinstance(block, dict)
                    and block.get("type") == "text"
                    and isinstance(block.get("text"), str)
                ):
                    text_parts.append(block["text"])

        text = "".join(text_parts)
        if not text:
            raise FatalError(
                self._redact(f"Risposta Interactions API con testo vuoto (status={status!r})")
            )

        usage: dict[str, int] | None = None
        raw_usage = data.get("usage")
        if isinstance(raw_usage, Mapping):
            mapped_usage: dict[str, int] = {}
            for src_key, dst_key in _USAGE_KEY_MAP:
                value = raw_usage.get(src_key)
                if isinstance(value, int) and not isinstance(value, bool):
                    mapped_usage[dst_key] = value
            if mapped_usage:
                usage = mapped_usage

        raw_id = data.get("id")
        response_model = data.get("model")

        return ProviderResponse(
            text=text,
            model=response_model if isinstance(response_model, str) and response_model else fallback_model,
            finish_reason=status,
            usage=usage,
            raw_id=raw_id if isinstance(raw_id, str) else None,
            provider_steps=copy.deepcopy(steps),
        )

    def send(self, request: ProviderRequest) -> ProviderResponse:
        """Costruisce la POST JSON verso Interactions API e restituisce ``ProviderResponse``."""
        payload = self._build_payload(request)
        payload_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8")

        http_req = urllib.request.Request(
            url=INTERACTIONS_URL,
            data=payload_bytes,
            headers={
                "x-goog-api-key": self._api_key,
                "Content-Type": "application/json",
            },
            method="POST",
        )
        raw_bytes = self._transport(http_req, request.timeout_s)
        return self._parse_response(raw_bytes, fallback_model=request.model)


def create_provider(
    config: Mapping[str, Any],
    api_key: str,
    transport: TransportFn | None = None,
) -> GeminiProvider:
    """Factory del plugin ``gemini`` (compatibile con ``provider_loader``)."""
    if not isinstance(config, Mapping):
        raise FatalError("Configurazione gemini invalida: atteso Mapping")

    if config.get("free_tier_privacy_ack") is not True:
        raise FatalError(
            "Configurazione gemini bloccata: 'free_tier_privacy_ack' deve essere true"
        )

    if not isinstance(api_key, str) or not api_key.strip():
        raise AuthError("API key mancante o vuota per il plugin gemini")

    raw_thinking_level = config.get("thinking_level")
    if raw_thinking_level is None:
        thinking_level: str | None = None
    elif isinstance(raw_thinking_level, str):
        stripped = raw_thinking_level.strip()
        thinking_level = stripped if stripped else None
    else:
        raise FatalError("Campo 'thinking_level' non valido: attesa stringa")

    return GeminiProvider(
        api_key=api_key,
        thinking_level=thinking_level,
        transport=transport,
    )