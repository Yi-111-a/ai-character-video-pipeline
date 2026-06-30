# TASKS

Status: TODO / DOING / BLOCKED / VERIFYING / DONE.
A task is DONE only with test or run evidence.

## Harness / orchestration
- [DONE] Repo structure + harness docs — evidence: this tree.
- [DONE] State machine + engine (cache/resume/persist) — evidence: `pytest`, resume run in CONTEXT.
- [DONE] Provider interface + registry + synthetic fallback — evidence: `test_providers.py`.
- [DONE] CLI (doctor/generate/resume/stage/verify/install-models/list-providers) — evidence: runs above.
- [DONE] doctor env report — evidence: `evidence/environment/environment.json`.
- [DONE] Acceptance/verify — evidence: 37/37 on demo001.

## Assets / geometry (subagent B)
- [DONE] input stage (upload / generate / placeholder + normalize) — evidence: demo001.
- [DONE] geometry providers: synthetic + hunyuan3d + triposr (real code) — evidence: registry test.
- [DONE] Blender mesh clean + QC — evidence: `mesh_qc.json` on demo001.
- [BLOCKED] real Hunyuan3D/TripoSR inference — needs GPU host (Colab).
- [TODO] gaussian/TripoSplat preview provider (optional).

## Rigging / motion (subagent C)
- [DONE] uniform RiggingProvider; synthetic + unirig + accurig adapter — evidence: registry test.
- [DONE] synthetic motion (walk→stop→turn→wave) — evidence: `test_providers.py`.
- [DONE] Blender retarget (build armature, skin, bake) — evidence: `retarget_report.json` on demo001.
- [BLOCKED] real UniRig + real text-to-motion engine — needs GPU host (see DECISIONS D7).
- [TODO] bone map config `configs/bone_maps/` for the chosen real source skeleton.

## Render / ComfyUI (subagent D)
- [DONE] Blender white-model render (RGB + mask + camera.json) — evidence: `final_video.mp4` (ffprobe).
- [DONE] ComfyUI client + workflow param substitution — evidence: `test_workflow_params.py`.
- [DONE] long-video segment planner + ffmpeg concat — evidence: `test_media.py`.
- [BLOCKED] real video-to-video repaint — needs ComfyUI + control-video model on host.
- [TODO] depth/normal/openpose passes in Blender (optional).

## Integration / E2E (subagent E)
- [DONE] local synthetic E2E to EXPORTED + verify — evidence: demo001.
- [BLOCKED] real GPU E2E (image→…→AI video) — to run on Colab next.
