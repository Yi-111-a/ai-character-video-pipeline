"""Blender retarget: skeleton.json + clean mesh + motion.json -> animated scene.

Builds an armature from the canonical skeleton, skins the mesh with automatic
weights (rigid fallback), bakes per-frame rotations + root motion, then saves a
.blend and exports an animated .glb (SPEC.md s.14).

Usage:
    blender -b --factory-startup --python blender/retarget_motion.py -- \
        --mesh clean.glb --skeleton skeleton.json --motion motion.json \
        --out-blend anim.blend --out-glb anim.glb --report retarget.json
"""
import argparse
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _bootstrap as B  # noqa: E402
import bpy  # type: ignore  # noqa: E402
from mathutils import Vector  # type: ignore  # noqa: E402


def parse():
    p = argparse.ArgumentParser()
    p.add_argument("--mesh", required=True)
    p.add_argument("--skeleton", required=True)
    p.add_argument("--motion", required=True)
    p.add_argument("--out-blend", required=True)
    p.add_argument("--out-glb", required=True)
    p.add_argument("--report", required=True)
    return p.parse_args(B.script_argv())


def build_armature(skel):
    joints = {j["name"]: j for j in skel["joints"]}
    children = {name: [] for name in joints}
    for name, j in joints.items():
        if j["parent"] and j["parent"] in children:
            children[j["parent"]].append(name)

    arm_data = bpy.data.armatures.new("Skeleton")
    arm_obj = bpy.data.objects.new("Armature", arm_data)
    bpy.context.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")

    ebones = {}
    for name, j in joints.items():
        head = Vector(j["head"])
        kids = children[name]
        if kids:
            tail = Vector(joints[kids[0]]["head"])
            if (tail - head).length < 1e-4:
                tail = head + Vector((0, 0, 0.1))
        else:
            parent = j["parent"]
            if parent:
                d = (head - Vector(joints[parent]["head"]))
                d = d.normalized() * 0.12 if d.length > 1e-4 else Vector((0, 0, 0.1))
                tail = head + d
            else:
                tail = head + Vector((0, 0, 0.1))
        eb = arm_data.edit_bones.new(name)
        eb.head = head
        eb.tail = tail
        ebones[name] = eb
    for name, j in joints.items():
        if j["parent"] and j["parent"] in ebones:
            ebones[name].parent = ebones[j["parent"]]
            ebones[name].use_connect = False
    bpy.ops.object.mode_set(mode="OBJECT")
    return arm_obj


def skin(mesh_obj, arm_obj):
    B.deselect_all()
    mesh_obj.select_set(True)
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    try:
        bpy.ops.object.parent_set(type="ARMATURE_AUTO")
        return "automatic"
    except RuntimeError:
        # rigid fallback: parent whole mesh to the armature object
        B.deselect_all()
        mesh_obj.select_set(True)
        arm_obj.select_set(True)
        bpy.context.view_layer.objects.active = arm_obj
        bpy.ops.object.parent_set(type="ARMATURE")
        return "rigid"


def apply_motion(arm_obj, motion):
    n = motion["n_frames"]
    fps = motion.get("fps", 24)
    rotations = motion.get("rotations", {})
    root_trans = motion.get("root_translation", [])
    scene = bpy.context.scene
    scene.render.fps = int(fps)
    scene.frame_start = 1
    scene.frame_end = n

    arm_obj.rotation_mode = "XYZ"
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "XYZ"

    root_rot = rotations.get("Root", [])
    for f in range(n):
        scene.frame_set(f + 1)
        # root motion on the armature object (world space)
        if f < len(root_trans):
            arm_obj.location = Vector(root_trans[f])
            arm_obj.keyframe_insert(data_path="location")
        if f < len(root_rot):
            arm_obj.rotation_euler = root_rot[f]
            arm_obj.keyframe_insert(data_path="rotation_euler")
        for pb in arm_obj.pose.bones:
            if pb.name == "Root":
                continue
            seq = rotations.get(pb.name)
            if seq and f < len(seq):
                pb.rotation_euler = seq[f]
                pb.keyframe_insert(data_path="rotation_euler")
    scene.frame_set(1)


def main():
    args = parse()
    B.clear_scene()
    skel = json.load(open(args.skeleton, encoding="utf-8"))
    motion = json.load(open(args.motion, encoding="utf-8"))

    meshes = B.import_any(args.mesh)
    mesh_obj = B.join_meshes(meshes)
    if mesh_obj is None:
        raise RuntimeError("no mesh imported for retarget")

    arm_obj = build_armature(skel)
    skin_method = skin(mesh_obj, arm_obj)
    apply_motion(arm_obj, motion)

    bpy.ops.wm.save_as_mainfile(filepath=args.out_blend)
    B.deselect_all()
    arm_obj.select_set(True)
    mesh_obj.select_set(True)
    bpy.ops.export_scene.gltf(filepath=args.out_glb, export_format="GLB",
                              use_selection=True, export_animations=True)

    report = {
        "n_frames": motion["n_frames"], "fps": motion.get("fps", 24),
        "bone_count": len(arm_obj.pose.bones), "skin_method": skin_method,
        "has_motion": motion["n_frames"] > 1,
        "animated_joints": sorted(motion.get("rotations", {}).keys()),
    }
    with open(args.report, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    print("RETARGET_OK", json.dumps(report))


if __name__ == "__main__":
    main()
