#!/usr/bin/env python3
# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
# Licensed under the MIT License. See LICENSE file in the project root for full license information.
# Version 1.0
"""Provider offline deterministico basato su ``config['mock_script']`` (solo in memoria)."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from provider_api import FatalError, ProviderRequest, ProviderResponse


class MockProvider:
    """Consuma in ordine le voci di ``mock_script`` registrando ogni richiesta ricevuta."""

    def __init__(self, script: Sequence[str | Exception]) -> None:
        self._script: list[str | Exception] = list(script)
        self._index = 0
        self.requests: list[ProviderRequest] = []

    def send(self, request: ProviderRequest) -> ProviderResponse:
        self.requests.append(request)
        if self._index >= len(self._script):
            raise FatalError("mock_script esaurito")

        entry = self._script[self._index]
        self._index += 1

        if isinstance(entry, str):
            return ProviderResponse(
                text=entry,
                model=request.model,
                finish_reason="completed",
            )
        if isinstance(entry, Exception):
            raise entry
        raise FatalError(
            f"Voce mock_script non valida alla posizione {self._index - 1}: "
            f"attesa str o Exception, trovato {type(entry).__name__}"
        )


def create_provider(config: Mapping[str, Any], api_key: str) -> MockProvider:
    """Factory del provider ``mock``. ``api_key`` viene ignorata."""
    del api_key
    if not isinstance(config, Mapping) or "mock_script" not in config:
        raise FatalError("Configurazione mock invalida: chiave 'mock_script' assente")

    script = config["mock_script"]
    if isinstance(script, (str, bytes, bytearray)) or not isinstance(script, Sequence):
        raise FatalError(
            "Configurazione mock invalida: 'mock_script' deve essere una sequenza (list/tuple)"
        )

    return MockProvider(script)