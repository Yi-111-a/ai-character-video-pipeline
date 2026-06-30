"""Abstract provider interfaces, result types and the provider registry.

Every concrete provider declares a ``kind`` (which capability it implements) and
a ``name`` (which implementation it is), then registers itself. Stages resolve a
provider by ``(kind, name)`` from config and never import concrete providers
directly -- this is the single integration seam required by SPEC.md section 2.2.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, Optional, Tuple, Type


# --------------------------------------------------------------------------- #
# Context + result types
# --------------------------------------------------------------------------- #
@dataclass
class StageContext:
    """Everything a provider needs to do its job, passed in by the engine."""

    job_id: str
    stage: str
    config: Any                       # app.config.Config
    artifacts: Dict[str, str]         # logical name -> absolute path (mutable view)
    workdir: Path                     # this stage's scratch/output directory
    models_dir: Path
    log: Callable[[str], None]        # append a line to the stage log

    def artifact(self, name: str) -> Optional[str]:
        return self.artifacts.get(name)

    def require(self, name: str) -> str:
        path = self.artifacts.get(name)
        if not path or not Path(path).exists():
            raise FileNotFoundError(
                f"stage '{self.stage}' requires upstream artifact '{name}' "
                f"but it is missing (path={path!r})."
            )
        return path


@dataclass
class ProviderResult:
    """Outcome of a provider run."""

    artifacts: Dict[str, str] = field(default_factory=dict)   # logical name -> path
    metadata: Dict[str, Any] = field(default_factory=dict)
    provider: str = ""
    version: str = ""
    synthetic: bool = False           # True => clearly-labelled non-model output

    def merge_into(self, artifacts: Dict[str, str]) -> None:
        artifacts.update(self.artifacts)


class ProviderError(RuntimeError):
    """Raised by a provider when it cannot complete (recoverable upstream)."""


class ProviderUnavailable(ProviderError):
    """Provider's dependencies/models/hardware are not present here."""


# --------------------------------------------------------------------------- #
# Base class
# --------------------------------------------------------------------------- #
class Provider:
    kind: str = ""        # e.g. "geometry", "rigging", "motion", "image", "comfyui"
    name: str = ""        # e.g. "hunyuan3d", "triposr", "synthetic"

    def version(self) -> str:
        return "0.0.0"

    def available(self) -> Tuple[bool, str]:
        """(is_available, human_reason). Override in real providers."""
        return True, "ok"

    def run(self, ctx: StageContext) -> ProviderResult:  # pragma: no cover - abstract
        raise NotImplementedError


# --------------------------------------------------------------------------- #
# Registry
# --------------------------------------------------------------------------- #
_REGISTRY: Dict[Tuple[str, str], Type[Provider]] = {}


def register_provider(cls: Type[Provider]) -> Type[Provider]:
    """Class decorator: register a provider under (kind, name)."""
    if not cls.kind or not cls.name:
        raise ValueError(f"{cls.__name__} must set both `kind` and `name`.")
    _REGISTRY[(cls.kind, cls.name)] = cls
    return cls


def get_provider(kind: str, name: str) -> Provider:
    cls = _REGISTRY.get((kind, name))
    if cls is None:
        available = sorted(n for (k, n) in _REGISTRY if k == kind)
        raise KeyError(
            f"No provider '{name}' for kind '{kind}'. "
            f"Registered: {available or '[]'}"
        )
    return cls()


def list_providers(kind: Optional[str] = None) -> Dict[Tuple[str, str], Type[Provider]]:
    if kind is None:
        return dict(_REGISTRY)
    return {k: v for k, v in _REGISTRY.items() if k[0] == kind}
