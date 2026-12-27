"""Unit tests for crispdesk v0.4.0: CD018 X11 Xft.dpi check and 1px hairline sharpness preview card."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from crispdesk.doctor import run_diagnostics
from crispdesk.models import DisplaySnapshot, MonitorInfo
from crispdesk.preview import render_preview_html
from crispdesk.probe import DisplayProbe


class CrispDeskV040Tests(unittest.TestCase):
    def test_cd018_x11_hidpi_xft_dpi_stuck_at_96(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "root"
            home = Path(tmp) / "home"
            (root / "etc").mkdir(parents=True)
            home.mkdir()
            (root / "etc/os-release").write_text('ID="ubuntu"\nPRETTY_NAME="Ubuntu 24.04"\n', encoding="utf-8")

            def fake_cmd(cmd: list[str], _env: dict[str, str] | None) -> tuple[int, str]:
                if cmd == ["xrandr", "--current"]:
                    return 0, "HDMI-1 connected primary 3840x2160+0+0 (normal left inverted right x axis y axis)\n"
                if cmd == ["xrdb", "-query"]:
                    return 0, "Xft.dpi:\t96\nXft.antialias:\t1\n"
                return 1, ""

            snap = DisplayProbe(
                root_dir=root,
                home_dir=home,
                env={"XDG_CURRENT_DESKTOP": "XFCE", "XDG_SESSION_TYPE": "x11"},
                run_cmd=fake_cmd,
            ).collect()
            self.assertEqual(snap.xft_dpi, 96.0)
            findings = {f.code: f for f in run_diagnostics(snap)}
            self.assertIn("CD018", findings)
            self.assertIn("Xft.dpi: 144", findings["CD018"].suggestion_en)

            # High Xft.dpi (192) -> clean (no CD018)
            snap_ok = DisplaySnapshot(
                os_id="ubuntu",
                os_name="Ubuntu 24.04",
                desktop="xfce",
                session_type="x11",
                monitors=[MonitorInfo(connector="HDMI-1", width=3840, height=2160, scale=2.0, primary=True)],
                xft_dpi=192.0,
            )
            self.assertNotIn("CD018", {f.code for f in run_diagnostics(snap_ok)})

    def test_preview_contains_1px_hairline_sharpness_patterns(self) -> None:
        html_doc = render_preview_html(DisplaySnapshot(os_name="Ubuntu 24.04", desktop="gnome", session_type="wayland"))
        self.assertIn("pat-h", html_doc)
        self.assertIn("pat-v", html_doc)
        self.assertIn("pat-c", html_doc)
        self.assertIn("1px 水平细线", html_doc)


if __name__ == "__main__":
    unittest.main()
