"""Comprehensive unit, adversarial, and end-to-end tests for crispdesk."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from contextlib import redirect_stdout
from pathlib import Path

from crispdesk import __version__
from crispdesk.backup import list_snapshots, restore_snapshot
from crispdesk.cli import main
from crispdesk.doctor import render_doctor_report, run_diagnostics
from crispdesk.fixer import apply_fixes, build_fontconfig_xml, plan_fixes, render_fix_plan
from crispdesk.preview import render_preview_html, write_preview_html
from crispdesk.probe import DisplayProbe, parse_monitors_xml, parse_xrandr_monitors, strip_jsonc_comments

SAMPLE_MONITORS_XML = """<monitors version="2">
  <configuration>
    <logicalmonitor>
      <x>0</x><y>0</y>
      <scale>1.5</scale>
      <primary>yes</primary>
      <monitor>
        <monitorspec><connector>eDP-1</connector></monitorspec>
        <mode><width>2880</width><height>1800</height></mode>
      </monitor>
    </logicalmonitor>
  </configuration>
</monitors>
"""


class CrispdeskTests(unittest.TestCase):
    def _make_probe(
        self,
        root: Path,
        home: Path,
        *,
        os_release: str,
        desktop: str = "ubuntu:GNOME",
        session: str = "wayland",
        locale: str = "en_US.UTF-8",
        gsettings_map: dict[tuple[str, str], str] | None = None,
        fc_map: dict[str, str] | None = None,
        fc_s_out: str = 'NotoSans-Regular.ttf: "Noto Sans" "Regular"\nNotoSansCJK-Regular.ttc: "Noto Sans CJK JP" "Regular"\n',
        fc_list_out: str = "Ubuntu Sans\nNoto Sans\nNoto Sans CJK SC\nNoto Serif CJK SC\nJetBrains Mono\nNoto Sans Mono CJK SC\n",
        flatpak_out: str | None = "",
    ) -> DisplayProbe:
        etc = root / "etc"
        etc.mkdir(parents=True, exist_ok=True)
        (etc / "os-release").write_text(os_release, encoding="utf-8")

        gs = gsettings_map or {
            ("org.gnome.mutter", "experimental-features"): "@as []",
            ("org.gnome.desktop.interface", "font-hinting"): "'full'",
            ("org.gnome.desktop.interface", "font-antialiasing"): "'rgba'",
            ("org.gnome.desktop.interface", "text-scaling-factor"): "1.0",
        }
        fm = fc_map or {
            "sans-serif": 'NotoSans-Regular.ttf: "Noto Sans" "Regular"',
            "sans-serif:lang=zh-cn": 'NotoSansCJK-Regular.ttc: "Noto Sans CJK JP" "Regular"',
            "serif:lang=zh-cn": 'NotoSerifCJK-Regular.ttc: "Noto Serif CJK SC" "Regular"',
            "monospace": 'DejaVuSansMono.ttf: "DejaVu Sans Mono" "Book"',
            "Microsoft YaHei": 'NotoSansCJK-Regular.ttc: "Noto Sans CJK SC" "Regular"',
            "SimSun": 'NotoSerifCJK-Regular.ttc: "Noto Serif CJK SC" "Regular"',
        }

        def fake_runner(cmd: list[str], extra_env: dict[str, str] | None = None) -> tuple[int, str]:
            del extra_env
            if cmd[:2] == ["gsettings", "get"] and len(cmd) >= 4:
                val = gs.get((cmd[2], cmd[3]))
                return (0, val) if val is not None else (1, "")
            if cmd[:2] == ["fc-match", "-s"]:
                return 0, fc_s_out
            if cmd[0] == "fc-match" and len(cmd) >= 2:
                val = fm.get(cmd[1])
                return (0, val) if val is not None else (1, "")
            if cmd[:2] == ["fc-list", ":"]:
                return 0, fc_list_out
            if cmd[0] == "flatpak":
                if flatpak_out is None:
                    return 127, ""
                return 0, flatpak_out
            return 1, ""

        return DisplayProbe(
            root_dir=root,
            home_dir=home,
            env={"XDG_CURRENT_DESKTOP": desktop, "XDG_SESSION_TYPE": session, "LANG": locale},
            run_cmd=fake_runner,
        )

    def test_monitors_xml_and_xrandr_and_jsonc_parsers(self) -> None:
        mons = parse_monitors_xml(SAMPLE_MONITORS_XML)
        self.assertEqual(len(mons), 1)
        self.assertEqual(mons[0].connector, "eDP-1")
        self.assertEqual(mons[0].width, 2880)
        self.assertTrue(mons[0].is_hidpi)
        self.assertTrue(mons[0].is_fractional)

        xr = parse_xrandr_monitors("DP-1 connected primary 3840x2160+0+0 (normal)\nHDMI-1 disconnected\n")
        self.assertEqual(len(xr), 1)
        self.assertEqual(xr[0].width, 3840)

        cleaned = strip_jsonc_comments('// comment\n{"a": "http://x", /* block */ "b": 1,}\n')
        self.assertEqual(json.loads(cleaned), {"a": "http://x", "b": 1})

    def test_ubuntu_wayland_fractional_scaling_and_jp_hijack_full_cycle(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "root"
            home = Path(tmp) / "home"
            (home / ".config").mkdir(parents=True)
            (home / ".config" / "monitors.xml").write_text(SAMPLE_MONITORS_XML, encoding="utf-8")
            (home / ".vscode").mkdir(parents=True)
            orig_argv = '// VS Code runtime args\n{\n  "enable-crash-reporter": false\n}\n'
            (home / ".vscode" / "argv.json").write_text(orig_argv, encoding="utf-8")

            apps_dir = root / "usr/share/applications"
            apps_dir.mkdir(parents=True)
            (apps_dir / "google-chrome.desktop").write_text(
                "[Desktop Entry]\nName=Google Chrome\nExec=/usr/bin/google-chrome-stable %U\nType=Application\n",
                encoding="utf-8",
            )
            (apps_dir / "jetbrains-pycharm.desktop").write_text(
                "[Desktop Entry]\nName=PyCharm\nExec=/opt/pycharm/bin/pycharm.sh %f\nType=Application\n",
                encoding="utf-8",
            )

            probe = self._make_probe(
                root,
                home,
                os_release='NAME="Ubuntu"\nPRETTY_NAME="Ubuntu 24.04.5 LTS"\nID=ubuntu\n',
            )
            snap = probe.collect()
            self.assertTrue(snap.is_hidpi_setup)
            self.assertTrue(snap.has_fractional_scaling)
            self.assertEqual(snap.pkg_manager, "apt")

            findings = run_diagnostics(snap)
            codes = {f.code for f in findings}
            for expected in ("CD001", "CD002", "CD003", "CD004", "CD005", "CD006", "CD008", "CD009", "CD010", "CD011", "CD012"):
                self.assertIn(expected, codes)

            # Bilingual doctor report renders cleanly
            self.assertIn("Noto Sans CJK JP", render_doctor_report(snap, findings, lang="zh"))
            self.assertIn("CD001", render_doctor_report(snap, findings, lang="en"))

            # Plan fixes -> verify generated Fontconfig XML is valid XML and uses grayscale for HiDPI
            file_actions, cmd_actions = plan_fixes(snap, profile="auto")
            plan_txt = render_fix_plan(file_actions, cmd_actions, lang="en")
            self.assertIn("64-crispdesk-cjk.conf", plan_txt)
            self.assertIn("xwayland-native-scaling", plan_txt)

            fc_action = next(fa for fa in file_actions if fa.action_id == "fontconfig:cjk")
            ET.fromstring(fc_action.new_content)
            self.assertIn("<const>none</const>", fc_action.new_content)
            self.assertIn("<bool>false</bool>", fc_action.new_content)  # embeddedbitmap=false
            self.assertIn("Noto Sans CJK SC", fc_action.new_content)
            self.assertIn('binding="strong"', fc_action.new_content)  # beats system 60-latin.conf DejaVu Sans Mono

            # Apply fixes atomically (without mutating host gsettings/fc-cache)
            res = apply_fixes(file_actions, cmd_actions, home_dir=home, run_commands=False)
            self.assertTrue(res["applied"])
            self.assertGreaterEqual(res["files_written"], 4)
            self.assertTrue((home / ".config/fontconfig/conf.d/64-crispdesk-cjk.conf").is_file())
            self.assertTrue((home / ".config/environment.d/65-crispdesk.conf").is_file())
            self.assertIn('"ozone-platform": "wayland"', (home / ".vscode/argv.json").read_text(encoding="utf-8"))
            chrome_usr = home / ".local/share/applications/google-chrome.desktop"
            self.assertTrue(chrome_usr.is_file())
            self.assertIn("--ozone-platform-hint=auto", chrome_usr.read_text(encoding="utf-8"))
            # System .desktop MUST remain untouched
            self.assertNotIn("--ozone-platform-hint", (apps_dir / "google-chrome.desktop").read_text(encoding="utf-8"))

            # Re-planning after apply produces zero file actions (idempotence)
            snap_after = self._make_probe(
                root,
                home,
                os_release='NAME="Ubuntu"\nPRETTY_NAME="Ubuntu 24.04.5 LTS"\nID=ubuntu\n',
                gsettings_map={
                    ("org.gnome.mutter", "experimental-features"): "['scale-monitor-framebuffer', 'xwayland-native-scaling']",
                    ("org.gnome.desktop.interface", "font-hinting"): "'slight'",
                    ("org.gnome.desktop.interface", "font-antialiasing"): "'grayscale'",
                    ("org.gnome.desktop.interface", "text-scaling-factor"): "1.0",
                },
                fc_map={
                    "sans-serif": 'UbuntuSans.ttf: "Ubuntu Sans" "Regular"',
                    "sans-serif:lang=zh-cn": 'NotoSansCJK-Regular.ttc: "Noto Sans CJK SC" "Regular"',
                    "monospace": 'JetBrainsMono.ttf: "JetBrains Mono" "Regular"',
                },
                fc_s_out='UbuntuSans.ttf: "Ubuntu Sans" "Regular"\nNotoSansCJK-Regular.ttc: "Noto Sans CJK SC" "Regular"\n',
                flatpak_out="filesystems=xdg-config/fontconfig:ro\nELECTRON_OZONE_PLATFORM_HINT=auto\n",
            ).collect()
            fa2, ca2 = plan_fixes(snap_after, profile="auto")
            self.assertEqual(fa2, [])
            self.assertEqual(ca2, [])

            # Restore snapshot restores original argv.json and removes newly created crispdesk files
            snaps = list_snapshots(home)
            self.assertEqual(len(snaps), 1)
            rres = restore_snapshot("latest", home_dir=home, run_side_effects=False)
            self.assertEqual(rres["restored_files"], 1)  # argv.json
            self.assertGreaterEqual(rres["removed_files"], 3)
            self.assertEqual((home / ".vscode/argv.json").read_text(encoding="utf-8"), orig_argv)
            self.assertFalse((home / ".config/fontconfig/conf.d/64-crispdesk-cjk.conf").exists())
            self.assertFalse(chrome_usr.exists())

    def test_backup_tamper_detection_blocks_corrupt_restore(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "root"
            home = Path(tmp) / "home"
            (home / ".vscode").mkdir(parents=True)
            (home / ".vscode/argv.json").write_text('{"x": 1}\n', encoding="utf-8")
            snap = self._make_probe(root, home, os_release="ID=fedora\n").collect()
            self.assertEqual(snap.pkg_manager, "dnf")
            fa, ca = plan_fixes(snap, include_fonts=False, include_scaling=False)
            res = apply_fixes(fa, ca, home_dir=home, run_commands=False)
            # Corrupt the backed-up blob
            blob = next((Path(str(res["snapshot_path"])) / "files").iterdir())
            blob.write_bytes(b"TAMPERED")
            with self.assertRaises(ValueError):
                restore_snapshot("latest", home_dir=home, run_side_effects=False)

    def test_1080p_profile_and_missing_cjk_font_across_pacman_and_dnf(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "root"
            home = Path(tmp) / "home"
            home.mkdir()
            snap_arch = self._make_probe(
                root,
                home,
                os_release="ID=cachyos\nID_LIKE=arch\n",
                desktop="KDE",
                fc_list_out="DejaVu Sans\nLiberation Mono\n",
            ).collect()
            self.assertEqual(snap_arch.pkg_manager, "pacman")
            findings = {f.code: f for f in run_diagnostics(snap_arch)}
            self.assertIn("CD007", findings)
            self.assertIn("pacman -S --needed", findings["CD007"].suggestion_en)

            xml_1080p = build_fontconfig_xml(snap_arch, effective_profile="1080p")
            ET.fromstring(xml_1080p)
            self.assertIn("<const>rgb</const>", xml_1080p)
            self.assertIn("<const>lcddefault</const>", xml_1080p)

    def test_preview_html_escapes_xss_and_has_strict_csp(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "root"
            home = Path(tmp) / "home"
            home.mkdir()
            snap = self._make_probe(
                root,
                home,
                os_release='PRETTY_NAME="Evil<script>alert(1)</script>Linux"\nID=ubuntu\n',
            ).collect()
            doc = render_preview_html(snap)
            self.assertIn("default-src 'none'", doc)
            self.assertNotIn("<script>alert(1)</script>", doc)
            self.assertIn("&lt;script&gt;", doc)
            out_file = write_preview_html(snap, Path(tmp) / "check.html")
            self.assertTrue(out_file.is_file())

    def test_cli_help_and_doctor_json(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main([])
        self.assertEqual(rc, 0)
        self.assertIn("crispdesk", buf.getvalue())

        buf2 = io.StringIO()
        with redirect_stdout(buf2):
            rc2 = main(["doctor", "--json", "--lang", "en"])
        self.assertEqual(rc2, 0)
        parsed = json.loads(buf2.getvalue())
        self.assertEqual(parsed["version"], __version__)
        self.assertIn("findings", parsed)

        buf3 = io.StringIO()
        with redirect_stdout(buf3):
            rc3 = main(["doctor", "--markdown", "--lang", "zh"])
        self.assertEqual(rc3, 0)
        self.assertIn("| Code | Severity | Finding | Auto-Fix |", buf3.getvalue())

    def test_arch_flags_conf_hyprland_cd013_and_kde_cd014(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "root"
            home = Path(tmp) / "home"
            (home / ".config/hypr").mkdir(parents=True)
            (home / ".config/chrome-flags.conf").write_text("--ozone-platform-hint=auto\n", encoding="utf-8")
            (home / ".config/code-flags.conf").write_text("--ozone-platform=wayland\n", encoding="utf-8")
            (home / ".config/hypr/hyprland.conf").write_text("monitor=,preferred,auto,1.5\n", encoding="utf-8")
            (home / ".config/monitors.xml").write_text(SAMPLE_MONITORS_XML, encoding="utf-8")
            apps_dir = root / "usr/share/applications"
            apps_dir.mkdir(parents=True)
            (apps_dir / "google-chrome.desktop").write_text(
                "[Desktop Entry]\nName=Google Chrome\nExec=/usr/bin/google-chrome-stable %U\nType=Application\n",
                encoding="utf-8",
            )
            snap_hypr = self._make_probe(
                root,
                home,
                os_release="ID=cachyos\nID_LIKE=arch\n",
                desktop="Hyprland",
                session="wayland",
            ).collect()
            self.assertTrue(snap_hypr.vscode_has_wayland)
            chrome_app = next(a for a in snap_hypr.installed_apps if a.app_id == "chrome")
            self.assertTrue(chrome_app.has_wayland_flag)
            hypr_codes = {f.code for f in run_diagnostics(snap_hypr)}
            self.assertNotIn("CD003", hypr_codes)
            self.assertIn("CD013", hypr_codes)

            (home / ".config/kwinrc").write_text("[Xwayland]\nScale=1.5\n", encoding="utf-8")
            snap_kde = self._make_probe(
                root,
                home,
                os_release="ID=fedora\n",
                desktop="KDE",
                session="wayland",
            ).collect()
            kde_codes = {f.code for f in run_diagnostics(snap_kde)}
            self.assertIn("CD014", kde_codes)

            (home / ".config/sway").mkdir(parents=True)
            (home / ".config/sway/config").write_text("set $mod Mod4\n", encoding="utf-8")
            snap_sway = self._make_probe(
                root,
                home,
                os_release="ID=arch\n",
                desktop="sway",
                session="wayland",
            ).collect()
            sway_codes = {f.code for f in run_diagnostics(snap_sway)}
            self.assertIn("CD015", sway_codes)

    def test_v060_cd021_wayland_poison_and_immutable_ostree_and_28_apps(self) -> None:
        from crispdesk.probe import TRACKED_APPS

        self.assertGreaterEqual(len(TRACKED_APPS), 28)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "root"
            home = Path(tmp) / "home"
            (home / ".config/environment.d").mkdir(parents=True)
            (home / ".config/environment.d/legacy.conf").write_text(
                "GDK_BACKEND=x11\nMOZ_ENABLE_WAYLAND=0\n",
                encoding="utf-8",
            )
            snap = self._make_probe(
                root,
                home,
                os_release='ID=bazzite\nID_LIKE=fedora\nPRETTY_NAME="Bazzite 42"\n',
                desktop="KDE",
                session="wayland",
                fc_list_out="DejaVu Sans\n",
            ).collect()
            self.assertTrue(snap.is_immutable_ostree)
            findings = {f.code: f for f in run_diagnostics(snap)}
            self.assertIn("CD021", findings)
            self.assertIn("GDK_BACKEND=x11", findings["CD021"].title_en)
            self.assertIn("CD007", findings)
            self.assertIn("rpm-ostree install", findings["CD007"].suggestion_en)

    def test_v070_cd022_force_device_scale_factor_and_plasma_uwsm_env(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "root"
            home = Path(tmp) / "home"
            (home / ".config/plasma-workspace/env").mkdir(parents=True)
            (home / ".config/uwsm").mkdir(parents=True)
            (home / ".config/monitors.xml").write_text(SAMPLE_MONITORS_XML, encoding="utf-8")
            (home / ".config/chrome-flags.conf").write_text("--force-device-scale-factor=1.5\n", encoding="utf-8")
            (home / ".config/plasma-workspace/env/display.sh").write_text("export GDK_BACKEND=x11\n", encoding="utf-8")
            snap = self._make_probe(root, home, os_release="ID=arch\n", desktop="KDE", session="wayland").collect()
            codes = {f.code for f in run_diagnostics(snap)}
            self.assertIn("CD021", codes)
            self.assertIn("CD022", codes)

    def test_v080_cd023_qt_rounding_and_doctor_html_xss_safe(self) -> None:
        from crispdesk.doctor import render_doctor_html

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "root"
            home = Path(tmp) / "home"
            (home / ".config").mkdir(parents=True)
            (home / ".config/monitors.xml").write_text(SAMPLE_MONITORS_XML, encoding="utf-8")
            snap = self._make_probe(
                root,
                home,
                os_release='ID=ubuntu\nPRETTY_NAME="Ubuntu <script>alert(1)</script>"\n',
                desktop="GNOME",
                session="wayland",
            ).collect()
            findings = run_diagnostics(snap)
            codes = {f.code for f in findings}
            self.assertIn("CD023", codes)

            html_out = render_doctor_html(snap, findings, lang="zh")
            self.assertIn("Content-Security-Policy", html_out)
            self.assertNotIn("<script>alert(1)</script>", html_out)
            self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", html_out)
            self.assertIn("CD023", html_out)

            # With QT_SCALE_FACTOR_ROUNDING_POLICY=PassThrough exported, CD023 clears
            (home / ".config/environment.d").mkdir(parents=True)
            (home / ".config/environment.d/65-crispdesk.conf").write_text(
                "QT_SCALE_FACTOR_ROUNDING_POLICY=PassThrough\n",
                encoding="utf-8",
            )
            snap2 = self._make_probe(root, home, os_release="ID=ubuntu\n", desktop="GNOME", session="wayland").collect()
            self.assertNotIn("CD023", {f.code for f in run_diagnostics(snap2)})

    def test_v090_cd024_broken_fontconfig_xml_and_cd025_qt_env_conflict(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "root"
            home = Path(tmp) / "home"
            fc_dir = home / ".config/fontconfig"
            fc_dir.mkdir(parents=True)
            (fc_dir / "fonts.conf").write_text("<fontconfig><match><unclosed></fontconfig>", encoding="utf-8")
            (home / ".config/environment.d").mkdir(parents=True)
            (home / ".config/environment.d/qt.conf").write_text(
                "QT_SCALE_FACTOR=1.5\nQT_AUTO_SCREEN_SCALE_FACTOR=1\n",
                encoding="utf-8",
            )
            snap = self._make_probe(root, home, os_release="ID=ubuntu\n", desktop="KDE", session="wayland").collect()
            codes = {f.code for f in run_diagnostics(snap)}
            self.assertIn("CD024", codes)
            self.assertIn("CD025", codes)


if __name__ == "__main__":
    unittest.main()
