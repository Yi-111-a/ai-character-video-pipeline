"""Dynamic parameter substitution for ComfyUI workflow JSON.

Workflow templates use ``{{param}}`` placeholders anywhere in the graph (node
input values, titles, etc.). At submit time the orchestrator replaces them with
the concrete run parameters required by SPEC.md section 16, so the same workflow
file works for every job without manual editing.

Substitution rules:
  * A string that is exactly ``"{{key}}"`` becomes the raw typed value of *key*
    (so an int stays an int, a path stays a str).
  * A string that merely *contains* ``{{key}}`` gets a textual replace.
  * Unknown placeholders are left untouched (and reported by :func:`missing_keys`).
"""
from __future__ import annotations

import copy
import re
from typing import Any, Dict, List

_TOKEN = re.compile(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}")


def _substitute_scalar(value: str, params: Dict[str, Any]) -> Any:
    m = _TOKEN.fullmatch(value.strip())
    if m and m.group(1) in params:
        return params[m.group(1)]

    def repl(match: "re.Match[str]") -> str:
        key = match.group(1)
        return str(params[key]) if key in params else match.group(0)

    return _TOKEN.sub(repl, value)


def substitute_workflow_params(workflow: Dict[str, Any], params: Dict[str, Any]) -> Dict[str, Any]:
    """Return a deep copy of *workflow* with all ``{{param}}`` tokens replaced."""
    def walk(node: Any) -> Any:
        if isinstance(node, dict):
            return {k: walk(v) for k, v in node.items()}
        if isinstance(node, list):
            return [walk(v) for v in node]
        if isinstance(node, str):
            return _substitute_scalar(node, params)
        return node

    return walk(copy.deepcopy(workflow))


def find_placeholders(workflow: Dict[str, Any]) -> List[str]:
    """All distinct placeholder keys present in a workflow template."""
    found: set[str] = set()

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)
        elif isinstance(node, str):
            for m in _TOKEN.finditer(node):
                found.add(m.group(1))

    walk(workflow)
    return sorted(found)


def missing_keys(workflow: Dict[str, Any], params: Dict[str, Any]) -> List[str]:
    """Placeholders in the workflow that *params* does not provide."""
    return sorted(set(find_placeholders(workflow)) - set(params.keys()))
