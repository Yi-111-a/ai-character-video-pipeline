# KNOWN FIXES

Running log of problems hit and the minimal fix applied.

### KF1 — verify size floor too strict for tiny JSON
- Symptom: `mesh_qc.json` (221 B) / `camera.json` (226 B) failed the 256 B floor.
- Fix: per-type floor in `app/verify.py` — 20 B for `.json`, 256 B otherwise.
- Verified: demo001 verify went 35/37 → 37/37.

### KF2 — blockable stage halted the run instead of continuing
- Symptom: `ai_render` unavailable (no ComfyUI) stopped before `export`, so no
  reference-only final video was produced locally.
- Fix: `app/engine.py` — blockable + `ProviderUnavailable` now logs `blocked` and
  *continues*; status stays `blocked` so resume retries it on a capable host.
- Verified: demo001 reaches EXPORTED locally; resume retries `ai_render`.

### KF3 — ffprobe not on PATH
- Symptom: `verify` could not decode-check MP4s; ffmpeg not installed system-wide.
- Fix: static ffmpeg/ffprobe fetched to `tools/`; `app/media.py` resolves
  $FFMPEG/$FFPROBE → PATH → `tools/`.
- Verified: ffprobe reports 72 frames / 3.0 s on the rendered video.

### KF4 — Blender OBJ importer swapped height<->depth (distorted mesh)
- Symptom: cleaned mesh came out 7 m wide × 9 m deep × 1.7 m, camera could not
  frame it. Raw OBJ was correct (1.26 × 0.30 × 1.64).
- Cause: `wm.obj_import` default `up_axis='Y'` rotated our Z-up OBJ, so height
  normalization measured the 0.30 m depth as "height" and scaled by ~5.7×.
- Fix: `blender/_bootstrap.py` imports OBJ with `up_axis='Z', forward_axis='Y'`.
- Verified: cleaned mesh now 1.30 × 1.70 × 0.31 m; full-body figure renders correctly.

### KF5 — camera framing (too close, then too far)
- Symptom: white-model framed only the torso (close), then a tiny speck (far).
- Cause: framed only frame-1 rest pose; and the distortion in KF4 inflated width.
- Fix: `render_reference.py` frames the **animation envelope** (bbox sampled over
  all frames) with FOV-based fit distance + margin; reduced synthetic forward
  travel 1.2→0.4 m. Verified: full body framed across the whole clip.

## Reference (anticipated GPU-host fixes)
- CUDA OOM on 3D/video: enable low-VRAM/flashvdm, lower octree/MC resolution,
  shape-only, move text encoder to CPU, segment video (see SPEC §10/§16).
- Windows build failures for model packages: prefer WSL2/Docker or Colab.
- Always pin dependency changes here with old→new + reason + error + result.
