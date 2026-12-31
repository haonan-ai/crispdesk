"""Tests for crispdesk v0.12.0: CD029 color emoji check, CD030 Ozone check, and `crispdesk ui` Web UI."""

from __future__ import annotations

import json
import threading
import unittest
import urllib.request

from crispdesk.doctor import run_diagnostics
from crispdesk.models import DisplaySnapshot, FontMatchInfo
from crispdesk.webui import create_server


class TestV0120Features(unittest.TestCase):
    def test_cd029_monochrome_emoji_fallback(self) -> None:
        snap = DisplaySnapshot(
            os_id="ubuntu",
            os_name="Ubuntu 24.04",
            desktop="gnome",
            session_type="wayland",
            font_matches={"emoji": FontMatchInfo(query="emoji", family="DejaVu Sans")},
        )
        codes = {f.code for f in run_diagnostics(snap)}
        self.assertIn("CD029", codes)

        snap_ok = DisplaySnapshot(
            os_id="ubuntu",
            os_name="Ubuntu 24.04",
            desktop="gnome",
            session_type="wayland",
            font_matches={"emoji": FontMatchInfo(query="emoji", family="Noto Color Emoji")},
        )
        self.assertNotIn("CD029", {f.code for f in run_diagnostics(snap_ok)})

    def test_cd030_deprecated_ozone_and_x11_hint(self) -> None:
        snap = DisplaySnapshot(
            os_id="arch",
            desktop="hyprland",
            session_type="wayland",
            flags_conf_files={"code-flags.conf": "--enable-features=UseOzonePlatform\n--ozone-platform=wayland\n"},
            env_vars={"ELECTRON_OZONE_PLATFORM_HINT": "x11"},
        )
        codes = {f.code for f in run_diagnostics(snap)}
        self.assertIn("CD030", codes)

        snap_clean = DisplaySnapshot(
            os_id="arch",
            desktop="hyprland",
            session_type="wayland",
            flags_conf_files={"code-flags.conf": "--ozone-platform-hint=auto\n"},
            env_vars={"ELECTRON_OZONE_PLATFORM_HINT": "auto"},
        )
        self.assertNotIn("CD030", {f.code for f in run_diagnostics(snap_clean)})

    def test_webui_endpoints_and_csp(self) -> None:
        class _FakeProbe:
            def collect(self) -> DisplaySnapshot:
                return DisplaySnapshot(
                    os_id="ubuntu",
                    os_name="Ubuntu 24.04",
                    desktop="gnome",
                    session_type="wayland",
                    font_matches={"emoji": FontMatchInfo(query="emoji", family="Noto Color Emoji")},
                )

        srv = create_server(host="127.0.0.1", port=0, lang="zh", probe_factory=_FakeProbe)
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            port = srv.server_address[1]
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as resp:
                html_doc = resp.read().decode("utf-8")
                csp = resp.headers.get("Content-Security-Policy", "")
                self.assertIn("frame-ancestors 'none'", csp)
                self.assertIn("crispdesk", html_doc)

            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/doctor?lang=zh", timeout=5) as resp:
                doc = json.loads(resp.read().decode("utf-8"))
                self.assertIn("findings", doc)
                self.assertEqual(doc["system"]["os_id"], "ubuntu")

            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/calc?res=3840x2160&inches=27&de=gnome", timeout=5) as resp:
                calc = json.loads(resp.read().decode("utf-8"))
                self.assertAlmostEqual(calc["physical_ppi"], 163.2, places=1)
                self.assertEqual(calc["recommended_scale"], 1.5)
        finally:
            srv.shutdown()
            srv.server_close()


if __name__ == "__main__":
    unittest.main()
