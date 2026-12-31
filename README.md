# Fallout 4 Pip-Boy — Plymouth `two-step` Theme

A native Plymouth boot splash theme inspired by the _Fallout 4_ Pip-Boy 3000 Mk IV boot sequence (`PIP-OS(R) V7.1.0.8`).
The theme natively supports multi-monitor setups and works with LUKS encrypted devices.

<p align="center">
  <img src="docs/preview.gif" alt="Fallout 4 Pip-Boy Plymouth Theme Preview" width="640" />
</p>

## Quick Start (Prebuilt Release)

Download the archive matching your display resolution (`720p`, `1080p`, `1440p`, or `4k`) from the [**Releases**](../../releases) page:

```bash
tar -xzf fallout-pipboy-1080p.tar.gz
sudo cp -r fallout-pipboy /usr/share/plymouth/themes/
sudo plymouth-set-default-theme -R fallout-pipboy
```

> **Note:** On Debian/Ubuntu without `plymouth-set-default-theme -R`, register the theme with `update-alternatives` and run `sudo update-initramfs -u`.

---

## Build & Customize Locally

### Generate the animations for your resolution and color scheme

```bash
# Default (1080p, Fallout 4 Pip-Boy green)
uv run scripts/build.py

# High-DPI 4K build
uv run scripts/build.py --resolution 4k

# 1440p Power Armor amber build
uv run scripts/build.py --resolution 1440p --color amber

# Custom scale, custom hex color, and chunkier CRT pixel font
uv run scripts/build.py --scale 1.25 --color "#5ec8ff" --font assets/fonts/VT323-Regular.ttf

# Flat vector look without CRT scanlines
uv run scripts/build.py --resolution 1080p --no-scanlines
```

### Install Your Custom Build

```bash
sudo ./install.sh --set-default
```

### All `scripts/build.py` Options

| Flag             | Default                                  | Description                                                   |
| :--------------- | :--------------------------------------- | :------------------------------------------------------------ |
| `--resolution`   | `1080p`                                  | Resolution preset: `720p`, `1080p`, `1440p`, `4k`             |
| `--scale`        | _(from preset)_                          | Explicit scale multiplier (e.g. `0.75`, `1.0`, `1.5`, `2.0`)  |
| `--color`        | `green`                                  | Preset (`green`, `amber`, `blue`, `white`) or `#RRGGBB` hex   |
| `--font`         | `assets/fonts/ShareTechMono-Regular.ttf` | TTF font for terminal text (`VT323-Regular.ttf` also bundled) |
| `--no-scanlines` | `false`                                  | Disable horizontal CRT scanline overlay                       |
| `--out`          | `build/fallout-pipboy`                   | Output theme directory                                        |
| `--tarball`      | _(none)_                                 | Optional `.tar.gz` release archive output path                |

---

## Preview Locally (No Reboot Required)

To preview the theme locally without rebooting, use [`plymouth-preview`](https://github.com/eylles/plymouth-preview).

---

## Credits & Disclaimer

- _Fallout_, _Pip-Boy_, _RobCo_, and _Vault Boy_ are trademarks of Bethesda Softworks LLC. This is an unofficial fan-made Linux boot theme.
- Bundled fonts (`Share Tech Mono`, `VT323`) are licensed under the SIL Open Font License 1.1.
- Build scripts and packaging are licensed under the [MIT License](LICENSE).
