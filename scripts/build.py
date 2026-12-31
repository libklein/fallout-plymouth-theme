#!/usr/bin/env python3
"""
Build script for the Fallout 4 Pip-Boy 3000 Mk IV Plymouth `two-step` theme.

Renders the entire theme from vector SVG keyframes (`assets/vaultboy/`) and
open-licensed TTF fonts (`assets/fonts/`) — no video file required.

Examples:
  uv run scripts/build.py
  uv run scripts/build.py --resolution 4k
  uv run scripts/build.py --resolution 1440p --color amber
  uv run scripts/build.py --scale 1.25 --font assets/fonts/VT323-Regular.ttf
  uv run scripts/build.py --resolution 1080p --tarball dist/fallout-pipboy-1080p.tar.gz
"""

from __future__ import annotations

import argparse
import io
import json
import math
import shutil
import tarfile
from pathlib import Path
import resvg_py
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

REPO_ROOT = Path(__file__).resolve().parent.parent

RESOLUTION_SCALES: dict[str, float] = {
    "720p": 0.75,
    "1080p": 1.0,
    "1440p": 1.35,
    "4k": 1.8,
}

COLOR_PRESETS: dict[str, str] = {
    "green": "#19e619",   # Fallout 4 Pip-Boy 3000 Mk IV default phosphor green
    "amber": "#ffb624",   # Power Armor / classic amber CRT
    "blue": "#5ec8ff",    # Vault-Tec / cyan phosphor
    "white": "#e6ffe6",   # Monochrome white CRT
}

HEX_LINES = [
    "0x0000A4 0x0000000000000000 1 0 0x000009 0x00000000000E003D CPU0",
    "starting EFI0 0x0000A4 0x0000000000000000 1 0 0x0000A4",
    "0x0000000000000000 start memory discovery0 0x0000A4 0x0000000000000000",
    "1 0 0x0000A4 0x0000000000000000 start memory discovery 0 0x0000A4",
    "0x0000000000000000 1 0 0x000014 0x0000000000000000 CPU0 starting cell",
    "relocation0 0x0000A4 0x0000000000000000 1 0 0x000009",
    "0x0000000000000000 CPU0 launch EFI0 0x0000A4 0x0000000000000000 1 0",
    "0x000009 0x00000000000E003D CPU0 starting EFI0 0x0000A4",
    "0x0000000000000000 1 0 0x0000A4 0x0000000000000000 start memory",
    "discovery0 0x0000A4 0x0000000000000000 1 0 0x0000A4 0x0000000000000000",
]

PIPOS_BANNER = "**************** PIP-OS(R) V7.1.0.8 ****************"
PIPOS_LINES = [
    "COPYRIGHT 2075 ROBCO(R)",
    "LOADER V1.1",
    "EXEC VERSION 41.10",
    "64k RAM SYSTEM",
    "38911 BYTES FREE",
    "NO HOLOTAPE FOUND",
    "LOAD ROM(1): DEITRIX 303",
]


def parse_color(value: str) -> tuple[int, int, int]:
    hex_str = COLOR_PRESETS.get(value.lower(), value).lstrip("#")
    if len(hex_str) != 6:
        raise SystemExit(f"Invalid color '{value}'. Use a preset ({', '.join(COLOR_PRESETS)}) or #RRGGBB.")
    return (int(hex_str[0:2], 16), int(hex_str[2:4], 16), int(hex_str[4:6], 16))


def rgb_hex(rgb: tuple[int, int, int]) -> str:
    return f"0x{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}"


def scale_rgb(rgb: tuple[int, int, int], factor: float) -> tuple[int, int, int]:
    return (
        min(255, max(0, int(round(rgb[0] * factor)))),
        min(255, max(0, int(round(rgb[1] * factor)))),
        min(255, max(0, int(round(rgb[2] * factor)))),
    )


def render_manifest(primary: tuple[int, int, int], scale: float) -> str:
    track = scale_rgb(primary, 0.18)
    pb_w = int(round(440 * scale))
    pb_h = max(10, int(round(14 * scale)))
    font_sz = max(10, int(round(12 * scale)))
    title_sz = max(18, int(round(22 * scale)))
    mono_sz = max(9, int(round(11 * scale)))

    return f"""[Plymouth Theme]
Name=Fallout 4 Pip-Boy 3000 Mk IV
Description=Authentic Fallout 4 Pip-Boy boot sequence using Plymouth two-step
ModuleName=two-step

[two-step]
Font=Monospace {font_sz}
TitleFont=Monospace Bold {title_sz}
MonospaceFont=Monospace {mono_sz}
ImageDir=/usr/share/plymouth/themes/fallout-pipboy
HorizontalAlignment=.5
VerticalAlignment=.5
DialogHorizontalAlignment=.5
DialogVerticalAlignment=.52
TitleHorizontalAlignment=.5
TitleVerticalAlignment=.38
ProgressBarHorizontalAlignment=.5
ProgressBarVerticalAlignment=.62
ProgressBarWidth={pb_w}
ProgressBarHeight={pb_h}
BackgroundStartColor=0x000000
BackgroundEndColor=0x000000
ProgressBarBackgroundColor={rgb_hex(track)}
ProgressBarForegroundColor={rgb_hex(primary)}
ConsoleLogBackgroundColor=0x000000
ConsoleLogTextColor={rgb_hex(primary)}
ProgressFunction=linear
MessageBelowAnimation=true
Transition=none
TransitionDuration=0.0

[boot-up]
UseAnimation=true
UseEndAnimation=true
UseFirmwareBackground=false

[shutdown]
UseAnimation=false
UseEndAnimation=true
UseFirmwareBackground=false

[reboot]
UseAnimation=false
UseEndAnimation=true
UseFirmwareBackground=false

[updates]
SuppressMessages=true
UseAnimation=false
UseEndAnimation=false
UseProgressBar=true
ProgressBarShowPercentComplete=true
Title=PIP-OS(R) V7.1.0.8 UPDATE
SubTitle=DO NOT POWER OFF PIP-BOY UNIT

[system-upgrade]
SuppressMessages=true
UseAnimation=false
UseEndAnimation=false
UseProgressBar=true
ProgressBarShowPercentComplete=true
Title=PIP-OS(R) SYSTEM UPGRADE
SubTitle=DO NOT POWER OFF PIP-BOY UNIT

[firmware-upgrade]
SuppressMessages=true
UseAnimation=false
UseEndAnimation=false
UseProgressBar=true
ProgressBarShowPercentComplete=true
Title=ROBCO(R) BIOS EEPROM FLASH
SubTitle=DO NOT INTERRUPT POWER

[system-reset]
SuppressMessages=true
UseAnimation=false
UseEndAnimation=false
UseProgressBar=true
ProgressBarShowPercentComplete=true
Title=PIP-OS(R) FACTORY RESET
SubTitle=DO NOT POWER OFF PIP-BOY UNIT
"""


def make_scanline_mask(width: int, height: int, pitch: int = 4, dark_factor: float = 0.45) -> Image.Image:
    mask = Image.new("L", (width, height), 255)
    d = ImageDraw.Draw(mask)
    dim = int(round(255 * dark_factor))
    line_w = max(1, pitch // 4)
    for y in range(1, height, pitch):
        d.line([(0, y), (width, y)], fill=dim, width=line_w)
    return mask


def finish_crt_frame(
    layer: Image.Image,
    scanline_mask: Image.Image | None,
    glow_radius: float,
    colors: int = 16,
) -> Image.Image:
    glow = layer.filter(ImageFilter.GaussianBlur(radius=glow_radius)).point(lambda v: int(v * 0.46))
    combined = ImageChops.lighter(layer, glow)

    if scanline_mask is not None:
        r, g, b = combined.split()
        combined = Image.merge(
            "RGB",
            (
                ImageChops.multiply(r, scanline_mask),
                ImageChops.multiply(g, scanline_mask),
                ImageChops.multiply(b, scanline_mask),
            ),
        )
    return combined.quantize(colors=colors, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)


def render_phase1(
    out_dir: Path,
    font_path: Path,
    primary: tuple[int, int, int],
    scale: float,
    scanlines: bool,
) -> int:
    """Render Phase 1 (progress-000.png..progress-102.png): EFI hex dump + PIP-OS V7.1.0.8."""
    w = int(round(760 * scale))
    h = int(round(680 * scale))
    pitch = max(3, int(round(4 * scale)))
    scanline_mask = make_scanline_mask(w, h, pitch=pitch) if scanlines else None
    glow_r = max(1.2, 1.8 * scale)

    font_hex = ImageFont.truetype(str(font_path), max(12, int(round(19 * scale))))
    font_banner = ImageFont.truetype(str(font_path), max(14, int(round(24 * scale))))
    font_body = ImageFont.truetype(str(font_path), max(16, int(round(26 * scale))))

    bright = scale_rgb(primary, 1.25)
    total_frames = 103
    act1_frames = 36
    banner_frames = 12
    typing_frames = 38
    hold_frames = 8
    scroll_frames = 9

    total_body_chars = sum(len(line) for line in PIPOS_LINES)
    hex_line_h = int(round(24 * scale))
    body_line_h = int(round(34 * scale))
    banner_y = int(round(32 * scale))
    body_x = int(round(38 * scale))
    body_y = int(round(165 * scale))
    hex_x = int(round(14 * scale))
    cur_w = max(8, int(round(13 * scale)))
    cur_h = max(14, int(round(22 * scale)))

    for i in range(total_frames):
        layer = Image.new("RGB", (w, h), (0, 0, 0))
        d = ImageDraw.Draw(layer)

        if i < act1_frames - 1:
            scroll_rows = i * 2
            visible_rows = min(29, (i + 1) * 5)
            start_y = h - visible_rows * hex_line_h
            for r in range(visible_rows):
                line = HEX_LINES[(scroll_rows + r) % len(HEX_LINES)]
                d.text((hex_x, start_y + r * hex_line_h), line, font=font_hex, fill=primary)
        elif i == act1_frames - 1:
            pass
        elif i < act1_frames + banner_frames:
            local = i - act1_frames
            chars = max(1, int(round(((local + 1) / banner_frames) * len(PIPOS_BANNER))))
            bbox = d.textbbox((0, 0), PIPOS_BANNER, font=font_banner)
            bx = (w - (bbox[2] - bbox[0])) // 2
            d.text((bx, banner_y), PIPOS_BANNER[:chars], font=font_banner, fill=primary)
        else:
            local = i - (act1_frames + banner_frames)
            if local < typing_frames:
                chars = int(round(((local + 1) / typing_frames) * total_body_chars))
                scroll_y = 0
                show_cursor = True
            elif local < typing_frames + hold_frames:
                chars = total_body_chars
                scroll_y = 0
                show_cursor = ((local - typing_frames) // 2) % 2 == 0
            else:
                out_idx = local - (typing_frames + hold_frames)
                out_p = (out_idx + 1) / scroll_frames
                chars = total_body_chars
                scroll_y = -int(round(out_p * (body_y + len(PIPOS_LINES) * body_line_h + int(round(60 * scale)))))
                show_cursor = False

            bbox = d.textbbox((0, 0), PIPOS_BANNER, font=font_banner)
            bx = (w - (bbox[2] - bbox[0])) // 2
            d.text((bx, banner_y + scroll_y), PIPOS_BANNER, font=font_banner, fill=primary)

            rem = chars
            cur_x, cur_y = body_x, body_y + scroll_y
            for row_idx, line in enumerate(PIPOS_LINES):
                if rem <= 0:
                    break
                shown = line[:rem]
                yy = body_y + row_idx * body_line_h + scroll_y
                d.text((body_x, yy), shown, font=font_body, fill=primary)
                lbox = d.textbbox((body_x, yy), shown, font=font_body)
                cur_x = lbox[2] + max(2, int(round(3 * scale)))
                cur_y = yy
                rem -= len(line)

            if show_cursor:
                cy0 = cur_y + int(round(3 * scale))
                d.rectangle([cur_x, cy0, cur_x + cur_w, cy0 + cur_h], fill=bright)

        out_img = finish_crt_frame(layer, scanline_mask, glow_radius=glow_r, colors=16)
        out_img.save(out_dir / f"progress-{i:03d}.png", format="PNG", optimize=True)

    return total_frames


def render_phase2_vaultboy(
    out_dir: Path,
    vaultboy_dir: Path,
    font_path: Path,
    primary: tuple[int, int, int],
    scale: float,
    scanlines: bool,
) -> int:
    """Render Phase 2 (startup-animation-0001.png..) from deduplicated vector SVG keyframes."""
    timeline_path = vaultboy_dir / "timeline.json"
    if not timeline_path.exists():
        raise SystemExit(f"Missing Vault Boy timeline: {timeline_path}")

    timeline = json.loads(timeline_path.read_text(encoding="utf-8"))
    frames: list[str] = timeline["frames"]
    unique_names = sorted(set(frames))

    cw = int(round(360 * scale))
    ch = int(round(420 * scale))
    vb_w = int(round(310 * scale))
    vb_top = int(round(16 * scale))
    cap_y = int(round(366 * scale))
    pitch = max(3, int(round(4 * scale)))
    scanline_mask = make_scanline_mask(cw, ch, pitch=pitch) if scanlines else None
    glow_r = max(1.2, 1.8 * scale)

    font_cap = ImageFont.truetype(str(font_path), max(14, int(round(24 * scale))))
    fill_hex = f"#{primary[0]:02x}{primary[1]:02x}{primary[2]:02x}"

    # Rasterize each unique SVG keyframe once at target resolution
    raster_cache: dict[str, Image.Image] = {}
    for name in unique_names:
        svg_src = (vaultboy_dir / name).read_text(encoding="utf-8")
        tinted_svg = svg_src.replace('fill="#ffffff"', f'fill="{fill_hex}"')
        png_bytes = resvg_py.svg_to_bytes(
            svg_string=tinted_svg,
            width=vb_w,
            dpi=96.0,
            skip_system_fonts=True,
        )
        raster_cache[name] = Image.open(io.BytesIO(png_bytes)).convert("RGBA")

    # Compose all 30 FPS frames with smooth pulsing "INITIATING..." caption
    for idx, key_name in enumerate(frames, start=1):
        vb_img = raster_cache[key_name]
        canvas = Image.new("RGB", (cw, ch), (0, 0, 0))
        canvas.paste(vb_img, ((cw - vb_img.width) // 2, vb_top), vb_img)

        t_sec = (idx - 1) / 30.0
        pulse = 0.45 + 0.55 * (0.5 + 0.5 * math.sin(t_sec * 3.8 - math.pi / 2))
        txt_col = scale_rgb(primary, pulse)

        d = ImageDraw.Draw(canvas)
        text = "INITIATING..."
        tb = d.textbbox((0, 0), text, font=font_cap)
        d.text(((cw - (tb[2] - tb[0])) // 2, cap_y), text, font=font_cap, fill=txt_col)

        out_img = finish_crt_frame(canvas, scanline_mask, glow_radius=glow_r, colors=16)
        out_img.save(out_dir / f"startup-animation-{idx:04d}.png", format="PNG", optimize=True)

    return len(frames)


def generate_shutdown_animation(out_dir: Path, primary: tuple[int, int, int], scale: float, count: int = 24) -> None:
    """Generate a 24-frame CRT power-off collapse animation."""
    w = int(round(420 * scale))
    h = int(round(260 * scale))
    glow_c = (*scale_rgb(primary, 0.5), 145)
    core_c = (*primary, 255)
    hot_c = (*scale_rgb(primary, 1.45), 255)
    margin = int(round(24 * scale))

    for i in range(count):
        t = i / (count - 1)
        im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(im)

        if t < 0.65:
            p = t / 0.65
            cur_h = max(3, int(round((1.0 - p) ** 2.2 * (h - margin))))
            cur_w = int(round((w - margin) * (1.0 - 0.12 * p)))
            x0 = (w - cur_w) // 2
            y0 = (h - cur_h) // 2
            draw.rectangle([x0 - 2, y0 - 2, x0 + cur_w + 2, y0 + cur_h + 2], fill=glow_c)
            draw.rectangle([x0, y0, x0 + cur_w, y0 + cur_h], fill=core_c)
            for sy in range(y0, y0 + cur_h, max(3, int(round(4 * scale)))):
                draw.line([(x0, sy), (x0 + cur_w, sy)], fill=(0, 0, 0, 110), width=1)
        elif t < 0.92:
            p = (t - 0.65) / 0.27
            cur_w = max(4, int(round((w - int(round(60 * scale))) * (1.0 - p) ** 1.8)))
            cur_h = max(3, int(round(3 * scale)))
            x0 = (w - cur_w) // 2
            y0 = (h - cur_h) // 2
            draw.rectangle([x0 - 2, y0 - 2, x0 + cur_w + 2, y0 + cur_h + 2], fill=glow_c)
            draw.rectangle([x0, y0, x0 + cur_w, y0 + cur_h], fill=hot_c)
        else:
            alpha = int(round((1.0 - (t - 0.92) / 0.08) * 200))
            if alpha > 0:
                r = max(3, int(round(4 * scale)))
                draw.ellipse([w // 2 - r, h // 2 - r, w // 2 + r, h // 2 + r], fill=(*hot_c[:3], alpha))

        im.save(out_dir / f"shutdown-animation-{i + 1:04d}.png", format="PNG", optimize=True)


def generate_luks_assets(out_dir: Path, primary: tuple[int, int, int]) -> None:
    """Generate Pip-Boy LUKS dialog assets matching Plymouth spinner dimensions."""
    c_main = (*primary, 255)
    c_bright = (*scale_rgb(primary, 1.25), 255)
    c_mid = (*scale_rgb(primary, 0.5), 255)
    c_dark = (*scale_rgb(primary, 0.08), 255)
    c_fill = (*scale_rgb(primary, 0.05), 235)
    transparent = (0, 0, 0, 0)

    # 1. lock.png (35x34)
    lock = Image.new("RGBA", (35, 34), transparent)
    d = ImageDraw.Draw(lock)
    d.arc([9, 3, 25, 21], start=180, end=360, fill=c_main, width=3)
    d.line([(9, 12), (9, 16)], fill=c_main, width=3)
    d.line([(25, 12), (25, 16)], fill=c_main, width=3)
    d.rectangle([5, 15, 29, 31], fill=c_main, outline=c_bright, width=1)
    for y in range(17, 31, 3):
        d.line([(6, y), (28, y)], fill=c_mid, width=1)
    d.ellipse([15, 19, 19, 23], fill=c_dark)
    d.rectangle([16, 22, 18, 28], fill=c_dark)
    lock.save(out_dir / "lock.png", format="PNG", optimize=True)

    # 2. entry.png (305x34)
    entry = Image.new("RGBA", (305, 34), transparent)
    d = ImageDraw.Draw(entry)
    d.rectangle([0, 0, 304, 33], fill=c_fill, outline=c_main, width=2)
    d.rectangle([3, 3, 301, 30], outline=(*c_mid[:3], 120), width=1)
    entry.save(out_dir / "entry.png", format="PNG", optimize=True)

    # 3. bullet.png (10x10)
    bullet = Image.new("RGBA", (10, 10), transparent)
    d = ImageDraw.Draw(bullet)
    d.rectangle([1, 0, 8, 9], fill=c_main)
    d.rectangle([2, 1, 7, 8], fill=c_bright)
    bullet.save(out_dir / "bullet.png", format="PNG", optimize=True)

    # 4. capslock.png (24x28)
    caps = Image.new("RGBA", (24, 28), transparent)
    d = ImageDraw.Draw(caps)
    d.polygon([(12, 3), (21, 14), (16, 14), (16, 20), (8, 20), (8, 14), (3, 14)], fill=c_main)
    d.rectangle([8, 23, 16, 26], fill=c_main)
    caps.save(out_dir / "capslock.png", format="PNG", optimize=True)

    # 5. keyboard.png (36x36)
    kb = Image.new("RGBA", (36, 36), transparent)
    d = ImageDraw.Draw(kb)
    d.rectangle([2, 9, 33, 27], fill=c_fill, outline=c_main, width=2)
    for rx in range(6, 29, 5):
        d.rectangle([rx, 13, rx + 2, 15], fill=c_main)
        d.rectangle([rx, 18, rx + 2, 20], fill=c_main)
    d.rectangle([10, 23, 25, 24], fill=c_main)
    kb.save(out_dir / "keyboard.png", format="PNG", optimize=True)

    # 6. keymap-render.png (tinted from system Plymouth spinner if available)
    sys_keymap = Path("/usr/share/plymouth/themes/spinner/keymap-render.png")
    if sys_keymap.exists():
        km = Image.open(sys_keymap).convert("RGBA")
        _, _, _, a = km.split()
        tinted = Image.merge(
            "RGBA",
            (
                a.point(lambda v: int(v * primary[0] / 255)),
                a.point(lambda v: int(v * primary[1] / 255)),
                a.point(lambda v: int(v * primary[2] / 255)),
                a,
            ),
        )
        tinted.save(out_dir / "keymap-render.png", format="PNG", optimize=True)


def package_tarball(theme_dir: Path, tarball_path: Path) -> None:
    tarball_path.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(tarball_path, "w:gz") as tar:
        tar.add(theme_dir, arcname=theme_dir.name)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Fallout 4 Pip-Boy Plymouth two-step theme")
    parser.add_argument(
        "--resolution",
        choices=list(RESOLUTION_SCALES.keys()),
        default="1080p",
        help="Target display resolution preset (default: 1080p)",
    )
    parser.add_argument(
        "--scale",
        type=float,
        default=None,
        help="Custom scale multiplier (overrides --resolution, e.g. 1.0, 1.5, 2.0)",
    )
    parser.add_argument(
        "--color",
        default="green",
        help="Phosphor color preset (green, amber, blue, white) or #RRGGBB hex (default: green)",
    )
    parser.add_argument(
        "--font",
        type=Path,
        default=REPO_ROOT / "assets/fonts/ShareTechMono-Regular.ttf",
        help="Path to TTF font for terminal text",
    )
    parser.add_argument(
        "--vaultboy-dir",
        type=Path,
        default=REPO_ROOT / "assets/vaultboy",
        help="Directory containing vector Vault Boy SVG keyframes & timeline.json",
    )
    parser.add_argument(
        "--no-scanlines",
        action="store_true",
        help="Disable CRT horizontal scanlines for a flat vector look",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=REPO_ROOT / "build/fallout-pipboy",
        help="Output theme directory (default: build/fallout-pipboy)",
    )
    parser.add_argument(
        "--tarball",
        type=Path,
        default=None,
        help="Optional path to write a release .tar.gz archive",
    )
    args = parser.parse_args()

    scale = args.scale if args.scale is not None else RESOLUTION_SCALES[args.resolution]
    if scale <= 0.25 or scale > 4.0:
        raise SystemExit(f"Scale must be between 0.25 and 4.0 (got {scale})")

    primary = parse_color(args.color)
    if not args.font.exists():
        raise SystemExit(f"Font not found: {args.font}")

    if args.out.exists():
        shutil.rmtree(args.out)
    args.out.mkdir(parents=True, exist_ok=True)

    scanlines = not args.no_scanlines
    print(f"Building Fallout 4 Pip-Boy theme (scale={scale:.2f}, color={rgb_hex(primary)}, scanlines={scanlines})...")

    p1_n = render_phase1(args.out, args.font, primary, scale, scanlines)
    p2_n = render_phase2_vaultboy(args.out, args.vaultboy_dir, args.font, primary, scale, scanlines)
    generate_shutdown_animation(args.out, primary, scale, count=24)
    generate_luks_assets(args.out, primary)
    (args.out / "fallout-pipboy.plymouth").write_text(render_manifest(primary, scale), encoding="utf-8")

    total_kb = sum(f.stat().st_size for f in args.out.iterdir() if f.is_file()) / 1024
    print(f"Built {args.out}/ ({p1_n} progress + {p2_n} startup + 24 shutdown frames, {total_kb:.1f} KiB total)")

    if args.tarball is not None:
        package_tarball(args.out, args.tarball)
        tb_kb = args.tarball.stat().st_size / 1024
        print(f"Packaged release archive: {args.tarball} ({tb_kb:.1f} KiB)")


if __name__ == "__main__":
    main()
