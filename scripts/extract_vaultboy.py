#!/usr/bin/env python3
"""
Extract and deduplicate vector Vault Boy SVG keyframes from a Fallout 4 Pip-Boy
boot reference video (`10.65s`–`15.35s` @ 30 FPS).

Outputs:
  - assets/vaultboy/frame-000.svg ... (monochrome `#ffffff` paths, tinted at build time)
  - assets/vaultboy/timeline.json     (30 FPS playback sequence mapping frame -> SVG filename)
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image, ImageChops, ImageFilter


def extract_raw_frames(video: Path, start: float, duration: float, fps: int, out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-ss", f"{start:.3f}",
            "-t", f"{duration:.3f}",
            "-i", str(video),
            "-vf", f"fps={fps}",
            str(out_dir / "raw-%04d.png"),
        ],
        check=True,
    )
    return sorted(out_dir.glob("raw-*.png"))


def descanline_crop(src: Path) -> Image.Image:
    """Crop Vault Boy region and normalize per-row baked CRT scanlines."""
    im = Image.open(src).convert("RGB")
    vb = im.crop((515, 228, 765, 488))  # 250x260 Vault Boy (excluding blurry caption)
    g = vb.split()[1]
    w, h = g.size
    px = g.load()

    row_means: list[float | None] = []
    for y in range(h):
        vals = [px[x, y] for x in range(w) if px[x, y] > 30]
        row_means.append(sum(vals) / len(vals) if len(vals) >= 8 else None)

    descan = Image.new("L", (w, h))
    dpx = descan.load()
    for y in range(h):
        if row_means[y] is None:
            gain = 1.0
        else:
            neigh = [row_means[yy] for yy in range(max(0, y - 3), min(h, y + 4)) if row_means[yy] is not None]
            target = max(neigh) if neigh else row_means[y]
            gain = min(1.85, target / max(1.0, row_means[y]))
        for x in range(w):
            dpx[x, y] = min(255, int(round(px[x, y] * gain)))
    return descan


def vectorize_frame(descan: Image.Image, svg_out: Path, tmp_dir: Path, tag: str) -> None:
    """Trace de-scanlined grayscale Vault Boy into a clean monochrome SVG."""
    w, h = descan.size
    hi = descan.resize((w * 4, h * 4), Image.Resampling.BICUBIC)
    hi = hi.filter(ImageFilter.UnsharpMask(radius=2.0, percent=140, threshold=3))
    bw = hi.point(lambda v: 0 if v >= 92 else 255).convert("1")

    pbm = tmp_dir / f"{tag}.pbm"
    bw.save(pbm)
    subprocess.run(
        [
            "potrace", str(pbm), "-s", "-o", str(svg_out),
            "--turdsize", "10", "--alphamax", "1.0", "--opttolerance", "0.25",
        ],
        check=True,
    )
    # Strip verbose potrace metadata comment and use #ffffff fill so build.py can tint to any color
    svg = svg_out.read_text(encoding="utf-8")
    svg = re.sub(r"<metadata>.*?</metadata>\s*", "", svg, flags=re.S)
    svg = svg.replace('fill="#000000"', 'fill="#ffffff"')
    svg_out.write_text(svg, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract deduplicated Vault Boy SVG keyframes from video")
    parser.add_argument("--video", type=Path, default=Path("Fallout 4 Pip-boy sfx [xTvducynPKQ].mkv"))
    parser.add_argument("--out", type=Path, default=Path("assets/vaultboy"))
    parser.add_argument("--diff-pixels", type=int, default=260, help="Changed-pixel threshold to emit a new keyframe")
    args = parser.parse_args()

    if not args.video.exists():
        raise SystemExit(f"Reference video not found: {args.video}")

    if args.out.exists():
        shutil.rmtree(args.out)
    args.out.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="vb-extract-") as tmp:
        tmp_path = Path(tmp)
        raw_frames = extract_raw_frames(args.video, start=10.65, duration=4.70, fps=30, out_dir=tmp_path / "raw")

        # De-scanline all frames and deduplicate near-identical consecutive poses
        print(f"Analyzing {len(raw_frames)} frames for unique Vault Boy poses...")
        keyframes: list[tuple[str, Image.Image]] = []
        timeline: list[str] = []
        prev_descan: Image.Image | None = None
        cur_name = ""

        for src in raw_frames:
            cur = descanline_crop(src)
            is_new = False
            if prev_descan is None:
                is_new = True
            else:
                diff = ImageChops.difference(prev_descan, cur)
                changed = sum(diff.histogram()[28:])
                if changed >= args.diff_pixels:
                    is_new = True

            if is_new:
                cur_name = f"frame-{len(keyframes):03d}.svg"
                keyframes.append((cur_name, cur))
                prev_descan = cur
            timeline.append(cur_name)

        print(f"Vectorizing {len(keyframes)} unique keyframes (covering {len(timeline)} frames @ 30 FPS)...")
        workers = max(1, min(8, os.cpu_count() or 4))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futs = [
                pool.submit(vectorize_frame, img, args.out / name, tmp_path, name.removesuffix(".svg"))
                for name, img in keyframes
            ]
            for f in futs:
                f.result()

        manifest = {
            "fps": 30,
            "source_size": [250, 260],
            "unique_keyframes": len(keyframes),
            "frames": timeline,
        }
        (args.out / "timeline.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    total_kb = sum(f.stat().st_size for f in args.out.iterdir()) / 1024
    print(f"Done! Wrote {len(keyframes)} SVGs + timeline.json to {args.out}/ ({total_kb:.1f} KiB total)")


if __name__ == "__main__":
    main()
