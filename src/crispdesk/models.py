"""Data models for crispdesk diagnostics, planning, visual previews, and SHA-256 rollback."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

ARCH_FAMILY_IDS = frozenset({"arch", "cachyos", "endeavouros", "manjaro", "garuda", "artix", "archcraft"})
RPM_FAMILY_IDS = frozenset({"fedora", "rhel", "centos", "rocky", "almalinux", "nobara", "bazzite", "ultramarine"})
SUSE_FAMILY_IDS = frozenset({"opensuse", "opensuse-tumbleweed", "opensuse-leap", "opensuse-slowroll", "sles", "suse"})


@dataclass(frozen=True)
class MonitorInfo:
    connector: str
    width: int
    height: int
    scale: float = 1.0
    primary: bool = False

    @property
    def is_hidpi(self) -> bool:
        return self.scale > 1.01 or self.width >= 2560 or self.height >= 1440

    @property
    def is_fractional(self) -> bool:
        return abs(self.scale - round(self.scale)) > 0.01


@dataclass(frozen=True)
class FontMatchInfo:
    query: str
    family: str
    style: str = ""
    filename: str = ""


@dataclass(frozen=True)
class DesktopAppInfo:
    app_id: str
    display_name: str
    category: str  # "electron" | "chromium" | "qt" | "jetbrains"
    desktop_filename: str
    system_path: Path | None
    user_path: Path | None
    active_path: Path
    exec_lines: tuple[str, ...] = ()
    has_wayland_flag: bool = False
    major_version: int = 0
    native_wayland_default: bool = False
    forces_x11: bool = False


@dataclass
class DisplaySnapshot:
    os_id: str = "unknown"
    os_id_like: str = ""
    os_name: str = "Unknown Linux"
    is_immutable_ostree: bool = False
    desktop: str = "unknown"  # gnome | kde | sway | hyprland | xfce | unknown
    session_type: str = "unknown"  # wayland | x11 | tty | unknown
    locale: str = ""
    monitors: list[MonitorInfo] = field(default_factory=list)
    gnome_experimental_features: tuple[str, ...] = ()
    gnome_enabled_extensions: tuple[str, ...] = ()
    gnome_font_hinting: str = ""
    gnome_font_antialiasing: str = ""
    gnome_text_scaling_factor: float = 1.0
    xft_dpi: float | None = None
    xcursor_size: int | None = None
    env_vars: dict[str, str] = field(default_factory=dict)  # merged process + environment.d
    env_d_vars: dict[str, str] = field(default_factory=dict)  # persisted ~/.config/environment.d
    font_matches: dict[str, FontMatchInfo] = field(default_factory=dict)
    en_locale_cjk_fallback: str = ""  # first CJK family matched for sans-serif under LANG=en_US.UTF-8
    installed_font_families: set[str] = field(default_factory=set)
    user_fontconfig_files: list[str] = field(default_factory=list)
    user_fontconfig_text: str = ""
    user_fontconfig_errors: tuple[tuple[str, str], ...] = ()  # (file_path, xml_parse_error)
    vscode_argv_path: Path | None = None
    vscode_argv_text: str = ""
    vscode_has_wayland: bool = False
    installed_apps: list[DesktopAppInfo] = field(default_factory=list)
    flags_conf_files: dict[str, str] = field(default_factory=dict)  # Arch/CachyOS ~/.config/*-flags.conf
    hyprland_conf_text: str = ""
    kwinrc_text: str = ""
    sway_conf_text: str = ""
    flatpak_installed: bool = False
    flatpak_has_fontconfig_ro: bool = False
    flatpak_has_ozone_hint: bool = False
    steam_installed: bool = False
    jetbrains_detected: bool = False
    jetbrains_has_wltoolkit: bool = False
    gtk_ini_hinting_issues: tuple[str, ...] = ()
    home_dir: Path = field(default_factory=Path.home)

    @property
    def pkg_manager(self) -> str:
        like_tokens = set(self.os_id_like.lower().split())
        low = self.os_id.lower()
        if low in ARCH_FAMILY_IDS or (like_tokens & ARCH_FAMILY_IDS):
            return "pacman"
        if low in SUSE_FAMILY_IDS or (like_tokens & SUSE_FAMILY_IDS) or low.startswith("opensuse"):
            return "zypper"
        if low in RPM_FAMILY_IDS or (like_tokens & RPM_FAMILY_IDS):
            return "dnf"
        return "apt"

    @property
    def is_hidpi_setup(self) -> bool:
        return any(m.is_hidpi for m in self.monitors) or self.gnome_text_scaling_factor > 1.05

    @property
    def has_fractional_scaling(self) -> bool:
        return any(m.is_fractional for m in self.monitors)

    def to_dict(self) -> dict[str, Any]:
        return {
            "os_id": self.os_id,
            "os_name": self.os_name,
            "pkg_manager": self.pkg_manager,
            "is_immutable_ostree": self.is_immutable_ostree,
            "desktop": self.desktop,
            "session_type": self.session_type,
            "locale": self.locale,
            "is_hidpi_setup": self.is_hidpi_setup,
            "has_fractional_scaling": self.has_fractional_scaling,
            "monitors": [asdict(m) for m in self.monitors],
            "gnome_experimental_features": list(self.gnome_experimental_features),
            "gnome_enabled_extensions": list(self.gnome_enabled_extensions),
            "gnome_font_hinting": self.gnome_font_hinting,
            "gnome_font_antialiasing": self.gnome_font_antialiasing,
            "gnome_text_scaling_factor": self.gnome_text_scaling_factor,
            "xft_dpi": self.xft_dpi,
            "xcursor_size": self.xcursor_size,
            "en_locale_cjk_fallback": self.en_locale_cjk_fallback,
            "font_matches": {k: asdict(v) for k, v in self.font_matches.items()},
            "user_fontconfig_files": list(self.user_fontconfig_files),
            "user_fontconfig_errors": [{"file": f, "error": e} for f, e in self.user_fontconfig_errors],
            "flags_conf_files": sorted(self.flags_conf_files.keys()),
            "vscode_has_wayland": self.vscode_has_wayland,
            "flatpak_installed": self.flatpak_installed,
            "flatpak_has_fontconfig_ro": self.flatpak_has_fontconfig_ro,
            "flatpak_has_ozone_hint": self.flatpak_has_ozone_hint,
            "steam_installed": self.steam_installed,
            "jetbrains_detected": self.jetbrains_detected,
            "jetbrains_has_wltoolkit": self.jetbrains_has_wltoolkit,
            "gtk_ini_hinting_issues": list(self.gtk_ini_hinting_issues),
            "installed_apps": [
                {
                    "app_id": a.app_id,
                    "display_name": a.display_name,
                    "category": a.category,
                    "desktop_filename": a.desktop_filename,
                    "has_wayland_flag": a.has_wayland_flag,
                    "major_version": a.major_version,
                    "native_wayland_default": a.native_wayland_default,
                    "forces_x11": a.forces_x11,
                    "has_user_override": a.user_path is not None,
                }
                for a in self.installed_apps
            ],
        }


@dataclass(frozen=True)
class Finding:
    code: str  # CD000..CD012
    severity: str  # ERROR | WARN | INFO | OK
    title_en: str
    title_zh: str
    detail_en: str
    detail_zh: str
    suggestion_en: str = ""
    suggestion_zh: str = ""
    auto_fixable: bool = False
    category: str = ""  # scaling | apps | fontconfig | flatpak

    def to_dict(self, lang: str = "en") -> dict[str, Any]:
        return {
            "code": self.code,
            "severity": self.severity,
            "title": self.title_zh if lang == "zh" else self.title_en,
            "detail": self.detail_zh if lang == "zh" else self.detail_en,
            "suggestion": self.suggestion_zh if lang == "zh" else self.suggestion_en,
            "auto_fixable": self.auto_fixable,
            "category": self.category,
        }


@dataclass(frozen=True)
class FileAction:
    action_id: str
    category: str  # fontconfig | env | vscode | app
    target_path: Path
    description_en: str
    description_zh: str
    original_content: str | None
    new_content: str

    @property
    def is_noop(self) -> bool:
        return self.original_content == self.new_content


@dataclass(frozen=True)
class CommandAction:
    action_id: str
    category: str  # gsettings | flatpak | fc-cache
    command: tuple[str, ...]
    description_en: str
    description_zh: str
    gsettings_schema: str = ""
    gsettings_key: str = ""
    gsettings_prev: str = ""
