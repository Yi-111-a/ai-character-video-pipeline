"""Synthetic (clearly-labelled, non-model) providers.

These exist so the **orchestration, Blender and render** path can be exercised
end-to-end on any machine without the heavy GPU models. Their output is always
flagged ``synthetic=True`` in the provider result and recorded as
``provider: synthetic`` in job.json -- it is NEVER passed off as a real model
result (SPEC.md "no fake data" rule). When a real GPU is available (e.g. Colab),
config selects the real providers instead and these are not used.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np

from . import _humanoid as H
from .base import Provider, ProviderResult, StageContext, register_provider


# --------------------------------------------------------------------------- #
# Geometry: build a proxy humanoid mesh (joined oriented boxes) -> OBJ
# --------------------------------------------------------------------------- #
def _oriented_box(p0: np.ndarray, p1: np.ndarray, radius: float):
    """8 verts + 12 triangle faces (0-indexed) for a box from p0 to p1."""
    axis = p1 - p0
    length = float(np.linalg.norm(axis))
    if length < 1e-6:
        axis = np.array([0.0, 0.0, 1.0])
        length = 1e-3
    d = axis / length
    up = np.array([0.0, 0.0, 1.0]) if abs(d[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    right = np.cross(d, up)
    right /= np.linalg.norm(right)
    up2 = np.cross(right, d)
    r = radius
    corners = []
    for end in (p0, p1):
        for sx, sy in ((1, 1), (1, -1), (-1, -1), (-1, 1)):
            corners.append(end + sx * r * right + sy * r * up2)
    verts = np.array(corners)  # 8 x 3 ; 0-3 = p0 ring, 4-7 = p1 ring
    quads = [
        (0, 1, 2, 3),  # cap p0
        (7, 6, 5, 4),  # cap p1
        (0, 4, 5, 1),
        (1, 5, 6, 2),
        (2, 6, 7, 3),
        (3, 7, 4, 0),
    ]
    faces = []
    for a, b, c, dd in quads:
        faces.append((a, b, c))
        faces.append((a, c, dd))
    return verts, faces


_SEGMENT_RADIUS = {
    ("Pelvis", "Spine"): 0.14, ("Spine", "Chest"): 0.15, ("Chest", "Neck"): 0.07,
    ("Neck", "Head"): 0.10,
}
_DEFAULT_LIMB_RADIUS = 0.06
_LOWER_RADIUS = 0.05


def _build_humanoid_obj(path: Path) -> Tuple[int, int]:
    all_verts: List[np.ndarray] = []
    all_faces: List[Tuple[int, int, int]] = []
    offset = 0
    pos = {n: np.array(p) for n, (_, p) in H.JOINTS.items()}
    for parent, child in H.LIMB_SEGMENTS:
        r = _SEGMENT_RADIUS.get((parent, child))
        if r is None:
            r = _LOWER_RADIUS if ("Shin" in child or "Foot" in child or "Toe" in child
                                  or "Forearm" in child or "Hand" in child) else _DEFAULT_LIMB_RADIUS
        v, f = _oriented_box(pos[parent], pos[child], r)
        all_verts.append(v)
        for a, b, c in f:
            all_faces.append((a + offset, b + offset, c + offset))
        offset += len(v)
    verts = np.vstack(all_verts)
    with path.open("w", encoding="utf-8") as fh:
        fh.write("# synthetic humanoid proxy (app.providers.synthetic)\n")
        for x, y, z in verts:
            fh.write(f"v {x:.6f} {y:.6f} {z:.6f}\n")
        for a, b, c in all_faces:
            fh.write(f"f {a+1} {b+1} {c+1}\n")
    return len(verts), len(all_faces)


@register_provider
class SyntheticGeometryProvider(Provider):
    kind = "geometry"
    name = "synthetic"

    def version(self) -> str:
        return "synthetic-geometry-1.0"

    def run(self, ctx: StageContext) -> ProviderResult:
        out = ctx.workdir / "character_raw.obj"
        nv, nf = _build_humanoid_obj(out)
        ctx.log(f"[synthetic.geometry] wrote {out.name}: {nv} verts, {nf} faces")
        return ProviderResult(
            artifacts={"mesh_raw": str(out)},
            metadata={"vertex_count": nv, "face_count": nf, "height_m": 1.62,
                      "note": "proxy humanoid for orchestration testing"},
            provider=self.name, version=self.version(), synthetic=True,
        )


# --------------------------------------------------------------------------- #
# Rigging: emit the canonical skeleton.json (Blender builds the armature)
# --------------------------------------------------------------------------- #
@register_provider
class SyntheticRiggingProvider(Provider):
    kind = "rigging"
    name = "synthetic"

    def version(self) -> str:
        return "synthetic-rig-1.0"

    def run(self, ctx: StageContext) -> ProviderResult:
        out = ctx.workdir / "skeleton.json"
        out.write_text(json.dumps(H.skeleton_dict(), indent=2), encoding="utf-8")
        ctx.log(f"[synthetic.rigging] wrote {out.name}: {len(H.JOINTS)} joints")
        return ProviderResult(
            artifacts={"skeleton_json": str(out)},
            metadata={"joint_count": len(H.JOINTS), "required": H.REQUIRED_JOINTS},
            provider=self.name, version=self.version(), synthetic=True,
        )


# --------------------------------------------------------------------------- #
# Motion: procedural walk -> stop -> turn -> wave
# --------------------------------------------------------------------------- #
def _smoothstep(a: float, b: float, t: float) -> float:
    t = max(0.0, min(1.0, (t - a) / (b - a) if b > a else 0.0))
    return t * t * (3 - 2 * t)


def _build_motion(duration_s: float, fps: int) -> Dict:
    n = max(2, int(round(duration_s * fps)))
    joints = list(H.JOINTS.keys())
    rotations: Dict[str, List[List[float]]] = {j: [[0.0, 0.0, 0.0] for _ in range(n)] for j in joints}
    root_trans: List[List[float]] = [[0.0, 0.0, 0.0] for _ in range(n)]

    # phases (fractions of the clip): walk, stop, turn, wave
    for i in range(n):
        t = i / (n - 1)
        walk = _smoothstep(0.0, 0.45, t) * (1 - _smoothstep(0.45, 0.55, t))
        turn = _smoothstep(0.55, 0.72, t)
        wave = _smoothstep(0.74, 0.82, t)

        # walk cycle: legs + arms swing, root bob + forward travel
        gait = math.sin(t * math.pi * 6.0)
        rotations["L_Thigh"][i][0] = 0.5 * gait * walk
        rotations["R_Thigh"][i][0] = -0.5 * gait * walk
        rotations["L_Shin"][i][0] = max(0.0, -0.6 * gait) * walk
        rotations["R_Shin"][i][0] = max(0.0, 0.6 * gait) * walk
        rotations["L_UpperArm"][i][0] = -0.35 * gait * walk
        rotations["R_UpperArm"][i][0] = 0.35 * gait * walk
        forward = _smoothstep(0.0, 0.5, t) * 0.4  # travel ~0.4 m then stop
        bob = 0.02 * abs(math.sin(t * math.pi * 6.0)) * walk
        root_trans[i] = [0.0, forward, bob]

        # turn: yaw the root 180 deg
        rotations["Root"][i][2] = math.pi * turn

        # wave: raise right arm and oscillate forearm
        rotations["R_UpperArm"][i][2] += -2.0 * wave
        rotations["R_Forearm"][i][1] = math.sin(t * math.pi * 20.0) * 0.6 * wave

    return {
        "format": "humanoid-motion-v1",
        "fps": fps,
        "n_frames": n,
        "unit_rotation": "radians",
        "order": "XYZ",
        "root_translation": root_trans,
        "rotations": rotations,
    }


@register_provider
class SyntheticMotionProvider(Provider):
    kind = "motion"
    name = "synthetic"

    def version(self) -> str:
        return "synthetic-motion-1.0"

    def run(self, ctx: StageContext) -> ProviderResult:
        m = ctx.config.section("motion")
        duration = float(m.get("duration_seconds", 4))
        fps = int(m.get("fps", 24))
        data = _build_motion(duration, fps)
        out_json = ctx.workdir / "motion_selected.json"
        out_json.write_text(json.dumps(data), encoding="utf-8")
        # also save .npz for parity with the real motion provider output schema
        npz = ctx.workdir / "motion_selected.npz"
        np.savez(
            npz,
            fps=np.int32(fps),
            n_frames=np.int32(data["n_frames"]),
            root_translation=np.array(data["root_translation"], dtype=np.float32),
        )
        ctx.log(f"[synthetic.motion] {data['n_frames']} frames @ {fps}fps "
                f"({duration}s) walk->stop->turn->wave")
        return ProviderResult(
            artifacts={"motion_json": str(out_json), "motion_npz": str(npz)},
            metadata={"n_frames": data["n_frames"], "fps": fps,
                      "duration_s": duration, "has_motion": True},
            provider=self.name, version=self.version(), synthetic=True,
        )
