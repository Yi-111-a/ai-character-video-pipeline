# TEST MATRIX

## Unit (pytest — 23 passing)
| Area | Test | Status |
|---|---|---|
| State machine | `test_state.py` | PASS |
| Config load/merge/dotted | `test_config.py` | PASS |
| Input hashing / cache key | `test_hashing.py` | PASS |
| Workflow param substitution | `test_workflow_params.py` | PASS |
| Provider registry + fallback | `test_providers.py` | PASS |
| Synthetic geometry/motion output | `test_providers.py` | PASS |
| Long-video segment plan | `test_media.py` | PASS |

## Integration (real external tools, local)
| Area | How | Status |
|---|---|---|
| Blender mesh clean | `generate` → `mesh_qc.json` | PASS |
| Blender retarget (armature+skin+bake) | `generate` → `retarget_report.json` | PASS |
| Blender white-model render | `generate` → `reference_rgb.mp4` | PASS |
| ffprobe decode of output | `verify` (ffprobe) | PASS |
| ComfyUI health/submit | needs running ComfyUI | PENDING (host) |
| Hunyuan3D / TripoSR / UniRig / text-motion min inference | needs GPU | PENDING (Colab) |

## End-to-end
| Case | Scope | Status |
|---|---|---|
| Synthetic E2E: image→mesh→rig→motion→retarget→white-model→export | local, no GPU | PASS (demo001, 37/37) |
| Real E2E incl. ComfyUI AI video | GPU host | PENDING (Colab) |

Run: `pytest` ; `python -m app generate --config examples/demo.yaml --job-id demo001` ; `python -m app verify --job-id demo001`.
