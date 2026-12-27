"""Unit tests for crispdesk v0.3.0: openSUSE zypper, CD016 GNOME extension blur trap, and CD017 double scaling."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from crispdesk.doctor import run_diagnostics
from crispdesk.models import DisplaySnapshot, MonitorInfo
from crispdesk.probe import DisplayProbe


class CrispDeskV030Tests(unittest.TestCase):
    def test_opensuse_zypper_detection_and_font_hint(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "root"
            home = Path(tmp) / "home"
            (root / "etc").mkdir(parents=True)
            home.mkdir()
            (root / "etc/os-release").write_text(
                'NAME="openSUSE Tumbleweed"\nPRETTY_NAME="openSUSE Tumbleweed"\nID="opensuse-tumbleweed"\nID_LIKE="opensuse suse"\n',
                encoding="utf-8",
            )

            def fake_cmd(cmd: list[str], _env: dict[str, str] | None) -> tuple[int, str]:
                if cmd[:2] == ["fc-list", ":"]:
                    return 0, "DejaVu Sans\nLiberation Sans\n"
                return 1, ""

            snap = DisplayProbe(
                root_dir=root,
                home_dir=home,
                env={"XDG_CURRENT_DESKTOP": "KDE", "XDG_SESSION_TYPE": "wayland"},
                run_cmd=fake_cmd,
            ).collect()
            self.assertEqual(snap.pkg_manager, "zypper")
            findings = {f.code: f for f in run_diagnostics(snap)}
            self.assertIn("CD007", findings)
            self.assertIn("sudo zypper install google-noto-sans-cjk-fonts", findings["CD007"].suggestion_en)

    def test_cd016_gnome_rounded_window_corners_extension(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "root"
            home = Path(tmp) / "home"
            (root / "etc").mkdir(parents=True)
            home.mkdir()
            (root / "etc/os-release").write_text('ID="ubuntu"\nPRETTY_NAME="Ubuntu 24.04"\n', encoding="utf-8")

            def fake_cmd(cmd: list[str], _env: dict[str, str] | None) -> tuple[int, str]:
                if cmd == ["gsettings", "get", "org.gnome.shell", "enabled-extensions"]:
                    return 0, "['ubuntu-dock@ubuntu.com', 'rounded-window-corners-reborn@fxgn']"
                if cmd == ["gsettings", "get", "org.gnome.mutter", "experimental-features"]:
                    return 0, "['scale-monitor-framebuffer', 'xwayland-native-scaling']"
                if cmd == ["gsettings", "get", "org.gnome.desktop.interface", "text-scaling-factor"]:
                    return 0, "1.0"
                return 1, ""

            snap = DisplayProbe(
                root_dir=root,
                home_dir=home,
                env={"XDG_CURRENT_DESKTOP": "ubuntu:GNOME", "XDG_SESSION_TYPE": "wayland"},
                run_cmd=fake_cmd,
            ).collect()
            self.assertIn("rounded-window-corners-reborn@fxgn", snap.gnome_enabled_extensions)
            findings = {f.code: f for f in run_diagnostics(snap)}
            self.assertIn("CD016", findings)
            self.assertEqual(findings["CD016"].severity, "INFO")
            self.assertIn("Keep Windows Sharp", findings["CD016"].suggestion_en)

    def test_cd017_gnome_double_scaling_collision(self) -> None:
        snap_double = DisplaySnapshot(
            os_id="ubuntu",
            os_name="Ubuntu 24.04",
            desktop="gnome",
            session_type="wayland",
            monitors=[MonitorInfo(connector="eDP-1", width=2560, height=1600, scale=1.5, primary=True)],
            gnome_experimental_features=("scale-monitor-framebuffer", "xwayland-native-scaling"),
            gnome_text_scaling_factor=1.25,
        )
        findings = {f.code: f for f in run_diagnostics(snap_double)}
        self.assertIn("CD017", findings)
        self.assertEqual(findings["CD017"].severity, "WARN")
        self.assertIn("text-scaling-factor 1.0", findings["CD017"].suggestion_en)

        # Clean when text scaling is 1.0
        snap_clean = DisplaySnapshot(
            os_id="ubuntu",
            os_name="Ubuntu 24.04",
            desktop="gnome",
            session_type="wayland",
            monitors=[MonitorInfo(connector="eDP-1", width=2560, height=1600, scale=1.5, primary=True)],
            gnome_experimental_features=("scale-monitor-framebuffer", "xwayland-native-scaling"),
            gnome_text_scaling_factor=1.0,
        )
        self.assertNotIn("CD017", {f.code for f in run_diagnostics(snap_clean)})


if __name__ == "__main__":
    unittest.main()
