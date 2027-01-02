"""Read-only Linux display, HiDPI scaling, Fontconfig, and desktop app environment prober."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
from collections.abc import Callable
from pathlib import Path

from crispdesk.models import DesktopAppInfo, DisplaySnapshot, FontMatchInfo, MonitorInfo

CmdRunner = Callable[[list[str], dict[str, str] | None], tuple[int, str]]

TRACKED_APPS: tuple[tuple[str, str, str, tuple[str, ...]], ...] = (
    ("vscode", "VS Code", "electron", ("code.desktop", "code-insiders.desktop", "com.visualstudio.code.desktop")),
    ("cursor", "Cursor", "electron", ("cursor.desktop", "cursor-cursor.desktop")),
    ("windsurf", "Windsurf", "electron", ("windsurf.desktop",)),
    ("antigravity", "Antigravity", "electron", ("antigravity.desktop",)),
    ("kiro", "Kiro IDE", "electron", ("kiro.desktop", "dev.kiro.Kiro.desktop")),
    ("trae", "Trae IDE", "electron", ("trae.desktop", "com.trae.Trae.desktop")),
    ("cherrystudio", "Cherry Studio", "electron", ("cherrystudio.desktop", "cherry-studio.desktop", "com.cherryhq.CherryStudio.desktop")),
    ("logseq", "Logseq", "electron", ("logseq.desktop", "com.logseq.Logseq.desktop")),
    ("joplin", "Joplin", "electron", ("joplin.desktop", "net.cozic.joplin_desktop.desktop")),
    ("signal", "Signal Desktop", "electron", ("signal-desktop.desktop", "org.signal.Signal.desktop")),
    ("element", "Element Desktop", "electron", ("element-desktop.desktop", "im.riot.Riot.desktop")),
    ("anytype", "Anytype", "electron", ("anytype.desktop", "io.anytype.anytype.desktop")),
    ("typora", "Typora", "electron", ("typora.desktop",)),
    ("chrome", "Google Chrome", "chromium", ("google-chrome.desktop", "com.google.Chrome.desktop")),
    ("chromium", "Chromium", "chromium", ("chromium.desktop", "chromium-browser.desktop", "org.chromium.Chromium.desktop")),
    ("edge", "Microsoft Edge", "chromium", ("microsoft-edge.desktop", "com.microsoft.Edge.desktop")),
    ("brave", "Brave Browser", "chromium", ("brave-browser.desktop", "com.brave.Browser.desktop")),
    ("vivaldi", "Vivaldi Browser", "chromium", ("vivaldi-stable.desktop", "vivaldi-snapshot.desktop", "com.vivaldi.Vivaldi.desktop")),
    ("obsidian", "Obsidian", "electron", ("obsidian.desktop", "md.obsidian.Obsidian.desktop")),
    ("discord", "Discord", "electron", ("discord.desktop", "com.discordapp.Discord.desktop")),
    ("slack", "Slack", "electron", ("slack.desktop", "com.slack.Slack.desktop")),
    ("feishu", "Feishu / Lark", "electron", ("bytedance-feishu.desktop", "feishu.desktop", "lark.desktop")),
    ("qq", "QQ Linux", "electron", ("qq.desktop", "linuxqq.desktop")),
    ("wechat", "WeChat Linux", "qt", ("wechat.desktop", "wechat-universal.desktop")),
    ("wps", "WPS Office", "qt", ("wps-office-wps.desktop", "wps-office-et.desktop", "wps-office-wpp.desktop", "com.wps.Office.desktop")),
    ("telegram", "Telegram Desktop", "qt", ("org.telegram.desktop.desktop", "telegramdesktop.desktop")),
    ("anki", "Anki", "qt", ("anki.desktop", "net.ankiweb.Anki.desktop")),
    ("jetbrains", "JetBrains IDE", "jetbrains", ("jetbrains-idea.desktop", "jetbrains-pycharm.desktop", "jetbrains-clion.desktop", "jetbrains-goland.desktop")),
)

_WAYLAND_FLAG_TOKENS = (
    "--ozone-platform-hint=auto",
    "--ozone-platform=wayland",
    "ELECTRON_OZONE_PLATFORM_HINT=auto",
    "ELECTRON_OZONE_PLATFORM_HINT=wayland",
)

_X11_FORCE_FLAG_TOKENS = (
    "--ozone-platform=x11",
    "--ozone-platform-hint=x11",
    "ELECTRON_OZONE_PLATFORM_HINT=x11",
)

_CHROMIUM_NATIVE_WAYLAND_MIN_MAJOR = 140

_CHROMIUM_BIN_MAP: dict[str, tuple[str, ...]] = {
    "chrome": ("google-chrome-stable", "google-chrome"),
    "chromium": ("chromium", "chromium-browser"),
    "edge": ("microsoft-edge-stable", "microsoft-edge"),
    "brave": ("brave-browser", "brave"),
    "vivaldi": ("vivaldi-stable", "vivaldi"),
}

_APP_FLAGS_CONF_MAP: dict[str, tuple[str, ...]] = {
    "vscode": ("code-flags.conf", "electron-flags.conf"),
    "cursor": ("cursor-flags.conf", "electron-flags.conf"),
    "chrome": ("chrome-flags.conf",),
    "chromium": ("chromium-flags.conf",),
    "edge": ("edge-flags.conf", "microsoft-edge-flags.conf"),
    "brave": ("brave-flags.conf",),
    "obsidian": ("obsidian-flags.conf", "electron-flags.conf"),
    "discord": ("discord-flags.conf", "electron-flags.conf"),
    "slack": ("slack-flags.conf", "electron-flags.conf"),
}


def default_run_cmd(cmd: list[str], extra_env: dict[str, str] | None = None) -> tuple[int, str]:
    env = None
    if extra_env:
        env = {**os.environ, **extra_env}
    try:
        proc = subprocess.run(
            cmd,
            env=env,
            capture_output=True,
            text=True,
            timeout=6,
            check=False,
        )
        return proc.returncode, proc.stdout
    except (OSError, subprocess.TimeoutExpired):
        return 127, ""


def normalize_desktop(raw: str) -> str:
    low = (raw or "").lower()
    if "gnome" in low or "ubuntu" in low:
        return "gnome"
    if "kde" in low or "plasma" in low:
        return "kde"
    if "hyprland" in low:
        return "hyprland"
    if "sway" in low:
        return "sway"
    if "xfce" in low:
        return "xfce"
    return "unknown"


def parse_fc_match_line(line: str, query: str) -> FontMatchInfo | None:
    stripped = line.strip()
    if not stripped or ":" not in stripped:
        return None
    filename, rest = stripped.split(":", 1)
    quoted = re.findall(r'"([^"]*)"', rest)
    family = quoted[0] if quoted else rest.strip()
    style = quoted[1] if len(quoted) > 1 else ""
    return FontMatchInfo(query=query, family=family, style=style, filename=filename.strip())


def parse_monitors_xml(xml_text: str) -> list[MonitorInfo]:
    """Parse GNOME/Mutter `~/.config/monitors.xml` into MonitorInfo records."""
    monitors: list[MonitorInfo] = []
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return monitors

    # Pick the last <configuration> block (most recently saved by GNOME Control Center)
    configs = root.findall("configuration")
    if not configs:
        return monitors
    cfg = configs[-1]
    for lm in cfg.findall("logicalmonitor"):
        scale = 1.0
        scale_el = lm.find("scale")
        if scale_el is not None and scale_el.text:
            try:
                scale = float(scale_el.text.strip())
            except ValueError:
                scale = 1.0
        primary = (lm.findtext("primary") or "").strip().lower() == "yes"
        for mon in lm.findall("monitor"):
            conn = (mon.findtext("monitorspec/connector") or "unknown").strip()
            w_txt = mon.findtext("mode/width") or "0"
            h_txt = mon.findtext("mode/height") or "0"
            try:
                w, h = int(w_txt.strip()), int(h_txt.strip())
            except ValueError:
                w, h = 0, 0
            if w > 0 and h > 0:
                monitors.append(MonitorInfo(connector=conn, width=w, height=h, scale=scale, primary=primary))
    return monitors


def parse_xrandr_monitors(xrandr_out: str) -> list[MonitorInfo]:
    """Fallback monitor resolution parser from `xrandr --current`."""
    monitors: list[MonitorInfo] = []
    for line in xrandr_out.splitlines():
        m = re.match(r"^([A-Za-z0-9_-]+)\s+connected\s+(primary\s+)?(\d+)x(\d+)\+", line)
        if m:
            monitors.append(
                MonitorInfo(
                    connector=m.group(1),
                    width=int(m.group(3)),
                    height=int(m.group(4)),
                    scale=1.0,
                    primary=bool(m.group(2)),
                )
            )
    return monitors


def strip_jsonc_comments(raw: str) -> str:
    """Strip `//` and `/* ... */` comments outside double-quoted strings for VS Code `argv.json`."""
    out: list[str] = []
    i = 0
    n = len(raw)
    in_str = False
    while i < n:
        ch = raw[i]
        if in_str:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(raw[i + 1])
                i += 2
                continue
            if ch == '"':
                in_str = False
            i += 1
            continue
        if ch == '"':
            in_str = True
            out.append(ch)
            i += 1
            continue
        if ch == "/" and i + 1 < n and raw[i + 1] == "/":
            while i < n and raw[i] != "\n":
                i += 1
            continue
        if ch == "/" and i + 1 < n and raw[i + 1] == "*":
            i += 2
            while i + 1 < n and not (raw[i] == "*" and raw[i + 1] == "/"):
                i += 1
            i += 2
            continue
        out.append(ch)
        i += 1
    # Remove trailing commas before `}` or `]`
    cleaned = "".join(out)
    return re.sub(r",(\s*[}\]])", r"\1", cleaned)


class DisplayProbe:
    """Read-only environment collector for Linux HiDPI and CJK Fontconfig diagnostics."""

    def __init__(
        self,
        *,
        root_dir: Path | None = None,
        home_dir: Path | None = None,
        env: dict[str, str] | None = None,
        run_cmd: CmdRunner | None = None,
    ) -> None:
        self.root_dir = Path("/") if root_dir is None else root_dir
        self.home_dir = Path.home() if home_dir is None else home_dir
        self.env = dict(os.environ) if env is None else dict(env)
        self.run_cmd: CmdRunner = default_run_cmd if run_cmd is None else run_cmd

    def _sys_path(self, abs_posix: str) -> Path:
        return self.root_dir / abs_posix.lstrip("/")

    def _read_os_release(self) -> tuple[str, str, str, bool]:
        p = self._sys_path("/etc/os-release")
        data: dict[str, str] = {}
        if p.is_file():
            for line in p.read_text(encoding="utf-8", errors="ignore").splitlines():
                if "=" in line and not line.lstrip().startswith("#"):
                    k, v = line.split("=", 1)
                    data[k.strip()] = v.strip().strip('"').strip("'")
        os_id = data.get("ID", "unknown").lower()
        variant_id = data.get("VARIANT_ID", "").lower()
        immutable_ids = {"bazzite", "aurora", "bluefin", "silverblue", "kinoite"}
        immutable_variants = {"silverblue", "kinoite", "sericea", "sway-atomic", "budgie-atomic", "cosmic-atomic", "bazzite"}
        is_immutable = (
            os_id in immutable_ids
            or variant_id in immutable_variants
            or self._sys_path("/run/ostree-booted").exists()
        )
        return (
            os_id,
            data.get("ID_LIKE", "").lower(),
            data.get("PRETTY_NAME", data.get("NAME", "Unknown Linux")),
            is_immutable,
        )

    def _detect_monitors(self) -> list[MonitorInfo]:
        mon_xml = self.home_dir / ".config" / "monitors.xml"
        if mon_xml.is_file():
            parsed = parse_monitors_xml(mon_xml.read_text(encoding="utf-8", errors="ignore"))
            if parsed:
                return parsed
        rc, out = self.run_cmd(["xrandr", "--current"], None)
        if rc == 0 and out.strip():
            return parse_xrandr_monitors(out)
        return []

    def _detect_gnome_settings(self) -> tuple[tuple[str, ...], tuple[str, ...], str, str, float]:
        exp_features: tuple[str, ...] = ()
        enabled_exts: tuple[str, ...] = ()
        hinting = ""
        aa = ""
        text_scale = 1.0

        rc, out = self.run_cmd(["gsettings", "get", "org.gnome.mutter", "experimental-features"], None)
        if rc == 0:
            exp_features = tuple(re.findall(r"'([^']+)'", out))

        rc, out = self.run_cmd(["gsettings", "get", "org.gnome.shell", "enabled-extensions"], None)
        if rc == 0:
            enabled_exts = tuple(re.findall(r"'([^']+)'", out))

        rc, out = self.run_cmd(["gsettings", "get", "org.gnome.desktop.interface", "font-hinting"], None)
        if rc == 0:
            hinting = out.strip().strip("'\"")

        rc, out = self.run_cmd(["gsettings", "get", "org.gnome.desktop.interface", "font-antialiasing"], None)
        if rc == 0:
            aa = out.strip().strip("'\"")

        rc, out = self.run_cmd(["gsettings", "get", "org.gnome.desktop.interface", "text-scaling-factor"], None)
        if rc == 0:
            try:
                text_scale = float(out.strip())
            except ValueError:
                text_scale = 1.0

        return exp_features, enabled_exts, hinting, aa, text_scale

    def _detect_xft_dpi(self) -> float | None:
        sources: list[str] = []
        rc, out = self.run_cmd(["xrdb", "-query"], None)
        if rc == 0 and out.strip():
            sources.append(out)
        xres = self.home_dir / ".Xresources"
        if xres.is_file():
            try:
                sources.append(xres.read_text(encoding="utf-8", errors="ignore"))
            except OSError:
                pass
        for txt in sources:
            for line in txt.splitlines():
                m = re.match(r"^\s*Xft\.dpi\s*:\s*([0-9]+(?:\.[0-9]+)?)", line)
                if m:
                    try:
                        return float(m.group(1))
                    except ValueError:
                        pass
        return None

    def _detect_xcursor_size(self, merged_env: dict[str, str]) -> int | None:
        raw_env = merged_env.get("XCURSOR_SIZE", "").strip()
        if raw_env.isdigit():
            val = int(raw_env)
            if val > 0:
                return val
        sources: list[str] = []
        rc, out = self.run_cmd(["xrdb", "-query"], None)
        if rc == 0 and out.strip():
            sources.append(out)
        xres = self.home_dir / ".Xresources"
        if xres.is_file():
            try:
                sources.append(xres.read_text(encoding="utf-8", errors="ignore"))
            except OSError:
                pass
        for txt in sources:
            for line in txt.splitlines():
                m = re.match(r"^\s*Xcursor\.size\s*:\s*([0-9]+)", line)
                if m:
                    val = int(m.group(1))
                    if val > 0:
                        return val
        return None

    def _detect_env_d(self) -> dict[str, str]:
        found: dict[str, str] = {}
        files: list[Path] = []
        env_d = self.home_dir / ".config" / "environment.d"
        if env_d.is_dir():
            files.extend(sorted(env_d.glob("*.conf")))
        plasma_env = self.home_dir / ".config" / "plasma-workspace" / "env"
        if plasma_env.is_dir():
            files.extend(sorted(plasma_env.glob("*.sh")))
        uwsm_dir = self.home_dir / ".config" / "uwsm"
        if uwsm_dir.is_dir():
            for name in ("env", "env-hyprland", "env-sway"):
                p_u = uwsm_dir / name
                if p_u.is_file():
                    files.append(p_u)
        for p in files:
            try:
                for line in p.read_text(encoding="utf-8", errors="ignore").splitlines():
                    s = line.strip()
                    if not s or s.startswith("#") or "=" not in s:
                        continue
                    if s.startswith("export "):
                        s = s[len("export "):].strip()
                    k, v = s.split("=", 1)
                    found[k.strip()] = v.strip().strip('"').strip("'")
            except OSError:
                continue
        return found

    def _detect_fonts(self) -> tuple[dict[str, FontMatchInfo], str, set[str]]:
        matches: dict[str, FontMatchInfo] = {}
        for q in ("sans-serif", "sans-serif:lang=zh-cn", "serif:lang=zh-cn", "monospace", "Microsoft YaHei", "SimSun", "emoji"):
            rc, out = self.run_cmd(["fc-match", q], None)
            if rc == 0 and out.strip():
                info = parse_fc_match_line(out.splitlines()[0], q)
                if info is not None:
                    matches[q] = info

        # Crucial real-world check: what CJK font does English locale fall back to for `sans-serif`?
        en_cjk = ""
        rc, out = self.run_cmd(["fc-match", "-s", "sans-serif"], {"LANG": "en_US.UTF-8", "LC_ALL": "en_US.UTF-8"})
        if rc == 0:
            for line in out.splitlines():
                info = parse_fc_match_line(line, "sans-serif")
                if info and any(
                    tok in info.family.lower()
                    for tok in ("cjk", "han sans", "han serif", "harmonyos", "wenquanyi", "wqy", "lxgw", "sarasa", "uming", "ukai", "droid sans fallback", "pingfang", "yahei")
                ):
                    en_cjk = info.family
                    break

        installed: set[str] = set()
        rc, out = self.run_cmd(["fc-list", ":", "family"], None)
        if rc == 0:
            for line in out.splitlines():
                for part in line.split(","):
                    fam = part.strip()
                    if fam:
                        installed.add(fam)

        return matches, en_cjk, installed

    def _detect_user_fontconfig(self) -> tuple[list[str], str, tuple[tuple[str, str], ...]]:
        files: list[str] = []
        texts: list[str] = []
        xml_errors: list[tuple[str, str]] = []
        candidates: list[Path] = [self.home_dir / ".config" / "fontconfig" / "fonts.conf"]
        conf_d = self.home_dir / ".config" / "fontconfig" / "conf.d"
        if conf_d.is_dir():
            candidates.extend(sorted(conf_d.glob("*.conf")))
        for p in candidates:
            if p.is_file():
                files.append(str(p))
                try:
                    raw = p.read_text(encoding="utf-8", errors="ignore")
                except OSError:
                    continue
                texts.append(raw)
                if raw.strip():
                    try:
                        ET.fromstring(raw)
                    except ET.ParseError as exc:
                        xml_errors.append((str(p), str(exc)))
        return files, "\n".join(texts), tuple(xml_errors)

    def _detect_vscode_argv(self) -> tuple[Path | None, str, bool]:
        p = self.home_dir / ".vscode" / "argv.json"
        if not p.is_file():
            return None, "", False
        txt = p.read_text(encoding="utf-8", errors="ignore")
        has_wl = '"ozone-platform"' in txt and ('"wayland"' in txt or '"auto"' in txt)
        return p, txt, has_wl

    def _detect_flags_conf_files(self) -> dict[str, str]:
        cfg = self.home_dir / ".config"
        found: dict[str, str] = {}
        if not cfg.is_dir():
            return found
        for p in sorted(cfg.glob("*-flags.conf")):
            if p.is_file():
                try:
                    found[p.name] = p.read_text(encoding="utf-8", errors="ignore")
                except OSError:
                    continue
        return found

    def _read_optional_config(self, rel_path: str) -> str:
        p = self.home_dir / rel_path
        if not p.is_file():
            return ""
        try:
            return p.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            return ""

    def _detect_apps(self, flags_conf: dict[str, str]) -> list[DesktopAppInfo]:
        sys_dirs = [
            self._sys_path("/usr/share/applications"),
            self._sys_path("/usr/local/share/applications"),
            self._sys_path("/var/lib/snapd/desktop/applications"),
            self._sys_path("/var/lib/flatpak/exports/share/applications"),
        ]
        user_dir = self.home_dir / ".local" / "share" / "applications"
        found: list[DesktopAppInfo] = []
        seen_files: set[str] = set()

        for app_id, disp, cat, filenames in TRACKED_APPS:
            for fname in filenames:
                if fname in seen_files:
                    continue
                sys_p = next((d / fname for d in sys_dirs if (d / fname).is_file()), None)
                usr_p = (user_dir / fname) if (user_dir / fname).is_file() else None
                active = usr_p or sys_p
                if active is None:
                    continue
                seen_files.add(fname)
                try:
                    txt = active.read_text(encoding="utf-8", errors="ignore")
                except OSError:
                    continue
                exec_lines = tuple(ln.strip() for ln in txt.splitlines() if ln.strip().startswith("Exec="))
                has_wl = any(tok in ln for ln in exec_lines for tok in _WAYLAND_FLAG_TOKENS)
                forces_x11 = any(tok in ln for ln in exec_lines for tok in _X11_FORCE_FLAG_TOKENS)
                for conf_name in _APP_FLAGS_CONF_MAP.get(app_id, ()):
                    conf_txt = flags_conf.get(conf_name, "")
                    active_lines = [ln.strip() for ln in conf_txt.splitlines() if ln.strip() and not ln.strip().startswith("#")]
                    if not has_wl and any(tok in ln for ln in active_lines for tok in _WAYLAND_FLAG_TOKENS):
                        has_wl = True
                    if any(tok in ln for ln in active_lines for tok in _X11_FORCE_FLAG_TOKENS):
                        forces_x11 = True
                major_ver = self._probe_chromium_major(app_id, exec_lines) if cat == "chromium" else 0
                native_wl_default = (
                    cat == "chromium"
                    and major_ver >= _CHROMIUM_NATIVE_WAYLAND_MIN_MAJOR
                    and not forces_x11
                )
                found.append(
                    DesktopAppInfo(
                        app_id=app_id,
                        display_name=disp,
                        category=cat,
                        desktop_filename=fname,
                        system_path=sys_p,
                        user_path=usr_p,
                        active_path=active,
                        exec_lines=exec_lines,
                        has_wayland_flag=has_wl,
                        major_version=major_ver,
                        native_wayland_default=native_wl_default,
                        forces_x11=forces_x11,
                    )
                )
        return found

    def _probe_chromium_major(self, app_id: str, exec_lines: tuple[str, ...]) -> int:
        candidates: list[str] = []
        for ln in exec_lines:
            rhs = ln.split("=", 1)[1].strip() if "=" in ln else ""
            if not rhs:
                continue
            tok = rhs.split()[0].strip('"').strip("'")
            if tok and tok not in {"env", "/usr/bin/env"} and tok not in candidates:
                candidates.append(tok)
        for fb in _CHROMIUM_BIN_MAP.get(app_id, ()):
            if fb not in candidates:
                candidates.append(fb)
        for bin_cmd in candidates:
            if self.run_cmd is default_run_cmd:
                if os.path.isabs(bin_cmd):
                    if not Path(bin_cmd).is_file():
                        continue
                elif not shutil.which(bin_cmd):
                    continue
            rc, out = self.run_cmd([bin_cmd, "--version"], None)
            if rc == 0 and out:
                m = re.search(r"\b(\d{2,3})\.\d+\.\d+", out)
                if m:
                    return int(m.group(1))
        return 0

    def _detect_flatpak(self) -> tuple[bool, bool, bool]:
        if self.run_cmd is default_run_cmd and not shutil.which("flatpak"):
            return False, False, False
        rc, out = self.run_cmd(["flatpak", "override", "--user", "--show"], None)
        if rc == 127:
            return False, False, False
        has_fc = "xdg-config/fontconfig" in out
        has_ozone = "ELECTRON_OZONE_PLATFORM_HINT=" in out
        return True, has_fc, has_ozone

    def _detect_steam(self) -> bool:
        steam_desktops = ("steam.desktop", "steam-native.desktop", "com.valvesoftware.Steam.desktop")
        dirs = [
            self._sys_path("/usr/share/applications"),
            self._sys_path("/usr/local/share/applications"),
            self._sys_path("/var/lib/flatpak/exports/share/applications"),
            self.home_dir / ".local" / "share" / "applications",
        ]
        for d in dirs:
            for name in steam_desktops:
                if (d / name).is_file():
                    return True
        return (self.home_dir / ".local" / "share" / "Steam").is_dir()

    def _infer_graphical_session(self, os_id: str, desktop: str) -> str | None:
        gdm_conf = self._sys_path("/etc/gdm3/custom.conf")
        if not gdm_conf.is_file():
            gdm_conf = self._sys_path("/etc/gdm/custom.conf")
        if gdm_conf.is_file():
            try:
                for line in gdm_conf.read_text(encoding="utf-8", errors="ignore").splitlines():
                    s = line.strip()
                    if not s.startswith("#") and s.lower().replace(" ", "") == "waylandenable=false":
                        return "x11"
            except OSError:
                pass
        if desktop in {"gnome", "kde", "hyprland", "sway"} and os_id in {
            "ubuntu",
            "debian",
            "fedora",
            "arch",
            "cachyos",
            "endeavouros",
            "manjaro",
            "nobara",
            "bazzite",
            "opensuse-tumbleweed",
            "opensuse-leap",
            "opensuse-slowroll",
        } or (desktop in {"gnome", "kde", "hyprland", "sway"} and os_id.startswith("opensuse")):
            return "wayland"
        return None

    def collect(self, *, session_override: str | None = None) -> DisplaySnapshot:
        os_id, os_id_like, os_name, is_immutable_ostree = self._read_os_release()
        raw_desktop = self.env.get("XDG_CURRENT_DESKTOP") or self.env.get("DESKTOP_SESSION") or ""
        desktop = normalize_desktop(raw_desktop)
        if desktop == "unknown":
            if self._sys_path("/usr/bin/gnome-shell").exists():
                desktop = "gnome"
            elif self._sys_path("/usr/bin/plasmashell").exists():
                desktop = "kde"
        session = (session_override or self.env.get("XDG_SESSION_TYPE") or "").lower()
        if not session:
            if self.env.get("WAYLAND_DISPLAY"):
                session = "wayland"
            elif self.env.get("DISPLAY"):
                session = "x11"
            else:
                session = "unknown"
        if session in {"tty", "unknown"} and desktop != "unknown":
            inferred = self._infer_graphical_session(os_id, desktop)
            if inferred:
                session = inferred

        monitors = self._detect_monitors()
        exp_feats, enabled_exts, hinting, aa, text_scale = (
            self._detect_gnome_settings() if desktop == "gnome" else ((), (), "", "", 1.0)
        )
        xft_dpi = self._detect_xft_dpi()
        env_d_vars = self._detect_env_d()
        merged_env = {**env_d_vars, **self.env}
        xcursor_size = self._detect_xcursor_size(merged_env)
        font_matches, en_cjk, installed_fonts = self._detect_fonts()
        fc_files, fc_text, fc_errors = self._detect_user_fontconfig()
        flags_conf = self._detect_flags_conf_files()
        hypr_conf = self._read_optional_config(".config/hypr/hyprland.conf")
        kwinrc_txt = self._read_optional_config(".config/kwinrc")
        sway_conf = self._read_optional_config(".config/sway/config")
        vscode_path, vscode_text, vscode_wl = self._detect_vscode_argv()
        if not vscode_wl and any(tok in flags_conf.get("code-flags.conf", "") for tok in _WAYLAND_FLAG_TOKENS):
            vscode_wl = True
        apps = self._detect_apps(flags_conf)
        fp_installed, fp_fc, fp_ozone = self._detect_flatpak()
        steam_installed = self._detect_steam()
        jb_detected, jb_wl = self._detect_jetbrains_wayland(apps)
        gtk_ini_issues = self._detect_gtk_ini_hinting_issues()

        return DisplaySnapshot(
            os_id=os_id,
            os_id_like=os_id_like,
            os_name=os_name,
            is_immutable_ostree=is_immutable_ostree,
            desktop=desktop,
            session_type=session,
            locale=self.env.get("LANG") or self.env.get("LC_ALL") or "",
            monitors=monitors,
            gnome_experimental_features=exp_feats,
            gnome_enabled_extensions=enabled_exts,
            gnome_font_hinting=hinting,
            gnome_font_antialiasing=aa,
            gnome_text_scaling_factor=text_scale,
            xft_dpi=xft_dpi,
            xcursor_size=xcursor_size,
            env_vars=merged_env,
            env_d_vars=env_d_vars,
            font_matches=font_matches,
            en_locale_cjk_fallback=en_cjk,
            installed_font_families=installed_fonts,
            user_fontconfig_files=fc_files,
            user_fontconfig_text=fc_text,
            user_fontconfig_errors=fc_errors,
            vscode_argv_path=vscode_path,
            vscode_argv_text=vscode_text,
            vscode_has_wayland=vscode_wl,
            installed_apps=apps,
            flags_conf_files=flags_conf,
            hyprland_conf_text=hypr_conf,
            kwinrc_text=kwinrc_txt,
            sway_conf_text=sway_conf,
            flatpak_installed=fp_installed,
            flatpak_has_fontconfig_ro=fp_fc,
            flatpak_has_ozone_hint=fp_ozone,
            steam_installed=steam_installed,
            jetbrains_detected=jb_detected,
            jetbrains_has_wltoolkit=jb_wl,
            gtk_ini_hinting_issues=gtk_ini_issues,
            home_dir=self.home_dir,
        )

    def _detect_gtk_ini_hinting_issues(self) -> tuple[str, ...]:
        """Check ~/.config/gtk-{3,4}.0/settings.ini for aggressive hintfull or disabled antialiasing."""
        issues: list[str] = []
        for rel in (".config/gtk-3.0/settings.ini", ".config/gtk-4.0/settings.ini"):
            p = self.home_dir / rel
            if not p.is_file():
                continue
            try:
                text = p.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            for line in text.splitlines():
                stripped = line.strip()
                if not stripped or stripped.startswith(("#", ";")) or "=" not in stripped:
                    continue
                k, v = stripped.split("=", 1)
                k = k.strip().lower()
                v = v.strip().lower()
                if k == "gtk-xft-hintstyle" and v == "hintfull":
                    issues.append(f"{rel}: gtk-xft-hintstyle=hintfull")
                elif k == "gtk-xft-antialias" and v in {"0", "false"}:
                    issues.append(f"{rel}: gtk-xft-antialias={v}")
        return tuple(issues)

    def _detect_jetbrains_wayland(self, apps: list[DesktopAppInfo]) -> tuple[bool, bool]:
        """Detect JetBrains / Android Studio configs and whether -Dawt.toolkit.name=WLToolkit is enabled."""
        detected = any(a.category == "jetbrains" for a in apps)
        has_wl = False
        roots = [self.home_dir / ".config/JetBrains", self.home_dir / ".config/Google"]
        for root in roots:
            if not root.is_dir():
                continue
            try:
                for sub in sorted(root.iterdir()):
                    if not sub.is_dir():
                        continue
                    if root.name == "Google" and not sub.name.lower().startswith("androidstudio"):
                        continue
                    detected = True
                    for vm in sub.glob("*.vmoptions"):
                        try:
                            txt = vm.read_text(encoding="utf-8", errors="ignore")
                        except OSError:
                            continue
                        if "-Dawt.toolkit.name=WLToolkit" in txt:
                            has_wl = True
            except OSError:
                continue
        return detected, has_wl
