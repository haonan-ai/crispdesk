# Changelog

All notable changes to `crispdesk` will be documented in this file.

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
