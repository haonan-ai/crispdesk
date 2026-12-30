"""Tests for crispdesk v0.11.0: CD027 (GNOME Wayland + Fcitx5 + Ozone) & CD028 (GTK3/4 settings.ini)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from crispdesk.doctor import run_diagnostics
from crispdesk.probe import DisplayProbe


class TestV0110ImeAndGtkIni(unittest.TestCase):
    def test_cd027_gnome_wayland_fcitx5_ozone_conflict(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "root"
            home = Path(td) / "home"
            (home / ".config/environment.d").mkdir(parents=True)
            (home / ".config/environment.d/60-test.conf").write_text(
                "XMODIFIERS=@im=fcitx\nELECTRON_OZONE_PLATFORM_HINT=auto\n",
                encoding="utf-8",
            )
            probe = DisplayProbe(
                root_dir=root,
                home_dir=home,
                env={
                    "HOME": str(home),
                    "XDG_CURRENT_DESKTOP": "ubuntu:GNOME",
                    "XDG_SESSION_TYPE": "wayland",
                },
                run_cmd=lambda _cmd, _env=None: (1, ""),
            )
            snap = probe.collect()
            findings = run_diagnostics(snap)
            by_code = {f.code: f for f in findings}
            self.assertIn("CD027", by_code)
            self.assertEqual(by_code["CD027"].severity, "INFO")

    def test_cd028_non_gnome_gtk_settings_ini_hintfull_and_no_aa(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "root"
            home = Path(td) / "home"
            (home / ".config/gtk-3.0").mkdir(parents=True)
            (home / ".config/gtk-4.0").mkdir(parents=True)
            (home / ".config/gtk-3.0/settings.ini").write_text(
                "[Settings]\ngtk-xft-hintstyle=hintfull\n",
                encoding="utf-8",
            )
            (home / ".config/gtk-4.0/settings.ini").write_text(
                "[Settings]\ngtk-xft-antialias=0\n",
                encoding="utf-8",
            )
            probe = DisplayProbe(
                root_dir=root,
                home_dir=home,
                env={
                    "HOME": str(home),
                    "XDG_CURRENT_DESKTOP": "KDE",
                    "XDG_SESSION_TYPE": "wayland",
                },
                run_cmd=lambda _cmd, _env=None: (1, ""),
            )
            snap = probe.collect()
            self.assertEqual(len(snap.gtk_ini_hinting_issues), 2)
            findings = run_diagnostics(snap)
            codes = {f.code for f in findings}
            self.assertIn("CD028", codes)
            self.assertNotIn("CD027", codes)


if __name__ == "__main__":
    unittest.main()
