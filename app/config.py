"""Configuration loading and validation.

Configs are layered: ``configs/default.yaml`` provides defaults, and a user
config (e.g. ``examples/demo.yaml``) is deep-merged on top. The merged result is
exposed as a plain nested dict plus typed accessors so stages/providers can pull
exactly what they need without importing each other.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Optional

from .paths import CONFIGS_DIR

try:
    import yaml
except ImportError:  # pragma: no cover - yaml is a hard dependency
    yaml = None


def _require_yaml():
    if yaml is None:
        raise RuntimeError(
            "PyYAML is required. Install it: pip install pyyaml "
            "(it is in requirements.txt)."
        )


def deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    """Recursively merge *override* into a copy of *base*."""
    out = copy.deepcopy(base)
    for key, val in (override or {}).items():
        if key in out and isinstance(out[key], dict) and isinstance(val, dict):
            out[key] = deep_merge(out[key], val)
        else:
            out[key] = copy.deepcopy(val)
    return out


def load_yaml(path: str | Path) -> Dict[str, Any]:
    _require_yaml()
    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    if not isinstance(data, dict):
        raise ValueError(f"Config {path} must be a mapping at top level.")
    return data


@dataclass
class Config:
    """Merged configuration. Access nested values via ``cfg.get('a.b.c')``."""

    data: Dict[str, Any] = field(default_factory=dict)
    source: Optional[str] = None

    # ---- access helpers ----
    def get(self, dotted: str, default: Any = None) -> Any:
        node: Any = self.data
        for part in dotted.split("."):
            if isinstance(node, dict) and part in node:
                node = node[part]
            else:
                return default
        return node

    def section(self, name: str) -> Dict[str, Any]:
        val = self.data.get(name, {})
        return val if isinstance(val, dict) else {}

    # ---- common typed shortcuts ----
    @property
    def input_mode(self) -> str:
        return self.get("input.mode", "upload")

    @property
    def render_mode(self) -> str:
        return self.get("render.mode", "local")

    def provider_for(self, stage: str) -> str:
        """Selected provider name for a stage (e.g. 'geometry' -> 'hunyuan3d')."""
        return self.get(f"providers.{stage}", "synthetic")

    @property
    def allow_synthetic_fallback(self) -> bool:
        return bool(self.get("orchestrator.allow_synthetic_fallback", True))

    def to_dict(self) -> Dict[str, Any]:
        return copy.deepcopy(self.data)


def default_config_path() -> Path:
    return CONFIGS_DIR / "default.yaml"


def load_config(user_config: Optional[str | Path] = None) -> Config:
    """Load defaults and deep-merge a user config on top."""
    base: Dict[str, Any] = {}
    dflt = default_config_path()
    if dflt.exists():
        base = load_yaml(dflt)
    merged = base
    source = str(dflt) if dflt.exists() else None
    if user_config is not None:
        user = load_yaml(user_config)
        merged = deep_merge(base, user)
        source = str(user_config)
    return Config(data=merged, source=source)
