# crispdesk

**English** | [简体中文](README_ZH.md)

[![PyPI](https://img.shields.io/pypi/v/crispdesk.svg)](https://pypi.org/project/crispdesk/)
[![CI](https://github.com/haonan-ai/crispdesk/actions/workflows/ci.yml/badge.svg)](https://github.com/haonan-ai/crispdesk/actions/workflows/ci.yml)
[![Release](https://github.com/haonan-ai/crispdesk/actions/workflows/release.yml/badge.svg)](https://github.com/haonan-ai/crispdesk/releases)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776ab.svg)](pyproject.toml)
[![Zero Dependencies](https://img.shields.io/badge/dependencies-0-brightgreen.svg)](pyproject.toml)

**Zero-dependency Linux HiDPI fractional scaling & CJK font rendering doctor, one-command fixer, visual sharpness check card, and SHA-256 rollback CLI.**

Supports **Ubuntu / Debian (`apt`), Arch / CachyOS (`pacman`), Fedora / Atomic (`dnf` / `rpm-ostree`), and openSUSE (`zypper`)** across GNOME, KDE Plasma 6, Hyprland, and Sway.

![crispdesk Ubuntu 24.04 before/after terminal demo](https://raw.githubusercontent.com/haonan-ai/crispdesk/main/assets/demo.svg)

---

## Why `crispdesk`?

Two things push newcomers away from Linux desktops on day 1: broken CJK input (solved by [`imedoc`](https://github.com/haonan-ai/imedoc)) and **blurry 2K/4K fractional scaling + broken Chinese font rendering**:

1. **Blurry XWayland & Electron apps at 125% / 150% / 175%**: GNOME defaults to `@as []` for `experimental-features` (missing `xwayland-native-scaling`), and Electron/Chromium apps (VS Code, Cursor, Chrome, Edge, Obsidian, Discord, Slack, Feishu, QQ) default to blurry XWayland unless `ELECTRON_OZONE_PLATFORM_HINT=auto`, `~/.vscode/argv.json`, and user-local `.desktop` flags are configured.
2. **Japanese Kanji glyph hijack on Chinese text**: On fresh Ubuntu 24.04 / Arch / Fedora with `LANG=en_US.UTF-8`, `fc-match -s "sans-serif"` falls back to **`Noto Sans CJK JP`** before `Noto Sans CJK SC`—rendering common Simplified Chinese characters (`直 骨 复 关 门`) as mismatched Japanese variants.
3. **Pixelated embedded bitmaps, bad hinting, & Flatpak isolation**: Outdated tutorials ask you to manually edit 6 files across `gsettings`, `environment.d`, `argv.json`, `fonts.conf`, and `flatpak override` with no easy rollback.

`crispdesk` checks all **31 failure modes (`CD001`–`CD031`, across 28 tracked apps, with version-aware Chromium 140+ Wayland detection)** in 1 second (`doctor` / `doctor --html`), launches an interactive strict-CSP local Web UI (`crispdesk ui`), calculates ideal integer/fractional scaling & DPI (`calc`), previews exact diffs (`fix --dry-run`), fixes everything cleanly in user space (`fix`), generates an offline visual check card (`preview`), and rolls back byte-for-byte with SHA-256 verification (`restore latest`).

---

## QuickStart (≤ 3 Commands)

```bash
# 1. Read-only 30-rule health check (or launch local Web UI via `uvx crispdesk ui`)
uvx crispdesk doctor
uvx crispdesk ui

# 2. Preview exact file diffs & gsettings commands, then apply safely
uvx crispdesk fix --dry-run
uvx crispdesk fix

# 3. Open offline browser visual sharpness & JP-vs-SC glyph check card (or run `uvx crispdesk calc 3840x2160 27`)
uvx crispdesk preview --open

# Undo everything byte-for-byte anytime
uvx crispdesk restore latest
```

Standalone single-file executable (`crispdesk.pyz`), one-line `install.sh`, `.deb`, or run directly from GitHub:

```bash
# Single-file zero-install zipapp (no uv/pip required)
curl -fsSLO https://github.com/haonan-ai/crispdesk/releases/latest/download/crispdesk.pyz
python3 crispdesk.pyz doctor

# One-line user-local install (~/.local/bin/crispdesk, bypasses PEP 668)
curl -fsSL https://raw.githubusercontent.com/haonan-ai/crispdesk/main/install.sh | bash

# Or run latest directly from GitHub with uvx
uvx --from git+https://github.com/haonan-ai/crispdesk crispdesk doctor
```

---

## Real Output Example (Ubuntu 24.04.5 LTS, 4K Monitor)

```text
====================================================================
  crispdesk — Linux HiDPI & CJK Font Rendering Health Report
====================================================================

[Display & Font Summary]
  OS         : Ubuntu 24.04.5 LTS (apt)
  Desktop    : gnome (x11)
  Locale     : zh_CN.UTF-8
  Monitors   : HDMI-A-0 3840x2160@2x
  GNOME      : hinting=slight | aa=grayscale | mutter=[none]
  CJK (zh-cn): Noto Sans CJK SC | EN-locale CJK fallback: Noto Sans CJK JP
  Monospace  : DejaVu Sans Mono
  Apps found : 7 tracked desktop app(s)

[Diagnostic Findings (4)]
  [ERROR] CD006: Chinese glyph fallback hijacked by `Noto Sans CJK JP` (auto-fixable)
  [WARN ] CD008: No user Fontconfig CJK priority & Windows font alias rules configured (auto-fixable)
  [INFO ] CD004: Qt HiDPI fractional scaling variables not set (auto-fixable)
  [INFO ] CD011: Default `monospace` resolves to dated `DejaVu Sans Mono` (auto-fixable)
```

---

## What `crispdesk` Never Touches

- Never modifies `/usr/share/applications/` or `/etc/fonts/` — all fixes stay strictly inside `$HOME` (`~/.config/fontconfig/conf.d/64-crispdesk-cjk.conf`, `~/.config/environment.d/65-crispdesk.conf`, `~/.vscode/argv.json`, `~/.local/share/applications/`).
- Never bundles proprietary Windows/macOS fonts — only maps common document font names (`Microsoft YaHei`, `PingFang SC`, `SimSun`) to crisp open-source fonts already installed on your machine.
- Every `crispdesk fix` creates a SHA-256 verified backup snapshot (including pre-change `gsettings` values) under `~/.local/share/crispdesk/backups/`.

## Linux Desktop Day-1 Companion Tools

- **[`imedoc`](https://github.com/haonan-ai/imedoc)** — Zero-dependency Linux CJK input method doctor (27 rules across `apt`/`pacman`/`dnf`/`rpm-ostree`/`zypper`), composable Fcitx5/IBus + Rime setup & local Web UI (`imedoc ui`), 34-app compatibility fixer, and SHA-256 rollback.
- **[`dualbootdoc`](https://github.com/haonan-ai/dualbootdoc)** — Zero-dependency Windows + Linux dual-boot & laptop sleep/wake health doctor (25 read-only rules: 8h clock drift, NTFS Fast Startup lock, BitLocker, GRUB/`systemd-boot`/UEFI `BootOrder`, Bluetooth re-pair, `s2idle`/NVIDIA suspend) + safe Windows `.reg` generator.

## License

MIT — see [LICENSE](LICENSE).
