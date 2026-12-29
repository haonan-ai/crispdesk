"""Tests for crispdesk v0.10.0 (`calc` PPI/scaling calculator & `CD026` JetBrains WLToolkit)."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from crispdesk.calc import calculate_hidpi, render_calc_report
from crispdesk.cli import main
from crispdesk.doctor import run_diagnostics
from crispdesk.models import DisplaySnapshot, MonitorInfo
from crispdesk.probe import DisplayProbe


class CrispDeskV010Tests(unittest.TestCase):
    def test_calc_4k_27inch_and_2880x1800_14inch_and_2k_27inch(self) -> None:
        r_4k = calculate_hidpi("3840x2160", 27.0, de="gnome")
        self.assertAlmostEqual(r_4k.physical_ppi, 163.2, delta=0.2)
        self.assertEqual(r_4k.recommended_scale, 1.5)
        self.assertTrue(r_4k.is_fractional)
        self.assertEqual(r_4k.integer_alternative_text_scale, 1.5)

        r_14 = calculate_hidpi("2880x1800", 14.0, de="kde")
        self.assertAlmostEqual(r_14.physical_ppi, 242.6, delta=0.3)
        self.assertEqual(r_14.recommended_scale, 2.0)
        self.assertFalse(r_14.is_fractional)

        r_2k = calculate_hidpi("2560x1440", 27.0, de="hyprland")
        self.assertEqual(r_2k.recommended_scale, 1.0)
        self.assertFalse(r_2k.is_fractional)

        txt = render_calc_report(r_4k, lang="zh")
        self.assertIn("150%", txt)
        self.assertIn("text-scaling-factor", txt)

        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["calc", "3840x2160", "27", "--json"])
        self.assertEqual(rc, 0)
        data = json.loads(buf.getvalue())
        self.assertEqual(data["recommended_scale"], 1.5)

    def test_cd026_jetbrains_wltoolkit_detection(self) -> None:
        s_missing = DisplaySnapshot(
            desktop="gnome",
            session_type="wayland",
            monitors=[MonitorInfo("DP-1", 3840, 2160, 1.5, True)],
            jetbrains_detected=True,
            jetbrains_has_wltoolkit=False,
        )
        self.assertIn("CD026", {f.code for f in run_diagnostics(s_missing)})

        s_ok = DisplaySnapshot(
            desktop="gnome",
            session_type="wayland",
            monitors=[MonitorInfo("DP-1", 3840, 2160, 1.5, True)],
            jetbrains_detected=True,
            jetbrains_has_wltoolkit=True,
        )
        self.assertNotIn("CD026", {f.code for f in run_diagnostics(s_ok)})

        # Probe real temp ~/.config/JetBrains/*.vmoptions
        with tempfile.TemporaryDirectory() as td:
            home = Path(td)
            jb_dir = home / ".config/JetBrains/PyCharm2026.1"
            jb_dir.mkdir(parents=True)
            vm = jb_dir / "pycharm64.vmoptions"
            vm.write_text("-Xmx2048m\n", encoding="utf-8")
            probe = DisplayProbe(home_dir=home, env={"XDG_SESSION_TYPE": "wayland"}, run_cmd=lambda _c: (1, ""))
            det1, wl1 = probe._detect_jetbrains_wayland([])
            self.assertTrue(det1)
            self.assertFalse(wl1)

            vm.write_text("-Xmx2048m\n-Dawt.toolkit.name=WLToolkit\n", encoding="utf-8")
            det2, wl2 = probe._detect_jetbrains_wayland([])
            self.assertTrue(det2)
            self.assertTrue(wl2)


if __name__ == "__main__":
    unittest.main()
