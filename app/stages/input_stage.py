"""Input stage: obtain a normalized character image (SPEC.md s.9).

Modes:
  * ``upload``   -> use the provided ``input.image`` file.
  * ``generate`` -> call the configured image provider (kind='image').
  * else / no image + synthetic fallback -> write a clearly-labelled placeholder
    so the orchestration can be exercised without assets (the synthetic geometry
    provider ignores the pixels anyway).

Then it produces ``image_normalized`` (background removed if ``rembg`` is present,
otherwise a copy) for the downstream geometry stage.
"""
from __future__ import annotations

import shutil
from pathlib import Path

from ..providers.base import ProviderResult, StageContext
from ..providers.select import select_provider


def _placeholder_image(path: Path, text: str) -> None:
    try:
        from PIL import Image, ImageDraw
        img = Image.new("RGB", (768, 1024), (90, 110, 140))
        d = ImageDraw.Draw(img)
        d.rectangle([184, 200, 584, 900], outline=(230, 230, 230), width=6)
        d.text((210, 40), text, fill=(240, 240, 240))
        img.save(path)
    except Exception:
        # Last-resort: a tiny valid PNG via stdlib zlib.
        import struct, zlib
        w = h = 8
        raw = b"".join(b"\x00" + bytes((50, 60, 80)) * w for _ in range(h))
        def chunk(typ, data):
            c = typ + data
            return struct.pack(">I", len(data)) + c + struct.pack(">I", zlib.crc32(c))
        png = (b"\x89PNG\r\n\x1a\n"
               + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
               + chunk(b"IDAT", zlib.compress(raw))
               + chunk(b"IEND", b""))
        path.write_bytes(png)


def _normalize(src: Path, dst: Path, log) -> bool:
    """Background-remove + RGBA normalize. Returns True if rembg ran for real."""
    try:
        from rembg import remove  # lazy, heavy-ish
        from PIL import Image
        img = Image.open(src).convert("RGBA")
        out = remove(img)
        out.save(dst)
        log("[input] background removed via rembg")
        return True
    except Exception as e:
        shutil.copy(src, dst)
        log(f"[input] rembg unavailable ({type(e).__name__}); copied image as-is")
        return False


def run(ctx: StageContext) -> ProviderResult:
    cfg = ctx.config
    mode = cfg.input_mode
    synthetic = False
    img_path = cfg.get("input.image")

    if mode == "generate" and not (img_path and Path(img_path).exists()):
        sel = select_provider(cfg, "image", "image")
        ctx.log(f"[input] image provider: {sel.reason}")
        res = sel.provider.run(ctx)
        res.merge_into(ctx.artifacts)
        src = Path(ctx.require("input_image"))
        synthetic = res.synthetic
    elif img_path and Path(img_path).exists():
        src = ctx.workdir / ("input" + Path(img_path).suffix)
        shutil.copy(img_path, src)
        ctx.artifacts["input_image"] = str(src)
        ctx.log(f"[input] uploaded image: {img_path}")
    else:
        if not cfg.allow_synthetic_fallback:
            raise FileNotFoundError(
                f"input.image not found ({img_path!r}) and synthetic fallback off.")
        src = ctx.workdir / "input_placeholder.png"
        _placeholder_image(src, "SYNTHETIC PLACEHOLDER")
        ctx.artifacts["input_image"] = str(src)
        synthetic = True
        ctx.log("[input] no image supplied; wrote SYNTHETIC PLACEHOLDER")

    norm = ctx.workdir / "image_normalized.png"
    real_rembg = _normalize(src, norm, ctx.log)
    ctx.artifacts["image_normalized"] = str(norm)

    return ProviderResult(
        artifacts={"input_image": ctx.artifacts["input_image"],
                   "image_normalized": str(norm)},
        metadata={"mode": mode, "rembg": real_rembg, "size_bytes": norm.stat().st_size},
        provider="input", version="input-1.0", synthetic=synthetic,
    )
