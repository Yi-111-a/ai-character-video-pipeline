"""Provider implementations and the provider registry.

A *provider* is a swappable backend for one pipeline capability (image gen,
image->mesh, rigging, motion, AI repaint). Stages depend only on the abstract
interfaces in :mod:`app.providers.base`; concrete providers register themselves
so they can be selected by name from config.
"""
from __future__ import annotations

# Importing the concrete provider modules triggers their @register_provider
# side-effects. Heavy GPU deps inside these modules are imported lazily (inside
# .run()), so importing the package stays cheap on a laptop.
from . import base  # noqa: F401

# Synthetic providers are always importable (no heavy deps) and act as the
# clearly-labelled fallback used for orchestration tests.
from .synthetic import (  # noqa: F401
    SyntheticGeometryProvider,
    SyntheticRiggingProvider,
    SyntheticMotionProvider,
)

# Real providers import lazily; importing the module only registers metadata.
from . import geometry  # noqa: F401
from . import rigging  # noqa: F401
from . import motion  # noqa: F401
from . import image  # noqa: F401
from . import comfyui  # noqa: F401
