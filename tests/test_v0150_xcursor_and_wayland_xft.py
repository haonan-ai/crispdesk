"""Unit tests for crispdesk v0.15.0 — CD033 tiny cursor detector & Wayland ~/.Xresources Xft.dpi fix."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from crispdesk.doctor import run_diagnostics
from crispdesk.models import DisplaySnapshot, MonitorInfo
from crispdesk.probe import DisplayProbe


class TestV0150XcursorAndWaylandXft(unittest.TestCase):
    def test_wayland_probe_reads_xft_dpi_and_xcursor_size_from_xresources(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            home = Path(td)
            (home / ".Xresources").write_text("Xft.dpi: 144\nXcursor.size: 48\n", encoding="utf-8")
            probe = DisplayProbe(
                root_dir=home,
                home_dir=home,
                env={"XDG_SESSION_TYPE": "wayland", "XDG_CURRENT_DESKTOP": "GNOME"},
                run_cmd=lambda cmd, env=None: (1, ""),
            )
            snap = probe.collect()
            self.assertEqual(snap.session_type, "wayland")
            self.assertEqual(snap.xft_dpi, 144.0)
            self.assertEqual(snap.xcursor_size, 48)

    def test_cd033_flags_tiny_cursor_on_hidpi_wayland_steam_and_clears_when_configured(self) -> None:
        mon = MonitorInfo(connector="DP-1", width=3840, height=2160, scale=1.5)
        snap_tiny = DisplaySnapshot(
            os_id="ubuntu",
            desktop="gnome",
            session_type="wayland",
            monitors=[mon],
            steam_installed=True,
            xcursor_size=None,
        )
        self.assertIn("CD033", {f.code for f in run_diagnostics(snap_tiny)})

        snap_fixed = DisplaySnapshot(
            os_id="ubuntu",
            desktop="gnome",
            session_type="wayland",
            monitors=[mon],
            steam_installed=True,
            xcursor_size=36,
        )
        self.assertNotIn("CD033", {f.code for f in run_diagnostics(snap_fixed)})


if __name__ == "__main__":
    unittest.main()
