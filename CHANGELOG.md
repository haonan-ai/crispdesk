# Changelog

All notable changes to `crispdesk` will be documented in this file.

## [0.15.0] - 2027-01-02

### Added
- **`CD033`: HiDPI Wayland + Steam/XWayland tiny cursor detector**: Probes `XCURSOR_SIZE` and `~/.Xresources` `Xcursor.size` (`DisplaySnapshot.xcursor_size`) and flags default/tiny (`<=24px`) XWayland cursors on HiDPI Wayland + Steam setups with exact `Xcursor.size` / `XCURSOR_SIZE` / `gamescope` guidance.

### Fixed
- **Wayland `~/.Xresources` `Xft.dpi` probing**: `DisplayProbe` now reads `~/.Xresources` `Xft.dpi` under Wayland sessions too (previously gated behind `session == "x11"`), preventing false-positive `CD018` warnings after configuring `Xft.dpi` for unscaled XWayland.

## [0.14.0] - 2026-12-31

### Added
- **Unscaled XWayland `~/.Xresources` `Xft.dpi` scale-matched check (`CD018` + `calc`)**: When compositor-forced XWayland scaling is disabled on Wayland (`xwayland-native-scaling` on GNOME, `force_zero_scaling = true` on Hyprland, or `Apply scaling themselves` on KDE Plasma 6) at fractional HiDPI scaling, `CD018` now checks `Xft.dpi` against `round(96 * scale)` (e.g. `125% -> 120`, `150% -> 144`, `175% -> 168`) and `crispdesk calc` outputs the matching `~/.Xresources` snippet.

## [0.13.0] - 2026-12-31

### Added
- **Version-aware Chromium 140+ native Wayland default detection**: Probes installed Chromium-family browser versions (`chrome`, `chromium`, `edge`, `brave`, `vivaldi`) and automatically recognizes Chromium M140+ native Wayland `auto` defaults (`major_version`, `native_wayland_default`, `forces_x11` in JSON snapshot), eliminating false-positive `CD003` warnings and redundant `.desktop` overrides on modern browsers while preserving protection for older builds and Electron apps.
- **`CD031` (Explicit `--ozone-platform*=x11` override check)**: Flags leftover `--ozone-platform=x11` / `--ozone-platform-hint=x11` flags in `.desktop` overrides or `~/.config/*-flags.conf` that still force modern Chromium 140+ / Electron apps back onto blurry XWayland.

## [0.12.0] - 2026-12-31

### Added
- **Zero-dependency local Web UI (`crispdesk ui`)**: Strict-CSP, zero-CDN loopback browser workbench (`127.0.0.1`) combining live Doctor findings, an interactive 1px hairline & CJK JP-vs-SC glyph visual sharpness card, a live PPI & scaling calculator (`/api/calc`), and read-only Fix diff preview & SHA-256 backup viewer (`/api/plan`, `/api/backups`).
- **`CD029` (Color emoji fallback check)**: Probes `fc-match emoji` and alerts when emoji resolution falls back to a monochrome text/symbol font (e.g. `DejaVu Sans`), with exact distro install commands for Noto Color Emoji.
- **`CD030` (Deprecated Ozone flag & X11-forcing hint check)**: Flags legacy `--enable-features=UseOzonePlatform` in `~/.config/*-flags.conf` and `ELECTRON_OZONE_PLATFORM_HINT=x11` forcing blurry XWayland on KDE/Hyprland/Sway Wayland.

## [0.11.0] - 2026-12-30

### Added
- **GNOME Wayland + Fcitx5 + Electron Wayland Ozone trade-off check (`CD027`)**: Cross-checks `ELECTRON_OZONE_PLATFORM_HINT=auto` / Wayland `*-flags.conf` against Fcitx5 on GNOME Wayland (where Mutter lacks `zwp_input_method_v2`), alerting users to the candidate-box positioning trade-off with concrete options (`ibus-rime` vs XWayland + `xwayland-native-scaling`).
- **Non-GNOME GTK3/GTK4 `settings.ini` CJK font hinting/antialiasing check (`CD028`)**: Inspects `~/.config/gtk-3.0/settings.ini` and `~/.config/gtk-4.0/settings.ini` on KDE/Hyprland/Sway/XFCE for `gtk-xft-hintstyle=hintfull` or `gtk-xft-antialias=0`, guiding users to crisp `hintslight` + `antialias=1`.

## [0.10.0] - 2026-12-29

### Added
- **Physical PPI & optimal Linux HiDPI scaling calculator (`crispdesk calc <WIDTHxHEIGHT> <INCHES> [--de gnome|kde|hyprland|sway|x11] [--json]`)**: Computes exact monitor PPI, compares 100%–250% logical resolutions and effective PPIs, prefers blur-free integer scaling when close to target, and emits DE-specific fractional vs integer `text-scaling-factor` guidance.
- **JetBrains IDE / Android Studio Wayland `WLToolkit` check (`CD026`)**: Scans `~/.config/JetBrains/*/*.vmoptions` and Android Studio VM options on Wayland HiDPI displays, warning when `-Dawt.toolkit.name=WLToolkit` is missing (eliminating XWayland fractional blur in IntelliJ/PyCharm/CLion/WebStorm).

## [0.9.0] - 2026-12-28

### Added
- **Malformed Fontconfig XML detector (`CD024`)**: Validates `~/.config/fontconfig/fonts.conf` and `conf.d/*.conf` with `xml.etree.ElementTree`, reporting the exact broken file and parse error when invalid XML causes `fontconfig` to silently discard user font rules.
- **Conflicting Qt HiDPI env detector (`CD025`)**: Flags `QT_SCALE_FACTOR` stacked with `QT_AUTO_SCREEN_SCALE_FACTOR=1` (double scaling) or `QT_ENABLE_HIGHDPI_SCALING=0` on HiDPI displays.

## [0.8.0] - 2026-12-28

### Added
- **Self-contained offline HTML diagnostic report (`crispdesk doctor --html report.html`)**: Zero-CDN dark/light responsive dashboard with strict CSP and full XSS escaping, matching `imedoc` / `dualbootdoc` / `proxydoc`.
- **`CD023` (Qt fractional scaling rounding policy check)**: Flags fractional scaling setups missing `QT_SCALE_FACTOR_ROUNDING_POLICY=PassThrough` (closing the doctor↔fixer loop for Qt5/Qt6 apps like Telegram, WPS, Krita, VLC, and Anki).

## [0.7.0] - 2026-12-28

### Added
- **KDE Plasma (`~/.config/plasma-workspace/env/*.sh`) & UWSM (`~/.config/uwsm/env*`) env scanning**: Picks up Wayland scaling/Ozone and `GDK_BACKEND=x11` poison overrides persisted in Plasma login scripts and Arch/CachyOS/Hyprland UWSM configs.
- **`CD022` (`--force-device-scale-factor` double-scaling trap)**: Detects legacy hardcoded `--force-device-scale-factor=` flags inside `*-flags.conf` or `.desktop` launchers on Wayland fractional-scaling setups where they stack multiplicatively with compositor scaling.

## [0.6.0] - 2026-12-28

### Added
- **Expanded tracked desktop app matrix (17 → 28 apps)**: Added Kiro IDE, Trae IDE, Cherry Studio, Logseq, Joplin, Signal Desktop, Element Desktop, Anytype, Typora, Vivaldi Browser, and Anki to match the full modern Linux desktop workflow.
- **`CD021` (Legacy X11-forcing env poison check)**: Detects `GDK_BACKEND=x11` and `MOZ_ENABLE_WAYLAND=0` active inside a Wayland session, which silently force Firefox and GTK3/GTK4 apps onto blurry XWayland.
- **Immutable Fedora Atomic / Bazzite (`rpm-ostree`) awareness**: Detects `/run/ostree-booted`, `bazzite`/`aurora`/`bluefin`, and Fedora Atomic `VARIANT_ID`s, emitting `rpm-ostree install` font guidance instead of `sudo dnf install`.

## [0.5.0] - 2026-12-27

### Added
- **`CD019` (Flatpak Electron Ozone passthrough)**: Detects when Flatpak is installed on Wayland without `ELECTRON_OZONE_PLATFORM_HINT=auto` in user overrides, and automatically plans `flatpak override --user --env=ELECTRON_OZONE_PLATFORM_HINT=auto` in `crispdesk fix`.
- **`CD020` (Steam HiDPI scaling check)**: Detects Steam (native or Flatpak) on 2K/4K HiDPI displays when `STEAM_FORCE_DESKTOPUI_SCALING` is unset and suggests the exact monitor-matched scaling factor.

## [0.4.0] - 2026-12-27

### Added
- **`CD018` (X11 HiDPI `Xft.dpi` check)**: Probes `xrdb -query` and `~/.Xresources` on X11 sessions and flags when a 2K/4K HiDPI setup is still stuck at `Xft.dpi <= 96` (causing tiny fonts in legacy X11/Tk/Emacs/Java apps).
- **1px hairline & checkerboard sharpness test in `crispdesk preview`**: Adds pure-CSS 1px horizontal/vertical hairlines and a 2px checkerboard to the offline HTML check card so XWayland fractional-scaling blur/moire is immediately visible to the naked eye.

## [0.3.0] - 2026-12-27

### Added
- **Native openSUSE (`zypper`) support**: Recognizes `opensuse-tumbleweed`, `opensuse-leap`, `opensuse-slowroll`, and `suse`/`sles` distributions with `zypper install` CJK font hints (completing Ubuntu/Debian `apt`, Arch/CachyOS `pacman`, Fedora `dnf`, and openSUSE `zypper` parity).
- **`CD016`**: Detects enabled GNOME `rounded-window-corners` extensions (`org.gnome.shell enabled-extensions`) and warns about the compositor window-softening trap unless `Keep Windows Sharp` is enabled.
- **`CD017`**: Detects GNOME double-scaling collisions where fractional monitor scaling (`125%`/`150%`/`175%`) is stacked on top of `org.gnome.desktop.interface text-scaling-factor > 1.05`.

## [0.2.2] - 2026-12-27

### Added
- `crispdesk doctor --markdown` (`--md`) emitting a clean GitHub-Flavored Markdown table ready to paste into GitHub Issues or community forums.
- `CD015`: Sway HiDPI diagnostics checking `~/.config/sway/config` for explicit `output * scale` configuration (completing GNOME, KDE Plasma 6, Hyprland, and Sway coverage).

## [0.2.1] - 2026-12-27

### Fixed
- Move `crispdesk` version import inside `_load_version()` in `scripts/build_deb.py` so `ruff check scripts` passes cleanly on release CI.

## [0.2.0] - 2026-12-27

### Added
- Native detection of Arch / CachyOS / Fedora `~/.config/*-flags.conf` (`chrome-flags.conf`, `chromium-flags.conf`, `code-flags.conf`, `electron-flags.conf`, `edge-flags.conf`, `brave-flags.conf`) to eliminate false-positive `CD003` / `CD002` findings when users configure Wayland Ozone flags via flag files.
- `CD013`: Hyprland HiDPI diagnostics checking `~/.config/hypr/hyprland.conf` for `xwayland { force_zero_scaling = true }`.
- `CD014`: KDE Plasma 6 Wayland fractional scaling diagnostics reading `~/.config/kwinrc` `[Xwayland] Scale=` and warning against hand-editing `Scale=1` (which KWin overwrites).
- Zero-pip user-local `install.sh` one-liner, native Ubuntu/Debian `.deb` builder (`scripts/build_deb.py`), and terminal before/after SVG demo (`assets/demo.svg`).

## [0.1.0] - 2026-12-27

### Added
- **12-Rule Linux HiDPI & CJK Font Rendering Diagnostics (`crispdesk doctor`)**:
  - Detects missing GNOME `scale-monitor-framebuffer` & `xwayland-native-scaling` (`CD001`), missing `ELECTRON_OZONE_PLATFORM_HINT=auto` (`CD002`), blurry Electron/Chromium apps & VS Code `argv.json` (`CD003`), Qt HiDPI rounding (`CD004`), JetBrains `WLToolkit` (`CD005`), **Chinese glyph fallback hijacked by `Noto Sans CJK JP` / legacy fonts** (`CD006`), missing modern CJK fonts across `apt`/`pacman`/`dnf` (`CD007`), missing user Fontconfig CJK & Windows font aliases (`CD008`), heavy `hintfull` (`CD009`), 1080p vs HiDPI subpixel mismatch (`CD010`), dated `DejaVu Sans Mono` (`CD011`), and Flatpak fontconfig sandbox isolation (`CD012`).
- **Safe Dry-Runnable One-Command Fixer (`crispdesk fix`)**:
  - Generates valid `~/.config/fontconfig/conf.d/64-crispdesk-cjk.conf` using only actually installed crisp fonts (disabling `embeddedbitmap`, locking `hintslight`, mapping Windows/macOS CJK font names cleanly), writes `~/.config/environment.d/65-crispdesk.conf`, safely updates VS Code JSONC `argv.json` and user-local `~/.local/share/applications/*.desktop` overrides, enables GNOME crisp scaling, and authorizes Flatpak fontconfig access.
- **Offline Visual Sharpness & CJK Glyph Check Card (`crispdesk preview`)**:
  - Zero-CDN, strict-CSP HTML verification page displaying live `window.devicePixelRatio`, `直 骨 复 关 门 户 刃 误` JP-vs-SC glyph check, 11px–18px crispness ladder, and monospace alignment.
- **SHA-256 Verified Atomic Rollback (`crispdesk restore`)**:
  - Snapshots pre-change files and `gsettings` values with SHA-256 tamper verification before applying any fix.
