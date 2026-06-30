"""Blender mesh cleanup + QC (SPEC.md s.11).

Usage (inside Blender):
    blender -b --factory-startup --python blender/clean_mesh.py -- \
        --input raw.glb --output clean.glb --report qc.json \
        --target-faces 50000 --height-m 1.7
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _bootstrap as B  # noqa: E402
import bpy  # type: ignore  # noqa: E402
import bmesh  # type: ignore  # noqa: E402


def parse():
    p = argparse.ArgumentParser()
    p.add_argument("--input", required=True)
    p.add_argument("--output", required=True)
    p.add_argument("--report", required=True)
    p.add_argument("--target-faces", type=int, default=50000)
    p.add_argument("--height-m", type=float, default=1.7)
    return p.parse_args(B.script_argv())


def count_components(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    seen = set()
    comps = 0
    vert_faces = {v: [] for v in bm.verts}
    for f in bm.faces:
        for v in f.verts:
            vert_faces[v].append(f)
    for v in bm.verts:
        if v in seen:
            continue
        comps += 1
        stack = [v]
        while stack:
            cur = stack.pop()
            if cur in seen:
                continue
            seen.add(cur)
            for e in cur.link_edges:
                other = e.other_vert(cur)
                if other not in seen:
                    stack.append(other)
    non_manifold = sum(1 for e in bm.edges if not e.is_manifold)
    bm.free()
    return comps, non_manifold


def main():
    args = parse()
    B.clear_scene()
    meshes = B.import_any(args.input)
    obj = B.join_meshes(meshes)
    if obj is None:
        raise RuntimeError("no mesh imported")

    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)

    # apply transforms
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

    # edit-mode cleanup: remove loose, merge by distance, recalc normals
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.delete_loose()
    bpy.ops.mesh.remove_doubles(threshold=0.0005)
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")

    # normalize scale to target height and drop feet to z=0, centre on origin
    bb = [obj.matrix_world @ v.co for v in obj.data.vertices]
    zs = [c.z for c in bb]
    xs = [c.x for c in bb]
    ys = [c.y for c in bb]
    height = max(zs) - min(zs)
    if height > 1e-4:
        scale = args.height_m / height
        obj.scale = (scale, scale, scale)
        bpy.ops.object.transform_apply(scale=True)
    bb = [obj.matrix_world @ v.co for v in obj.data.vertices]
    zmin = min(c.z for c in bb)
    cx = (max(xs) + min(xs)) / 2.0
    cy = (max(ys) + min(ys)) / 2.0
    obj.location.x -= cx
    obj.location.y -= cy
    obj.location.z -= zmin
    bpy.ops.object.transform_apply(location=True)

    # decimate if too dense
    nfaces = len(obj.data.polygons)
    if nfaces > args.target_faces:
        mod = obj.modifiers.new("decimate", "DECIMATE")
        mod.ratio = max(0.05, args.target_faces / nfaces)
        bpy.ops.object.modifier_apply(modifier=mod.name)

    comps, non_manifold = count_components(obj)
    bb = [obj.matrix_world @ v.co for v in obj.data.vertices]
    final_height = max(c.z for c in bb) - min(c.z for c in bb)
    vcount = len(obj.data.vertices)
    fcount = len(obj.data.polygons)

    warnings = []
    if comps > 8:
        warnings.append(f"{comps} disconnected components (possible floating bits)")
    if final_height < 0.5 or final_height > 3.0:
        warnings.append(f"unusual height {final_height:.2f} m")
    riggable = vcount > 50 and fcount > 50 and final_height > 0.3

    B.export_glb(args.output, obj)
    report = {
        "vertex_count": vcount, "face_count": fcount, "components": comps,
        "non_manifold_edges": non_manifold, "height_m": round(final_height, 3),
        "riggable": bool(riggable), "warnings": warnings,
    }
    with open(args.report, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    print("MESH_QC", json.dumps(report))


if __name__ == "__main__":
    main()
