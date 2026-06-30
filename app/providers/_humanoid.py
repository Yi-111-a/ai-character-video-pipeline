"""Canonical humanoid skeleton definition.

This is the single source of truth for the standard biped joints required by
SPEC.md section 12. It is used by:
  * the synthetic geometry provider (to build a proxy mesh around the bones),
  * the synthetic rigging provider (to emit a skeleton.json),
  * the Blender rig builder (to construct an armature),
  * the rig quality gate (to check required joints exist).

Coordinates are in metres, Z-up, character facing +Y, in a relaxed A-pose with
feet on the ground plane (z=0) and a total height of ~1.75 m.
"""
from __future__ import annotations

from typing import Dict, List, Tuple

# name -> (parent_name | None, (x, y, z) head position in metres)
JOINTS: Dict[str, Tuple[str | None, Tuple[float, float, float]]] = {
    "Root":         (None,         (0.00, 0.00, 0.98)),
    "Pelvis":       ("Root",       (0.00, 0.00, 0.98)),
    "Spine":        ("Pelvis",     (0.00, 0.00, 1.12)),
    "Chest":        ("Spine",      (0.00, 0.00, 1.30)),
    "Neck":         ("Chest",      (0.00, 0.00, 1.52)),
    "Head":         ("Neck",       (0.00, 0.00, 1.62)),

    "L_Shoulder":   ("Chest",      (0.07, 0.00, 1.45)),
    "L_UpperArm":   ("L_Shoulder", (0.18, 0.00, 1.44)),
    "L_Forearm":    ("L_UpperArm", (0.42, 0.00, 1.30)),
    "L_Hand":       ("L_Forearm",  (0.60, 0.00, 1.16)),

    "R_Shoulder":   ("Chest",      (-0.07, 0.00, 1.45)),
    "R_UpperArm":   ("R_Shoulder", (-0.18, 0.00, 1.44)),
    "R_Forearm":    ("R_UpperArm", (-0.42, 0.00, 1.30)),
    "R_Hand":       ("R_Forearm",  (-0.60, 0.00, 1.16)),

    "L_Thigh":      ("Pelvis",     (0.10, 0.00, 0.92)),
    "L_Shin":       ("L_Thigh",    (0.11, 0.00, 0.50)),
    "L_Foot":       ("L_Shin",     (0.12, 0.00, 0.08)),
    "L_Toe":        ("L_Foot",     (0.12, 0.12, 0.02)),

    "R_Thigh":      ("Pelvis",     (-0.10, 0.00, 0.92)),
    "R_Shin":       ("R_Thigh",    (-0.11, 0.00, 0.50)),
    "R_Foot":       ("R_Shin",     (-0.12, 0.00, 0.08)),
    "R_Toe":        ("R_Foot",     (-0.12, 0.12, 0.02)),
}

# Joints that the rig quality gate (SPEC 12) treats as mandatory.
REQUIRED_JOINTS: List[str] = [
    "Root", "Pelvis", "Spine", "Chest", "Neck", "Head",
    "L_Shoulder", "L_UpperArm", "L_Forearm", "L_Hand",
    "R_Shoulder", "R_UpperArm", "R_Forearm", "R_Hand",
    "L_Thigh", "L_Shin", "L_Foot",
    "R_Thigh", "R_Shin", "R_Foot",
]

# Bone "segments" used to build proxy geometry: (parent, child) pairs that have a
# visible limb between them.
LIMB_SEGMENTS: List[Tuple[str, str]] = [
    ("Pelvis", "Spine"), ("Spine", "Chest"), ("Chest", "Neck"), ("Neck", "Head"),
    ("Chest", "L_UpperArm"), ("L_UpperArm", "L_Forearm"), ("L_Forearm", "L_Hand"),
    ("Chest", "R_UpperArm"), ("R_UpperArm", "R_Forearm"), ("R_Forearm", "R_Hand"),
    ("Pelvis", "L_Thigh"), ("L_Thigh", "L_Shin"), ("L_Shin", "L_Foot"), ("L_Foot", "L_Toe"),
    ("Pelvis", "R_Thigh"), ("R_Thigh", "R_Shin"), ("R_Shin", "R_Foot"), ("R_Foot", "R_Toe"),
]


def skeleton_dict() -> Dict[str, object]:
    """Serialisable skeleton description (the schema of skeleton.json)."""
    return {
        "format": "humanoid-skeleton-v1",
        "up_axis": "Z",
        "facing": "+Y",
        "unit": "m",
        "joints": [
            {"name": n, "parent": p, "head": list(pos)}
            for n, (p, pos) in JOINTS.items()
        ],
        "required_joints": REQUIRED_JOINTS,
    }
