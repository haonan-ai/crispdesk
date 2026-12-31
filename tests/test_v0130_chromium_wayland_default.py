"""Unit tests for crispdesk v0.13.0 — version-aware Chromium 140+ native Wayland default & CD031."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from crispdesk.doctor import run_diagnostics
from crispdesk.fixer import plan_fixes
from crispdesk.probe import DisplayProbe


class CrispDeskV0130Tests(unittest.TestCase):
    def _make_chrome_env(self, tmp: str, *, version_str: str, flags_conf: str = "") -> tuple[Path, Path, DisplayProbe]:
        root = Path(tmp) / "root"
        home = Path(tmp) / "home"
        apps_dir = root / "usr/share/applications"
        apps_dir.mkdir(parents=True)
        (root / "etc").mkdir(parents=True)
        (root / "etc/os-release").write_text("ID=ubuntu\nPRETTY_NAME=Ubuntu 24.04\n", encoding="utf-8")
        (apps_dir / "google-chrome.desktop").write_text(
            "[Desktop Entry]\nName=Google Chrome\nExec=/usr/bin/google-chrome-stable %U\n",
            encoding="utf-8",
        )
        if flags_conf:
            cfg = home / ".config"
            cfg.mkdir(parents=True, exist_ok=True)
            (cfg / "chrome-flags.conf").write_text(flags_conf, encoding="utf-8")

        def fake_run(cmd: list[str], extra_env: dict[str, str] | None = None) -> tuple[int, str]:
            if len(cmd) >= 2 and cmd[1] == "--version" and "chrome" in cmd[0]:
                return 0, version_str
            return 127, ""

        probe = DisplayProbe(
            root_dir=root,
            home_dir=home,
            env={"XDG_SESSION_TYPE": "wayland", "XDG_CURRENT_DESKTOP": "KDE"},
            run_cmd=fake_run,
        )
        return root, home, probe

    def test_chromium_144_native_wayland_default_skips_cd003_and_fix(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            _, _, probe = self._make_chrome_env(tmp, version_str="Google Chrome 144.0.7559.59")
            snap = probe.collect()
            self.assertEqual(len(snap.installed_apps), 1)
            app = snap.installed_apps[0]
            self.assertEqual(app.major_version, 144)
            self.assertTrue(app.native_wayland_default)
            self.assertFalse(app.forces_x11)

            codes = {f.code for f in run_diagnostics(snap)}
            self.assertNotIn("CD003", codes)
            self.assertNotIn("CD031", codes)

            file_actions, _ = plan_fixes(snap, include_apps=True)
            self.assertFalse(any(a.action_id == "app:google-chrome.desktop" for a in file_actions))

    def test_legacy_chromium_132_still_triggers_cd003(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            _, _, probe = self._make_chrome_env(tmp, version_str="Google Chrome 132.0.6834.83")
            snap = probe.collect()
            app = snap.installed_apps[0]
            self.assertEqual(app.major_version, 132)
            self.assertFalse(app.native_wayland_default)
            codes = {f.code for f in run_diagnostics(snap)}
            self.assertIn("CD003", codes)

    def test_explicit_ozone_x11_override_triggers_cd031_even_on_chromium_144(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            _, _, probe = self._make_chrome_env(
                tmp,
                version_str="Google Chrome 144.0.7559.59",
                flags_conf="--ozone-platform=x11\n",
            )
            snap = probe.collect()
            app = snap.installed_apps[0]
            self.assertEqual(app.major_version, 144)
            self.assertTrue(app.forces_x11)
            self.assertFalse(app.native_wayland_default)
            codes = {f.code for f in run_diagnostics(snap)}
            self.assertIn("CD031", codes)


if __name__ == "__main__":
    unittest.main()
