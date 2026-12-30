#!/usr/bin/env python3
# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
# Licensed under the MIT License. See LICENSE file in the project root for full license information.
# Version 1.0
"""Caricamento dinamico dei plugin provider del canale G."""
from __future__ import annotations

import importlib.util
import os
import re
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import gateway_config
from provider_api import FatalError, ProviderError, RateLimitError, redact

DEFAULT_PROVIDERS_DIR = Path(__file__).resolve().parent / "providers"
_PROVIDER_RE = re.compile(r"[a-z0-9_-]+")


def _restore_sys_module(module_name: str, previous_module: Any) -> None:
    if previous_module is None:
        sys.modules.pop(module_name, None)
    else:
        sys.modules[module_name] = previous_module


def _redact_provider_error(exc: ProviderError, secrets: tuple[str, ...]) -> ProviderError:
    message = redact(str(exc), secrets)
    if isinstance(exc, RateLimitError):
        return RateLimitError(message, retry_after_s=exc.retry_after_s)
    return type(exc)(message)


def load_provider(
    config: Mapping[str, Any],
    environ: Mapping[str, str] | None = None,
    providers_dir: str | os.PathLike[str] | None = None,
) -> Any:
    """Carica dinamicamente il plugin ``providers/<provider>.py`` e restituisce l'istanza.

    - Valida ``config["provider"]`` con ``^[a-z0-9_-]+$``.
    - Carica il modulo con ``importlib.util.spec_from_file_location`` registrandolo in
      ``sys.modules`` come ``tai_provider_<provider>`` prima di ``exec_module``.
    - Passa ``api_key = ""`` per ``mock`` e ``gateway_config.get_api_key(config, environ)``
      per tutti gli altri provider.
    - Solleva ``FatalError`` redatto per nome invalido, modulo/factory assenti,
      errori di import o plugin privo del metodo ``send``.
    """
    if not isinstance(config, Mapping) or "provider" not in config:
        raise FatalError("Configurazione invalida: chiave 'provider' mancante")

    provider = config["provider"]
    if not isinstance(provider, str) or _PROVIDER_RE.fullmatch(provider) is None:
        raise FatalError("Campo 'provider' non valido: atteso pattern ^[a-z0-9_-]+$")

    if providers_dir is None:
        base_dir = DEFAULT_PROVIDERS_DIR
    elif isinstance(providers_dir, (str, os.PathLike)):
        base_dir = Path(providers_dir)
    else:
        raise FatalError("Parametro 'providers_dir' non valido: atteso str o PathLike")

    module_path = base_dir / f"{provider}.py"
    if module_path.parent != base_dir or not module_path.is_file():
        raise FatalError(f"Plugin provider assente: '{provider}'")

    if provider == "mock":
        api_key = ""
    else:
        api_key = gateway_config.get_api_key(config, environ)
    secrets = (api_key,) if api_key else ()

    module_name = f"tai_provider_{provider}"
    spec = importlib.util.spec_from_file_location(module_name, module_path)
    if spec is None or spec.loader is None:
        raise FatalError(redact(f"Impossibile creare spec per il provider '{provider}'", secrets))

    module = importlib.util.module_from_spec(spec)
    previous_module = sys.modules.get(module_name)
    sys.modules[module_name] = module
    try:
        spec.loader.exec_module(module)
    except Exception as exc:
        _restore_sys_module(module_name, previous_module)
        raise FatalError(
            redact(f"Errore di import del provider '{provider}': {exc}", secrets)
        ) from None

    factory = getattr(module, "create_provider", None)
    if not callable(factory):
        _restore_sys_module(module_name, previous_module)
        raise FatalError(
            redact(f"Factory 'create_provider' assente nel provider '{provider}'", secrets)
        )

    try:
        plugin = factory(config, api_key)
    except ProviderError as exc:
        raise _redact_provider_error(exc, secrets) from None
    except Exception as exc:
        raise FatalError(
            redact(f"Errore in create_provider('{provider}'): {exc}", secrets)
        ) from None

    if not callable(getattr(plugin, "send", None)):
        raise FatalError(
            redact(f"Plugin provider '{provider}' privo del metodo 'send'", secrets)
        )

    return plugin