# SPEC — AI Character Video Pipeline

## Goal
Given a single 2D character image (or a text prompt), produce an AI-repainted
character video whose **motion, posture, timing, camera move, on-screen size and
occlusion** come from a white-model reference render, and whose **appearance**
(face, clothing, scene, light, style) comes from a ComfyUI video-to-video model.

## User input
- Upload image (PNG/JPG/WebP), **or** a text prompt for image generation.
- Motion text + duration + fps + seed.
- Camera text (shot/movement).
- Render prompt + negative prompt + resolution + local/api mode.

## Stages, inputs → outputs
| Stage | In | Out | State |
|---|---|---|---|
| input | image or prompt | `input_image`, `image_normalized` | IMAGE_READY |
| gaussian | image | (optional) `gaussian_ply`, `turntable` | GAUSSIAN_READY |
| geometry | `image_normalized` | `mesh_raw` | MESH_READY |
| mesh_clean | `mesh_raw` | `mesh_clean`, `mesh_qc` | MESH_CLEANED |
| rigging | `mesh_clean` | `skeleton_json` (+`rig_fbx`) | RIGGED |
| motion | motion text | `motion_json` (+`motion_npz`) | MOTION_READY |
| retarget | mesh+skeleton+motion | `animated_blend`, `animated_glb` | RETARGETED |
| reference_render | `animated_blend` | `reference_rgb_mp4` (+depth/normal/mask), `camera_json` | REFERENCE_VIDEO_READY |
| ai_render | reference video + image + prompts | `ai_video_mp4` | AI_RENDER_READY |
| export | best final | `final_video` + report | EXPORTED |

## State transitions
Linear order in `app/state.py::STATE_ORDER`. `FAILED` is terminal-but-recoverable.
A *blockable* stage (gaussian, ai_render) may be skipped cleanly when its provider
is unavailable, without failing the job; it is retried on resume.

## Error types
- `ProviderUnavailable` — deps/models/hardware/server missing here. Recoverable;
  triggers synthetic fallback (if enabled) or clean block on blockable stages.
- `ProviderError` — provider ran but failed. Marks the job FAILED.
- Other exceptions — marked FAILED with traceback in the stage log.

## Recovery
`job.json` is persisted after every stage. Resume re-runs only stages that are not
`done` with existing outputs and unchanged config (content + provider-version hash).

## Acceptance (see `app/verify.py`)
Every expected artifact exists and is above a size floor; meshes re-import;
videos decode (ffprobe) with a plausible frame count/duration; final state past
CREATED. `verify` returns non-zero if any check fails.

## Non-goals
- Photoreal final look from the white model itself (that is ComfyUI's job).
- Using TripoSplat Gaussians as the animatable mesh (preview only).
- Manual steps in Blender/ComfyUI (everything is scripted/headless).
- Auto-calling paid APIs without user-provided keys.
