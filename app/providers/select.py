"""Provider selection with honest, clearly-labelled synthetic fallback.

The configured provider for a stage is tried first. If it is unavailable on this
host (missing GPU/deps/models/server) AND ``orchestrator.allow_synthetic_fallback``
is enabled, the synthetic provider for that kind is used instead -- and the
result is flagged ``synthetic=True`` so job.json never claims a real model ran.
If no fallback exists, the configured provider's ``run`` is returned and will
raise :class:`ProviderUnavailable` with actionable guidance.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .base import Provider, get_provider


@dataclass
class Selection:
    provider: Provider
    used_fallback: bool
    reason: str


def select_provider(config: Any, kind: str, stage_key: str) -> Selection:
    name = config.get(f"providers.{stage_key}", "synthetic")
    primary = get_provider(kind, name)
    ok, why = primary.available()
    if ok:
        return Selection(primary, False, f"{name} available")
    if config.allow_synthetic_fallback and name != "synthetic":
        try:
            syn = get_provider(kind, "synthetic")
            return Selection(syn, True,
                             f"{name} unavailable ({why}); using synthetic fallback")
        except KeyError:
            pass
    # No fallback: return primary so the caller's run() raises a clear error.
    return Selection(primary, False, f"{name} unavailable ({why}); no fallback")
