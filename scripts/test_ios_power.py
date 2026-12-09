#!/usr/bin/env python3
"""离线检查 iPhone 电源切换边界；不会连接真实手机。"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

CONTROL = Path(__file__).with_name("ios.py")
FAKE = r'''
import json, os, sys
from pathlib import Path
root = Path(os.environ["FAKE_PHONE_ROOT"])
args = sys.argv[1:]
with (root / "calls.jsonl").open("a") as log:
    log.write(json.dumps({"args": args, "udid": os.environ.get("PYMOBILEDEVICE3_UDID")}) + "\n")
if os.environ.get("PYMOBILEDEVICE3_UDID") != "TEST-DEVICE":
    sys.exit(77)
state = json.loads((root / "state.json").read_text())
if args == ["developer", "core-device", "get-display-info"]:
    print(json.dumps({"displays": [{"primary": True, "backlightState": state["backlight"]}]}))
elif args == ["developer", "core-device", "hid", "button", "lock", "press"]:
    state["backlight"] = "activeOn" if state["backlight"] == "off" else "off"
    (root / "state.json").write_text(json.dumps(state))
elif args[:4] == ["developer", "core-device", "hid", "drag"]:
    pass
else:
    sys.exit(78)
'''


class PowerBoundaries(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="phone-power-test-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.fake = self.root / "pmd"
        self.fake.write_text("#!" + sys.executable + "\n" + FAKE)
        self.fake.chmod(0o755)
        self.env = {**os.environ, "FAKE_PHONE_ROOT": str(self.root),
                    "PYMOBILEDEVICE3_UDID": "WRONG-INHERITED-DEVICE"}
        self.set_state("off")

    def set_state(self, value):
        (self.root / "state.json").write_text(json.dumps({"backlight": value}))

    def run_control(self, action, selected=True):
        args = [sys.executable, str(CONTROL), "--pmd", str(self.fake)]
        if selected:
            args += ["--udid", "TEST-DEVICE"]
        return subprocess.run(args + [action], env=self.env, text=True,
                              capture_output=True, timeout=10)

    def calls(self):
        path = self.root / "calls.jsonl"
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []

    def test_repeated_off_does_not_press_power(self):
        for _ in range(2):
            result = self.run_control("off")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)["screen_state"], "OFF")
        self.assertFalse(any("hid" in call["args"] for call in self.calls()))

    def test_unknown_state_refuses_input(self):
        self.set_state("unrecognized-state")
        for action in ("on", "off"):
            result = self.run_control(action)
            self.assertEqual(result.returncode, 1)
        self.assertFalse(any("hid" in call["args"] for call in self.calls()))

    def test_cycle_and_explicit_device_selection(self):
        for action, expected in (("on", "ON"), ("off", "OFF"), ("off", "OFF")):
            result = self.run_control(action)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)["screen_state"], expected)
        self.assertTrue(all(call["udid"] == "TEST-DEVICE" for call in self.calls()))

    def test_missing_device_rejected_before_tool_call(self):
        result = self.run_control("off", selected=False)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(self.calls(), [])


if __name__ == "__main__":
    unittest.main()
