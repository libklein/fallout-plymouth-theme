#!/usr/bin/env python3
"""
Generate an optimized animated preview GIF (`docs/preview.gif`) from a built
`fallout-pipboy` theme directory for embedding in README.md.
"""

from __future__ import annotations

import argparse
import subprocess
import tempfile
from pathlib import Path
from PIL import Image


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate docs/preview.gif from built theme")
    parser.add_argument("--theme", type=Path, default=Path("build/fallout-pipboy"))
    parser.add_argument("--out", type=Path, default=Path("docs/preview.gif"))
    parser.add_argument("--width", type=int, default=640, help="Output GIF width (16:9)")
    args = parser.parse_args()

    p1 = sorted(args.theme.glob("progress-*.png"))
    p2 = sorted(args.theme.glob("startup-animation-*.png"))
    if not p1 or not p2:
        raise SystemExit(f"Built theme not found in {args.theme}. Run: python3 scripts/build.py")

    w = args.width
    h = int(round(w * 9 / 16))
    args.out.parent.mkdir(parents=True, exist_ok=True)

    # Compose 16:9 black frames at 15 FPS:
    # - Phase 1: every 2nd frame (~52 frames -> ~3.5s snappy preview of Act 1 + Act 2)
    # - Phase 2: every 2nd frame (~71 frames -> ~4.7s original Vault Boy thumbs-up)
    # Total: ~8.2s smooth looping GIF
    selected = p1[::2] + p2[::2]

    with tempfile.TemporaryDirectory(prefix="pipboy-gif-") as tmp:
        tmp_path = Path(tmp)
        for idx, src in enumerate(selected):
            im = Image.open(src).convert("RGB")
            # Scale down to fit cleanly inside 16:9 preview canvas
            scale = min((w * 0.88) / im.width, (h * 0.90) / im.height, 1.0)
            # Keep Vault Boy nicely sized relative to Phase 1
            if src.name.startswith("startup-animation-"):
                scale = (h * 0.56) / im.height
            nw = max(1, int(round(im.width * scale)))
            nh = max(1, int(round(im.height * scale)))
            resized = im.resize((nw, nh), Image.Resampling.LANCZOS)
            canvas = Image.new("RGB", (w, h), (0, 0, 0))
            canvas.paste(resized, ((w - nw) // 2, (h - nh) // 2))
            canvas.save(tmp_path / f"f-{idx:04d}.png")

        palette = tmp_path / "palette.png"
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-framerate", "15",
                "-i", str(tmp_path / "f-%04d.png"),
                "-vf", "palettegen=max_colors=32:stats_mode=diff",
                str(palette),
            ],
            check=True,
        )
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-framerate", "15",
                "-i", str(tmp_path / "f-%04d.png"),
                "-i", str(palette),
                "-lavfi", "paletteuse=dither=none",
                str(args.out),
            ],
            check=True,
        )

    size_kb = args.out.stat().st_size / 1024
    print(f"Generated {args.out} ({w}x{h}, {len(selected)} frames @ 15 FPS, {size_kb:.1f} KiB)")


if __name__ == "__main__":
    main()
