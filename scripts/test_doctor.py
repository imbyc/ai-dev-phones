"""自检的离线测试：不连接真实手机。"""
import argparse
import contextlib
import io
import json
import unittest
from unittest.mock import patch

import doctor


def arguments(**values):
    defaults = dict(adb=None, pmd=None, serial=None, udid=None, timeout=5)
    return argparse.Namespace(**{**defaults, **values})


class DoctorTests(unittest.TestCase):
    def test_missing_tools_are_actionable(self):
        with patch.object(doctor, "executable", return_value=None):
            self.assertEqual(doctor.android_checks(arguments())[0]["status"], "missing")
            self.assertEqual(doctor.ios_checks(arguments())[0]["status"], "missing")

    def test_android_does_not_select_first_device(self):
        calls = []
        def run(command, *args):
            calls.append(command)
            return "Android Debug Bridge" if command[-1] == "version" else "List of devices attached\nOTHER device\n"
        with patch.object(doctor, "executable", side_effect=lambda value: None if value == "scrcpy" else "/fake/adb"), patch.object(doctor, "run", side_effect=run):
            checks = doctor.android_checks(arguments())
        self.assertTrue(any(c["status"] == "needs_selection" for c in checks))
        self.assertFalse(any("status" in c for c in calls))

    def test_android_unauthorized_does_not_probe_screen(self):
        def run(command, *args):
            if command[-1] == "version":
                return "Android Debug Bridge"
            self.assertEqual(command[-2:], ["devices", "-l"])
            return "List of devices attached\nTARGET unauthorized\n"
        with patch.object(doctor, "executable", side_effect=lambda value: None if value == "scrcpy" else "/fake/adb"), patch.object(doctor, "run", side_effect=run):
            checks = doctor.android_checks(arguments(serial="TARGET"))
        self.assertTrue(any(c["check"] == "android_target" and c["status"] == "needs_attention" for c in checks))

    def test_ios_missing_target_never_uses_another_device(self):
        calls = []
        def run(command, *args):
            calls.append(command)
            return "11.71.0" if command[-1] == "version" else '["OTHER"]'
        with patch.object(doctor, "executable", return_value="/fake/pmd"), patch.object(doctor, "run", side_effect=run):
            checks = doctor.ios_checks(arguments(udid="TARGET"))
        self.assertEqual(checks[-1]["status"], "missing")
        self.assertFalse(any("amfi" in c or "status" in c for c in calls))

    def test_ios_disabled_mode_is_reported_without_enabling_it(self):
        calls = []
        def run(command, *args):
            calls.append(command)
            if command[-1] == "version": return "11.71.0"
            if "usbmux" in command: return '["TARGET"]'
            self.assertIn("developer-mode-status", command)
            return "false"
        with patch.object(doctor, "executable", return_value="/fake/pmd"), patch.object(doctor, "run", side_effect=run):
            checks = doctor.ios_checks(arguments(udid="TARGET"))
        self.assertEqual(checks[-1]["status"], "needs_attention")
        self.assertFalse(any("enable-developer-mode" in c or "auto-mount" in c for c in calls))

    def test_optional_mirror_dependency_does_not_block_adb_ready(self):
        checks = [doctor.item("screen", "pass", {}), doctor.item("scrcpy", "missing", "optional", False)]
        output = io.StringIO()
        with patch.object(doctor, "android_checks", return_value=checks), contextlib.redirect_stdout(output):
            result = doctor.main(["--platform", "android"])
        self.assertEqual(result, 0)
        self.assertTrue(json.loads(output.getvalue())["ready"])

    def test_ios_ready_is_read_only_and_does_not_claim_unlocked(self):
        calls = []
        def run(command, timeout, env=None):
            calls.append(command)
            if command[-1] == "version": return "11.71.0"
            if "usbmux" in command: return '["TARGET"]'
            self.assertEqual(env["PYMOBILEDEVICE3_UDID"], "TARGET")
            if "developer-mode-status" in command: return "true"
            self.assertEqual(command[-1], "status")
            return '{"screen_state":"OFF","lock_state":null}'
        with patch.object(doctor, "executable", return_value="/fake/pmd"), patch.object(doctor, "run", side_effect=run):
            checks = doctor.ios_checks(arguments(udid="TARGET"))
        self.assertTrue(all(c["status"] == "pass" for c in checks if c["required"]))
        self.assertEqual(checks[-1]["status"], "not_checked")
        self.assertFalse(any(action in c for c in calls for action in ("on", "off", "prepare", "auto-mount")))


if __name__ == "__main__":
    unittest.main()
