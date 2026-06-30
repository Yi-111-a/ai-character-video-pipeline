# CONTEXT — current state of the build

_Last updated: 2026-06-30._

## What works (verified on the dev laptop, no GPU)
- `python -m app doctor` — environment report → `evidence/environment/environment.json`.
- `python -m app generate --config examples/demo.yaml` — **full pipeline runs to
  EXPORTED** using synthetic providers + real headless Blender.
- Real white-model video produced: `runs/demo001/artifacts/final_video.mp4`
  (H.264, 512×384, 3.0 s, 72 frames — confirmed by ffprobe).
- `python -m app resume` / `stage --from` — caching + interrupt-recovery confirmed
  (completed stages CACHED, blocked `ai_render` retried).
- `python -m app verify --job-id demo001` — **37/37 checks pass**.
- `pytest` — **23 passed** (state machine, config, hashing, workflow params,
  provider selection/fallback, synthetic geometry/motion, media segment plan).

## Environment (dev machine)
- Windows 11, Python 3.11.9, RTX 4060 Laptop **8 GB** (~7 GB free), 15.7 GB RAM.
- Blender 4.5.10 LTS portable at
  `C:\tmp\blender-4.5.10-portable\blender-4.5.10-windows-x64\blender.exe`.
- ffmpeg/ffprobe static build in `tools/` (gitignored).
- gh CLI authenticated as `Yi-111-a`.

## What is integrated but NOT yet validated on a real GPU
- `geometry: hunyuan3d` / `triposr` — real inference code, runs on Colab.
- `rigging: unirig` — CLI integration, needs UniRig on host.
- `motion: text2motion` — driven by `motion.engine_cmd`; engine TBD (see DECISIONS D7).
- `ai_render: local_control_video` — ComfyUI client is real; needs a running
  ComfyUI + a control-video workflow + model on the host.

## Failure point / next step
- Finalise the text-to-motion engine + ComfyUI control-video workflow on Colab
  (D7). Then run the real end-to-end and capture evidence to `evidence/e2e/`.

## Key commands
```
python -m app doctor
python -m app generate --config examples/demo.yaml --job-id demo001
python -m app verify  --job-id demo001
python -m app stage   --job-id demo001 --from ai_render   # after ComfyUI is up
pytest
```

## Key paths
- Orchestrator: `app/` ; Blender: `blender/` ; ComfyUI client: `app/providers/comfyui.py`
- Run outputs: `runs/<job_id>/` ; Job state: `runs/<job_id>/job.json`
- Colab runner: `notebooks/run_pipeline_colab.ipynb`
