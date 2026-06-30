"""AI Character Video Pipeline.

Local-orchestration + Colab/cloud-GPU execution framework that turns a single
2D character image (or a text prompt) into an AI-repainted character video.

The package is intentionally split so that:
  * the **orchestration** (state machine, caching, resume, CLI, Blender driver,
    ComfyUI client) runs anywhere, including an 8 GB laptop;
  * the **heavy GPU stages** (image->mesh, auto-rig, text->motion, video repaint)
    run wherever a real GPU is available -- locally if it fits, otherwise on
    Colab via `notebooks/run_pipeline_colab.ipynb`.

See SPEC.md and ARCHITECTURE.md at the repo root.
"""

__version__ = "0.1.0"
