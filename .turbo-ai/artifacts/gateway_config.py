#!/usr/bin/env python3
# Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
# Licensed under the MIT License. See LICENSE file in the project root for full license information.
# Version 1.1
"""Caricamento e validazione fail-fast della configurazione non segreta del gateway (canale G)."""
from __future__ import annotations

import json
import os
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from provider_api import AuthError, FatalError

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent.parent / "gateway-config.json"
DEFAULT_SCRIPT_TIMEOUT_S = 600

_PROVIDER_RE = re.compile(r"[a-z0-9_-]+")
_ENV_NAME_RE = re.compile(r"[A-Z_][A-Z0-9_]*")
_THINKING_LEVEL_RE = re.compile(r"[a-z]+")

_REQUIRED_KEYS = frozenset(
    {
        "provider",
        "model",
        "api_key_env",
        "max_auto_context_turns",
        "max_consecutive_fix_attempts",
        "retry_max",
        "http_timeout_s",
        "free_tier_privacy_ack",
    }
)
_OPTIONAL_KEYS = frozenset({"thinking_level", "script_timeout_s"})
_ALLOWED_KEYS = _REQUIRED_KEYS | _OPTIONAL_KEYS

_NON_NEGATIVE_INT_KEYS = (
    "max_auto_context_turns",
    "max_consecutive_fix_attempts",
    "retry_max",
)


def _is_strict_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise FatalError(f"Chiave duplicata non ammessa in gateway-config: '{key}'")
        result[key] = value
    return result


def _reject_json_constant(token: str) -> Any:
    raise FatalError("Costante JSON non valida in gateway-config (NaN/Infinity non ammessi)")


def _validate_env_name(value: Any) -> str:
    if not isinstance(value, str) or _ENV_NAME_RE.fullmatch(value) is None:
        raise FatalError(
            "Campo 'api_key_env' non valido: atteso nome variabile ambiente ^[A-Z_][A-Z0-9_]*$"
        )
    return value


def _validate_config(data: Any) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise FatalError("gateway-config deve essere un oggetto JSON")

    keys = set(data.keys())
    unknown = sorted(k for k in keys if k not in _ALLOWED_KEYS)
    if unknown:
        joined = ", ".join(str(k) for k in unknown)
        raise FatalError(f"Chiavi sconosciute non ammesse in gateway-config: {joined}")

    missing = sorted(k for k in _REQUIRED_KEYS if k not in keys)
    if missing:
        joined = ", ".join(missing)
        raise FatalError(f"Chiavi obbligatorie mancanti in gateway-config: {joined}")

    provider = data["provider"]
    if not isinstance(provider, str) or _PROVIDER_RE.fullmatch(provider) is None:
        raise FatalError("Campo 'provider' non valido: atteso pattern ^[a-z0-9_-]+$")

    model = data["model"]
    if not isinstance(model, str) or not model.strip():
        raise FatalError("Campo 'model' non valido: attesa stringa non vuota")

    api_key_env = _validate_env_name(data["api_key_env"])

    validated: dict[str, Any] = {
        "provider": provider,
        "model": model,
        "api_key_env": api_key_env,
    }

    for key in _NON_NEGATIVE_INT_KEYS:
        val = data[key]
        if not _is_strict_int(val) or val < 0:
            raise FatalError(f"Campo '{key}' non valido: atteso int >= 0 (bool non ammessi)")
        validated[key] = val

    http_timeout_s = data["http_timeout_s"]
    if not _is_strict_int(http_timeout_s) or http_timeout_s <= 0:
        raise FatalError(
            "Campo 'http_timeout_s' non valido: atteso int > 0 (bool non ammessi)"
        )
    validated["http_timeout_s"] = http_timeout_s

    free_tier_privacy_ack = data["free_tier_privacy_ack"]
    if not isinstance(free_tier_privacy_ack, bool):
        raise FatalError("Campo 'free_tier_privacy_ack' non valido: atteso bool")
    validated["free_tier_privacy_ack"] = free_tier_privacy_ack

    if "thinking_level" in data:
        thinking_level = data["thinking_level"]
        if not isinstance(thinking_level, str) or _THINKING_LEVEL_RE.fullmatch(thinking_level) is None:
            raise FatalError("Campo 'thinking_level' non valido: atteso pattern ^[a-z]+$")
        validated["thinking_level"] = thinking_level

    if "script_timeout_s" in data:
        script_timeout_s = data["script_timeout_s"]
        if not _is_strict_int(script_timeout_s) or script_timeout_s <= 0:
            raise FatalError(
                "Campo 'script_timeout_s' non valido: atteso int > 0 (bool non ammessi)"
            )
        validated["script_timeout_s"] = script_timeout_s
    else:
        validated["script_timeout_s"] = DEFAULT_SCRIPT_TIMEOUT_S

    return validated


def load_gateway_config(path: str | os.PathLike[str] | None = None) -> dict[str, Any]:
    """Carica e valida ``.turbo-ai/gateway-config.json`` in modalita' fail-fast.

    Non riporta mai valori di configurazione nei messaggi d'errore.
    """
    if path is None:
        cfg_path = DEFAULT_CONFIG_PATH
    elif isinstance(path, (str, os.PathLike)):
        cfg_path = Path(path)
    else:
        raise FatalError("Percorso gateway-config non valido: atteso str o PathLike")

    try:
        raw_text = cfg_path.read_text(encoding="utf-8-sig")
    except FileNotFoundError as exc:
        raise FatalError(f"File gateway-config assente: '{cfg_path.name}'") from exc
    except OSError as exc:
        raise FatalError(f"Impossibile leggere gateway-config: '{cfg_path.name}'") from exc
    except UnicodeDecodeError as exc:
        raise FatalError(
            f"Encoding non valido in gateway-config '{cfg_path.name}': atteso UTF-8"
        ) from exc

    try:
        parsed = json.loads(
            raw_text,
            object_pairs_hook=_reject_duplicate_keys,
            parse_constant=_reject_json_constant,
        )
    except json.JSONDecodeError as exc:
        raise FatalError(
            f"JSON non valido in gateway-config '{cfg_path.name}' "
            f"(riga {exc.lineno}, colonna {exc.colno})"
        ) from exc

    return _validate_config(parsed)


def get_api_key(
    config: Mapping[str, Any],
    environ: Mapping[str, str] | None = None,
) -> str:
    """Legge la API key dalla variabile ambiente indicata in ``config['api_key_env']``.

    Solleva ``AuthError`` citando solo il nome della variabile se assente o vuota.
    Solleva ``FatalError`` senza riportare il valore se ``config['api_key_env']`` e' invalido.
    """
    if not isinstance(config, Mapping) or "api_key_env" not in config:
        raise FatalError("Configurazione invalida: chiave 'api_key_env' mancante")

    env_name = _validate_env_name(config["api_key_env"])
    env = os.environ if environ is None else environ
    if not isinstance(env, Mapping):
        raise FatalError("Parametro 'environ' non valido: atteso mapping")

    value = env.get(env_name)
    if not isinstance(value, str) or not value.strip():
        raise AuthError(f"Variabile ambiente '{env_name}' assente o vuota")

    return value