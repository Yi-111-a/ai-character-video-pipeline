"""Shared helpers for the headless Blender scripts.

Each script is launched as:
    blender --background --factory-startup --python <script> -- <args>
so these helpers parse the post-``--`` argv and provide common scene operations
that work on Blender 4.5 LTS (the version this project targets).
"""
import sys
import bpy  # type: ignore


def script_argv():
    """Args after the Blender ``--`` separator."""
    argv = sys.argv
    return argv[argv.index("--") + 1:] if "--" in argv else []


def clear_scene():
    """Start from a truly empty scene."""
    bpy.ops.wm.read_factory_settings(use_empty=True)


def import_any(path):
    """Import OBJ/GLB/FBX and return the list of imported mesh objects."""
    low = path.lower()
    before = set(bpy.data.objects)
    if low.endswith(".obj"):
        # Our OBJs are authored Z-up, Y-forward (matching the skeleton). Tell the
        # importer so it does NOT rotate axes (default up_axis='Y' would swap
        # height<->depth and break height normalization).
        bpy.ops.wm.obj_import(filepath=path, up_axis="Z", forward_axis="Y")
    elif low.endswith((".glb", ".gltf")):
        bpy.ops.import_scene.gltf(filepath=path)
    elif low.endswith(".fbx"):
        bpy.ops.import_scene.fbx(filepath=path)
    else:
        raise ValueError(f"unsupported mesh format: {path}")
    new = [o for o in bpy.data.objects if o not in before]
    return [o for o in new if o.type == "MESH"]


def join_meshes(meshes):
    """Join a list of mesh objects into a single object; return it."""
    if not meshes:
        return None
    bpy.ops.object.select_all(action="DESELECT")
    for m in meshes:
        m.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    return bpy.context.view_layer.objects.active


def export_glb(path, obj=None):
    bpy.ops.object.select_all(action="DESELECT")
    if obj is not None:
        obj.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=path, export_format="GLB",
        use_selection=obj is not None, export_yup=True)


def deselect_all():
    bpy.ops.object.select_all(action="DESELECT")
