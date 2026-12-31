"""Tests for crispdesk v0.14.0 unscaled-XWayland Xft.dpi diagnostics and calc hints."""

from __future__ import annotations

import unittest

from crispdesk.calc import calculate_hidpi
from crispdesk.doctor import run_diagnostics
from crispdesk.models import DisplaySnapshot, MonitorInfo


class TestUnscaledXWaylandXftDpi(unittest.TestCase):
    def test_cd018_flags_missing_xft_dpi_under_gnome_unscaled_xwayland_125(self) -> None:
        snap = DisplaySnapshot(
            os_id="ubuntu",
            desktop="gnome",
            session_type="wayland",
            monitors=[MonitorInfo(connector="DP-1", width=2560, height=1440, scale=1.25, primary=True)],
            gnome_experimental_features=("scale-monitor-framebuffer", "xwayland-native-scaling"),
            xft_dpi=None,
        )
        findings = {f.code: f for f in run_diagnostics(snap)}
        self.assertIn("CD018", findings)
        self.assertIn("120", findings["CD018"].suggestion_zh)
        self.assertIn("120", findings["CD018"].suggestion_en)

    def test_cd018_passes_when_xft_dpi_matches_125_scale(self) -> None:
        snap = DisplaySnapshot(
            os_id="arch",
            desktop="hyprland",
            session_type="wayland",
            monitors=[MonitorInfo(connector="DP-1", width=2560, height=1440, scale=1.25, primary=True)],
            hyprland_conf_text="xwayland {\n  force_zero_scaling = true\n}\n",
            xft_dpi=120.0,
        )
        codes = {f.code for f in run_diagnostics(snap)}
        self.assertNotIn("CD018", codes)

    def test_calc_emits_xft_dpi_for_wayland_unscaled_xwayland(self) -> None:
        res = calculate_hidpi("3840x2160", 27.0, de="gnome")
        joined = "\n".join(res.tips_zh)
        self.assertIn("Xft.dpi: 144", joined)


if __name__ == "__main__":
    unittest.main()
