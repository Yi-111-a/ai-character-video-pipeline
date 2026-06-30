"""Blender white-model reference render (SPEC.md s.15).

Opens the animated .blend, applies a neutral white-model look, frames the
character with a camera (with simple prompt-driven moves), and renders:
  * reference_rgb.mp4   -- white model, studio-lit (Workbench: fast, GPU-free)
  * reference_mask.mp4  -- white silhouette on black (character matte)
  * camera.json         -- camera parameters

Depth/normal/openpose passes are intentionally optional here; the ComfyUI
control-video workflow derives depth/pose from the RGB when needed.

Usage:
    blender -b --factory-startup --python blender/render_reference.py -- \
        --scene anim.blend --out-dir OUT --width 768 --height 432 --fps 24 \
        --camera-prompt "fixed full body, slight push in" --passes rgb,mask
"""
import argparse
import glob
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
    p.add_argument("--scene", required=True)
    p.add_argument("--out-dir", required=True)
    p.add_argument("--width", type=int, default=768)
    p.add_argument("--height", type=int, default=432)
    p.add_argument("--fps", type=int, default=24)
    p.add_argument("--camera-prompt", default="fixed full body shot")
    p.add_argument("--passes", default="rgb,mask")
    return p.parse_args(B.script_argv())


def animation_envelope(samples=12):
    """World-space bbox of all meshes sampled across the whole animation, so the
    camera frames the entire motion (translation included), not just frame 1."""
    scene = bpy.context.scene
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    fs, fe = scene.frame_start, scene.frame_end
    step = max(1, (fe - fs) // max(1, samples))
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    f = fs
    while f <= fe:
        scene.frame_set(f)
        for o in meshes:
            for corner in o.bound_box:
                w = o.matrix_world @ Vector(corner)
                for i in range(3):
                    mins[i] = min(mins[i], w[i])
                    maxs[i] = max(maxs[i], w[i])
        f += step
    scene.frame_set(fs)
    return mins, maxs


def setup_camera(prompt):
    scene = bpy.context.scene
    mins, maxs = animation_envelope()
    centre = (mins + maxs) / 2.0
    width = max(0.3, maxs.x - mins.x)
    height = max(0.5, maxs.z - mins.z)

    target = bpy.data.objects.new("CamTarget", None)
    target.location = Vector((0.0, centre.y, centre.z))
    bpy.context.collection.objects.link(target)

    cam_data = bpy.data.cameras.new("Cam")
    cam = bpy.data.objects.new("Cam", cam_data)
    bpy.context.collection.objects.link(cam)

    # distance that fits the larger of width/height into the camera FOV, with
    # margin, measured from the furthest-forward point so the figure never
    # crosses the camera even as it walks toward +Y.
    fov = cam_data.angle
    fit = max(width, height) * 1.45
    dist = (fit / 2.0) / math.tan(fov / 2.0)
    cam_y = maxs.y + dist
    cam_z = centre.z + height * 0.08
    cam.location = Vector((0.0, cam_y, cam_z))

    con = cam.constraints.new("TRACK_TO")
    con.target = target
    con.track_axis = "TRACK_NEGATIVE_Z"
    con.up_axis = "UP_Y"
    scene.camera = cam

    p = prompt.lower()
    push = any(k in p for k in ("push", "推近", "推进", "zoom in", "dolly in"))
    if push:
        cam.keyframe_insert(data_path="location", frame=scene.frame_start)
        cam.location = Vector((0.0, maxs.y + dist * 0.82, cam_z + height * 0.05))
        cam.keyframe_insert(data_path="location", frame=scene.frame_end)
    return cam, {"distance": round(dist, 3), "height": round(height, 3),
                 "width": round(width, 3), "push_in": push,
                 "target": list(target.location)}


def apply_white_material():
    for o in bpy.data.objects:
        if o.type == "MESH":
            o.color = (0.8, 0.8, 0.82, 1.0)


def render_movie(out_dir, base, width, height, fps):
    scene = bpy.context.scene
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.fps = fps
    scene.render.image_settings.file_format = "FFMPEG"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.ffmpeg.constant_rate_factor = "MEDIUM"
    scene.render.ffmpeg.ffmpeg_preset = "REALTIME"
    tmp_base = os.path.join(out_dir, base + "_")
    scene.render.filepath = tmp_base
    bpy.ops.render.render(animation=True)
    # Blender appends the frame range; find and rename to <base>.mp4
    produced = sorted(glob.glob(tmp_base + "*.mp4"), key=os.path.getmtime)
    final = os.path.join(out_dir, base + ".mp4")
    if produced:
        if os.path.exists(final):
            os.remove(final)
        os.replace(produced[-1], final)
    return final


def main():
    args = parse()
    os.makedirs(args.out_dir, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=args.scene)

    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    apply_white_material()
    cam, cam_meta = setup_camera(args.camera_prompt)

    passes = [p.strip() for p in args.passes.split(",") if p.strip()]
    outputs = {}

    if "rgb" in passes:
        sh = scene.display.shading
        sh.light = "STUDIO"
        sh.color_type = "SINGLE"
        sh.single_color = (0.8, 0.8, 0.82)
        sh.show_cavity = True
        sh.background_type = "VIEWPORT"
        sh.background_color = (0.12, 0.12, 0.14)
        outputs["reference_rgb"] = render_movie(args.out_dir, "reference_rgb",
                                                args.width, args.height, args.fps)

    if "mask" in passes:
        sh = scene.display.shading
        sh.light = "FLAT"
        sh.color_type = "SINGLE"
        sh.single_color = (1.0, 1.0, 1.0)
        sh.show_cavity = False
        sh.background_type = "VIEWPORT"
        sh.background_color = (0.0, 0.0, 0.0)
        outputs["reference_mask"] = render_movie(args.out_dir, "reference_mask",
                                                 args.width, args.height, args.fps)

    with open(os.path.join(args.out_dir, "camera.json"), "w", encoding="utf-8") as f:
        json.dump({"frame_start": scene.frame_start, "frame_end": scene.frame_end,
                   "fps": scene.render.fps, **cam_meta}, f, indent=2)
    print("RENDER_OK", json.dumps({k: os.path.basename(v) for k, v in outputs.items()}))


if __name__ == "__main__":
    main()
