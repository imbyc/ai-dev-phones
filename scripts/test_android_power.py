"""通过临时 ADB 验证显式设备选择和休眠键；不接触真实手机。"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

CONTROL = Path(__file__).with_name("android.py")
FAKE = r'''
import json, os, sys
from pathlib import Path
root = Path(os.environ["FAKE_ANDROID_ROOT"])
args = sys.argv[1:]
with (root / "calls.jsonl").open("a") as f:
    f.write(json.dumps(args) + "\n")
if args[:2] != ["-s", "TEST-ANDROID"]: sys.exit(77)
args = args[2:]
state = (root / "state").read_text()
if args == ["get-state"]: print("device")
elif args == ["shell", "dumpsys", "power"]: print("mWakefulness=" + ("Awake" if state == "ON" else "Asleep"))
elif args == ["shell", "dumpsys", "display"]: print("mScreenState=" + state)
elif args == ["shell", "dumpsys", "window", "policy"]: print("KeyguardServiceDelegate\n  showing=false\n  secure=false")
elif args == ["shell", "input", "keyevent", "KEYCODE_SLEEP"]: (root / "state").write_text("OFF")
elif args == ["shell", "input", "keyevent", "KEYCODE_WAKEUP"]: (root / "state").write_text("ON")
elif args == ["shell", "wm", "dismiss-keyguard"]: pass
else: sys.exit(78)
'''


class AndroidPowerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="android-power-test-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.fake = self.root / "adb"
        self.fake.write_text("#!" + sys.executable + "\n" + FAKE)
        self.fake.chmod(0o755)
        (self.root / "state").write_text("ON")
        self.env = {**os.environ, "FAKE_ANDROID_ROOT": str(self.root)}

    def control(self, action, serial=True):
        command = [sys.executable, str(CONTROL), "--adb", str(self.fake)]
        if serial: command += ["--serial", "TEST-ANDROID"]
        return subprocess.run(command + [action], env=self.env, text=True, capture_output=True, timeout=10)

    def test_repeated_sleep_does_not_toggle_screen_on(self):
        for action, expected in (("off", "OFF"), ("off", "OFF"), ("on", "ON")):
            result = self.control(action)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)["screen_state"], expected)
        calls = [json.loads(line) for line in (self.root / "calls.jsonl").read_text().splitlines()]
        self.assertTrue(all(c[:2] == ["-s", "TEST-ANDROID"] for c in calls))
        self.assertFalse(any("KEYCODE_POWER" in c for c in calls))

    def test_missing_serial_rejected_without_calling_adb(self):
        self.assertEqual(self.control("off", serial=False).returncode, 2)
        self.assertFalse((self.root / "calls.jsonl").exists())


if __name__ == "__main__":
    unittest.main()
