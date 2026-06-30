# DECISIONS

### D1 — Local orchestrator + GPU stages on Colab
The target laptop is an 8 GB-VRAM RTX 4060 with ~2.8 GB free RAM — too small for
Hunyuan3D + UniRig + text-to-motion + Wan video together. Heavy stages run on a
GPU host (Colab); the laptop orchestrates and runs Blender + ComfyUI client.
Models download on the GPU host, never into git.

### D2 — Synthetic providers are first-class, clearly labelled
To make the orchestration/Blender/render path runnable and testable without GPUs
or downloads, each heavy capability has a synthetic provider that emits real,
valid files (OBJ/skeleton/motion). They are always flagged `synthetic: true` in
`job.json` and `provider: synthetic` — never presented as real model output.

### D3 — TripoSplat ≠ animatable mesh
TripoSplat/Gaussian output is preview-only (`gaussian` stage, blockable/optional).
The animatable mesh comes from the `geometry` provider (Hunyuan3D/TripoSR).

### D4 — Uniform RiggingProvider; UniRig default, AccuRIG optional
All rig backends return at least a `skeleton_json` consumed by the Blender
retargeter. AccuRIG is GUI-driven so it is an optional *import* adapter only, never
the default automated path.

### D5 — Canonical humanoid skeleton as the retarget target
`app/providers/_humanoid.py` defines one standard biped (the joints required by
SPEC §12). Rigging providers map onto it; the Blender retargeter builds the
armature from it. This avoids guessing skeleton conventions per run.

### D6 — White-model render uses Blender Workbench
Workbench gives a clean, fast, GPU-optional white-model look (studio light +
cavity) and a flat white-on-black matte for the mask — no path-tracing needed.
Depth/normal/openpose are optional; ComfyUI preprocessors can derive them from RGB.

### D7 — "Kimodo" / text-to-motion engine resolved on-host (OPEN)
No single unambiguous open release maps to the name "Kimodo". The `text2motion`
provider therefore drives a **configurable** engine command (`motion.engine_cmd`),
and the concrete model (a MoMask/MDM-family model or the chosen build) plus its
source skeleton (SMPL-X vs SOMA) is selected and pinned on the GPU host, recorded
back here. Until then the synthetic walk→stop→turn→wave motion is used. **This is
the main item to finalise on Colab.**

### D8 — Static ffmpeg in `tools/`
Blender bundles ffmpeg for MP4 encode; a separate static ffmpeg/ffprobe is fetched
into `tools/` (gitignored) for probing and long-video concat. Resolved via
`app/media.py` ($FFMPEG/$FFPROBE → PATH → tools/).
