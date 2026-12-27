"""Unit tests for crispdesk v0.5.0: CD019 Flatpak Ozone passthrough and CD020 Steam HiDPI scaling."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from crispdesk.doctor import run_diagnostics
from crispdesk.fixer import plan_fixes
from crispdesk.probe import DisplayProbe


class CrispDeskV050Tests(unittest.TestCase):
    def test_cd019_flatpak_ozone_hint_and_fixer_action(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "root"
            home = Path(tmp) / "home"
            (root / "etc").mkdir(parents=True)
            home.mkdir()
            (root / "etc/os-release").write_text('ID="ubuntu"\nPRETTY_NAME="Ubuntu 24.04"\n', encoding="utf-8")

            def fake_cmd(cmd: list[str], _env: dict[str, str] | None) -> tuple[int, str]:
                if cmd[:2] == ["flatpak", "override"]:
                    return 0, "[Context]\nfilesystems=xdg-config/fontconfig:ro;\n"
                return 1, ""

            snap = DisplayProbe(
                root_dir=root,
                home_dir=home,
                env={"XDG_CURRENT_DESKTOP": "ubuntu:GNOME", "XDG_SESSION_TYPE": "wayland"},
                run_cmd=fake_cmd,
            ).collect()
            self.assertTrue(snap.flatpak_installed)
            self.assertTrue(snap.flatpak_has_fontconfig_ro)
            self.assertFalse(snap.flatpak_has_ozone_hint)

            findings = {f.code: f for f in run_diagnostics(snap)}
            self.assertIn("CD019", findings)
            self.assertTrue(findings["CD019"].auto_fixable)

            _, cmd_actions = plan_fixes(snap, include_fonts=False, include_scaling=False, include_apps=True)
            ids = {c.action_id for c in cmd_actions}
            self.assertIn("flatpak:ozone-hint", ids)

    def test_cd020_steam_hidpi_scaling_detection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "root"
            home = Path(tmp) / "home"
            (root / "etc").mkdir(parents=True)
            (root / "usr/share/applications").mkdir(parents=True)
            (home / ".config").mkdir(parents=True)
            (root / "etc/os-release").write_text('ID="cachyos"\nID_LIKE="arch"\nPRETTY_NAME="CachyOS"\n', encoding="utf-8")
            (root / "usr/share/applications/steam.desktop").write_text("[Desktop Entry]\nName=Steam\nExec=/usr/bin/steam\n", encoding="utf-8")
            (home / ".config/monitors.xml").write_text(
                "<monitors version='2'><configuration><logicalmonitor><scale>1.5</scale><primary>yes</primary>"
                "<monitor><monitorspec><connector>DP-1</connector></monitorspec><mode><width>2560</width><height>1440</height></mode></monitor>"
                "</logicalmonitor></configuration></monitors>",
                encoding="utf-8",
            )

            snap = DisplayProbe(
                root_dir=root,
                home_dir=home,
                env={"XDG_CURRENT_DESKTOP": "KDE", "XDG_SESSION_TYPE": "wayland"},
                run_cmd=lambda _c, _e: (127, ""),
            ).collect()
            self.assertTrue(snap.steam_installed)
            findings = {f.code: f for f in run_diagnostics(snap)}
            self.assertIn("CD020", findings)
            self.assertIn("STEAM_FORCE_DESKTOPUI_SCALING=1.5", findings["CD020"].suggestion_en)

            # With env var already set -> clean
            snap_ok = DisplayProbe(
                root_dir=root,
                home_dir=home,
                env={
                    "XDG_CURRENT_DESKTOP": "KDE",
                    "XDG_SESSION_TYPE": "wayland",
                    "STEAM_FORCE_DESKTOPUI_SCALING": "1.5",
                },
                run_cmd=lambda _c, _e: (127, ""),
            ).collect()
            self.assertNotIn("CD020", {f.code for f in run_diagnostics(snap_ok)})


if __name__ == "__main__":
    unittest.main()
