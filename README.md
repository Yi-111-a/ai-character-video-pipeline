# AI Character Video Pipeline

Turn **one 2D character image** (or a text prompt) into an **AI-repainted character
video**, through a fully scripted pipeline:

```
image ─▶ 3D mesh ─▶ clean ─▶ auto-rig ─▶ text→motion ─▶ retarget
      ─▶ white-model reference video ─▶ ComfyUI video-to-video ─▶ final MP4
```

The white-model video is **not** the final picture. It carries the *motion,
posture, timing, camera move, on-screen size and occlusion* into a video model;
the final look (face, clothing, scene, lighting, style) is produced by ComfyUI.

## Design: local orchestrator + GPU stages on Colab

Heavy GPU stages (image→mesh, auto-rig, text→motion, video repaint) need a real
GPU. The orchestration (state machine, caching, resume, Blender, ComfyUI client)
runs anywhere — including an 8 GB laptop. So:

- **Run the whole thing on Colab** with `notebooks/run_pipeline_colab.ipynb`
  (a real T4/L4/A100 GPU), **or**
- **Run locally** where every heavy stage falls back to a clearly-labelled
  **synthetic** provider, so the full orchestration + Blender white-model render
  works with **no GPU and no downloads** (great for development and CI).

Synthetic output is always flagged `synthetic: true` in `job.json` — it is never
passed off as a real model result.

## Quick start (local, no GPU, no model downloads)

```bash
# 1. install light deps + external tools (Blender, ffmpeg)
python -m venv .venv && . .venv/Scripts/activate   # (Linux: source .venv/bin/activate)
pip install -r requirements.txt
#   Windows: .\scripts\install.ps1     Linux: bash scripts/install.sh

# 2. check the environment
python -m app doctor

# 3. run the full pipeline end-to-end (synthetic providers + real Blender render)
python -m app generate --config examples/demo.yaml --job-id demo001

# 4. validate the outputs
python -m app verify --job-id demo001
```

Output: `runs/demo001/artifacts/final_video.mp4` (a real white-model H.264 clip;
on a GPU host with ComfyUI this becomes the AI-repainted video).

## Run on a real GPU (Colab)

Open `notebooks/run_pipeline_colab.ipynb` in Colab, run the cells: it clones this
repo, installs `requirements-colab.txt` + the model packages, downloads models per
`MODEL_MANIFEST.yaml`, sets `providers.*` to the real models, and runs
`python -m app generate`. Models download **on Colab**, never into git.

## CLI

```bash
python -m app doctor                                  # environment report
python -m app install-models [--only NAME ...]        # download models (manifest)
python -m app generate --config examples/demo.yaml    # full run
python -m app resume  --job-id ID                     # resume after interruption
python -m app stage   --job-id ID --from ai_render    # re-run from a stage
python -m app verify  --job-id ID                     # acceptance checks
python -m app list-providers                           # providers + availability
```

## Selecting real providers

Edit your config (`configs/default.yaml` or your own):

```yaml
providers:
  geometry: hunyuan3d        # or triposr ; synthetic off-GPU
  rigging:  unirig           # synthetic off-GPU
  motion:   text2motion      # set motion.engine_cmd ; synthetic off-GPU
  ai_render: local_control_video   # needs a running ComfyUI + a control-video workflow
```

`orchestrator.allow_synthetic_fallback: true` makes any unavailable provider fall
back to synthetic (clearly labelled). Set it to `false` to require real models.

## Layout

```
app/         orchestrator: state machine, engine, stages, providers, CLI, doctor
blender/     headless Blender scripts (mesh clean, retarget, white-model render)
workflows/   ComfyUI workflow templates (with {{param}} placeholders)
configs/     default config, examples, bone maps
notebooks/   Colab runner
tests/       unit + integration tests
evidence/    environment + run reports (media gitignored)
runs/        per-job artifacts (gitignored)
models/      downloaded weights (gitignored)
```

See `SPEC.md`, `ARCHITECTURE.md`, `DECISIONS.md` and `KNOWN_FIXES.md` for detail.

## Status

Implemented and verified end-to-end locally (image→mesh→clean→rig→motion→retarget
→white-model MP4) with resume/caching and a passing test suite. The real GPU
providers (Hunyuan3D / TripoSR / UniRig / text-to-motion / ComfyUI video) are
integrated behind the provider interface and run on the GPU host; see
`CONTEXT.md` for exactly what has been validated where.
