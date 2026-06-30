# HANDOFF

## One-paragraph state
A local-orchestration + Colab-GPU pipeline. The orchestrator, Blender automation,
ComfyUI client, caching/resume and tests are **done and verified locally** — the
full pipeline runs to EXPORTED and produces a real white-model H.264 video with no
GPU and no downloads (synthetic providers, clearly labelled). The heavy GPU
providers (Hunyuan3D/TripoSR, UniRig, text-to-motion, ComfyUI video) are
**integrated behind the provider interface** and run on a GPU host; they have not
yet been validated on a real GPU.

## To continue (on Colab — the next session)
1. Open `notebooks/run_pipeline_colab.ipynb`; run setup cells (clone, install,
   download models per `MODEL_MANIFEST.yaml`).
2. Finalise the text-to-motion engine (DECISIONS D7): pick the model + source
   skeleton, set `motion.engine_cmd` and `providers.motion`, write a bone map in
   `configs/bone_maps/`, record the choice in DECISIONS.md.
3. Stand up a ComfyUI control-video workflow (Wan VACE / Fun Control), drop a real
   API-format graph into `workflows/comfyui/local_control_video.json` keeping the
   `{{...}}` placeholders, set the model in the checkpoint node.
4. `python -m app generate --config examples/demo.yaml` with real `providers.*`
   and a real `input.image`; then `python -m app verify`.
5. Copy proof to `evidence/e2e/` (final_report.json, reference + final video,
   contact sheet) and update CONTEXT.md / TASKS.md.

## Don't break
- `job.json` schema (engine resume depends on it).
- The `Provider` interface + `ProviderResult.synthetic` flag (honesty contract).
- `.gitignore` rules for `models/`, `runs/`, media (never commit weights).
