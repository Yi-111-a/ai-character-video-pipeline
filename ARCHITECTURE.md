# ARCHITECTURE

## Two execution tiers
- **Orchestrator (anywhere)** — `app/`: state machine, engine (cache/resume),
  stages, provider registry, CLI, doctor, Blender driver, ComfyUI client.
- **Heavy GPU providers (GPU host / Colab)** — real image→mesh, auto-rig,
  text→motion, video repaint. Imported lazily; gated by `available()`.

The same code runs in both tiers. On a non-GPU host, providers report unavailable
and the engine substitutes the clearly-labelled **synthetic** provider (if
`orchestrator.allow_synthetic_fallback`), so orchestration + Blender always run.

## Key seams
- **Provider interface** (`app/providers/base.py`): every capability is a
  `Provider` with `kind`, `name`, `version()`, `available()`, `run(ctx)`. Stages
  depend only on this; concrete tools register via `@register_provider`. Adding a
  new rig/mesh/motion/video backend = one new provider class, no other changes.
- **StageContext**: the single object passed to a provider — job id, config,
  mutable artifact map, scratch dir, models dir, logger.
- **ProviderResult**: artifacts (logical name → path) + metadata + `synthetic`
  flag. The engine merges artifacts into the job and records the rest.
- **Selection + fallback** (`app/providers/select.py`): config picks the provider;
  if unavailable, synthetic fallback (labelled) or a clear error.

## Engine (`app/engine.py`)
Iterates `STAGES`; per stage: check cache → build context → run → on success
merge artifacts, advance state, persist `job.json`; on `ProviderUnavailable`
either fall back, skip (blockable) or fail; on other error fail with traceback.
Logs go to `runs/<job>/logs/<stage>.log`.

## Blender (`blender/`)
Headless scripts driven by `app/backends/blender_runner.py`
(`blender --background --factory-startup --python <script> -- <args>`):
`clean_mesh.py` (cleanup+QC), `retarget_motion.py` (build armature from the
canonical skeleton, skin, bake motion), `render_reference.py` (Workbench
white-model RGB + mask + camera.json).

## ComfyUI (`app/providers/comfyui.py`)
Real REST client: health, `/object_info` (missing-node detection), `/prompt`,
`/history` polling, `/view` download. Workflow JSON uses `{{param}}` placeholders
substituted by `app/workflow_params.py`.

## Data model
`runs/<job_id>/job.json` holds state, artifacts, and a per-stage record
(status, timing, provider+version, synthetic flag, outputs, metadata, config hash).
