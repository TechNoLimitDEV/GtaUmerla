"""Cross-platform checks for the native presenter process inputs."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from effects import CONFIG_ENV, configure, host_environment, presets
from lossless import EXECUTABLE, STEAM_URI, launch


class PresetTests(unittest.TestCase):
    def test_isolated_concurrent_presets_and_existing_user_settings(self):
        with tempfile.TemporaryDirectory(prefix="preset,архив-") as work:
            root = Path(work)
            (root / "Presets").mkdir()
            (root / "Presets" / "Amber.ini").write_text("Amber")
            (root / "Presets" / "Noir.ini").write_text("Noir")
            (root / "ReShade.ini").write_text("original config")
            (root / "Active.ini").write_text("original preset")
            first = configure(root, "Amber")
            second = configure(root, "Noir")
            with first as amber, second as noir:
                amber, noir = Path(amber), Path(noir)
                self.assertNotEqual(amber, noir)
                self.assertEqual((amber / "Active.ini").read_text(), "Amber")
                self.assertEqual((noir / "Active.ini").read_text(), "Noir")
                cfg = (amber / "ReShade.ini").read_text(encoding="utf-8")
                self.assertIn(f"StartupPresetPath={amber / 'Active.ini'}", cfg)
                self.assertIn("preset,,архив", cfg)
                self.assertEqual(host_environment(first)[CONFIG_ENV], str(amber / "ReShade.ini"))
                self.assertEqual(host_environment(second)["RESHADE_BASE_PATH_OVERRIDE"], str(noir))
            self.assertFalse(amber.exists())
            self.assertFalse(noir.exists())
            self.assertEqual((root / "ReShade.ini").read_text(), "original config")
            self.assertEqual((root / "Active.ini").read_text(), "original preset")

    def test_disabled_or_missing_and_no_directory_preset(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            directory = root / "Presets"
            (directory / "fake.ini").mkdir(parents=True)
            self.assertEqual(presets(root), [])
            self.assertIsNone(configure(root, ""))
            with self.assertRaises(ValueError):
                configure(root, "../Active")
            with patch.dict(os.environ, {CONFIG_ENV: "stale"}):
                self.assertNotIn(CONFIG_ENV, host_environment(None))


class LosslessTests(unittest.TestCase):
    def test_launch_steam_client_or_exact_executable_without_shell(self):
        with patch("lossless.sys.platform", "win32"), patch("lossless.os.startfile", create=True) as start:
            self.assertIsNone(launch())
            start.assert_called_once_with(STEAM_URI)
        with tempfile.TemporaryDirectory() as work:
            path = Path(work, EXECUTABLE)
            path.touch()
            with patch("lossless.sys.platform", "win32"), patch("lossless.subprocess.Popen") as popen:
                self.assertIs(launch(path), popen.return_value)
                # Windows temp paths may use an 8.3 alias; launch resolves it first.
                resolved = path.resolve()
                popen.assert_called_once_with([str(resolved)], cwd=str(resolved.parent), close_fds=True)
                with self.assertRaises(ValueError):
                    launch(path.with_name("Other.exe"))

    def test_other_platform_is_rejected(self):
        with patch("lossless.sys.platform", "linux"), self.assertRaises(OSError):
            launch()


if __name__ == "__main__":
    unittest.main()
