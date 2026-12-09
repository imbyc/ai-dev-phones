#!/usr/bin/env python3
"""Android USB 开发手机控制；必须显式选择设备。"""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

SERIAL = None
ADB = None


def adb(*args, binary=False):
    result = subprocess.run([ADB, "-s", SERIAL, *args], capture_output=True,
                            text=not binary, timeout=20)
    if result.returncode:
        error = result.stderr.decode(errors="replace") if binary else result.stderr
        raise RuntimeError(error.strip() or "ADB 命令失败")
    return result.stdout


def state():
    if adb("get-state").strip() != "device":
        raise RuntimeError("设备未连接或 USB 调试未授权")
    def match(pattern, text):
        found = re.search(pattern, text, re.M)
        return found.group(1) if found else None
    power = adb("shell", "dumpsys", "power")
    display = adb("shell", "dumpsys", "display")
    policy = adb("shell", "dumpsys", "window", "policy")
    keyguard = policy.split("KeyguardServiceDelegate", 1)[-1]
    return {
        "serial": SERIAL,
        "wakefulness": match(r"mWakefulness=(\w+)", power),
        "screen_state": match(r"mScreenState=(\w+)", display),
        "keyguard_showing": match(r"^\s+showing=(true|false)$", keyguard),
        "keyguard_secure": match(r"^\s+secure=(true|false)$", keyguard),
    }


def wait_for(screen, unlocked=False):
    deadline = time.monotonic() + 15
    while True:
        current = state()
        if current["screen_state"] == screen and (
                not unlocked or current["keyguard_showing"] == "false"):
            return current
        if time.monotonic() >= deadline:
            raise RuntimeError("未达到目标状态：" + json.dumps(current, ensure_ascii=False))
        time.sleep(0.3)


def turn_on():
    adb("shell", "input", "keyevent", "KEYCODE_WAKEUP")
    wait_for("ON")
    adb("shell", "wm", "dismiss-keyguard")
    return wait_for("ON", unlocked=True)


def turn_off():
    adb("shell", "input", "keyevent", "KEYCODE_SLEEP")
    return wait_for("OFF")


def main():
    global SERIAL, ADB
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adb", default=os.environ.get("ADB") or shutil.which("adb"),
                        help="ADB 可执行文件路径，也可通过 ADB 环境变量设置")
    parser.add_argument("--serial", required=True, help="adb devices -l 返回的目标序列号")
    parser.add_argument("action", choices=["status", "on", "off", "screenshot", "mirror", "check"])
    parser.add_argument("path", nargs="?", help="screenshot 的保存位置；不会自动唤醒")
    args = parser.parse_args()
    if not args.adb:
        parser.error("找不到 adb；先安装 Android Platform Tools 或使用 --adb")
    ADB = shutil.which(args.adb) or str(Path(args.adb).expanduser().resolve())
    if not os.path.isfile(ADB) or not os.access(ADB, os.X_OK):
        parser.error("--adb 不是可执行文件")
    SERIAL = args.serial
    if args.action == "status":
        result = state()
    elif args.action == "on":
        result = turn_on()
    elif args.action == "off":
        result = turn_off()
    elif args.action == "screenshot":
        if not args.path:
            parser.error("screenshot 需要指定保存位置")
        data = adb("exec-out", "screencap", "-p", binary=True)
        if not data.startswith(b"\x89PNG\r\n\x1a\n"):
            raise RuntimeError("设备未返回 PNG 截图")
        target = Path(args.path).expanduser()
        with target.open("wb") as output:
            os.fchmod(output.fileno(), 0o600)
            output.write(data)
        result = {"screenshot": str(target.resolve()), "bytes": len(data)}
    elif args.action == "check":
        try:
            for index in range(3):
                turn_off()
                turn_on()
                print(f"PASS: 第 {index + 1} 次灭屏→唤醒→解锁", flush=True)
        finally:
            turn_off()
        result = {"passed": 3, "final_state": "OFF"}
    else:
        scrcpy = shutil.which("scrcpy")
        if not scrcpy:
            parser.error("找不到 scrcpy；mirror 模式需要先安装 scrcpy")
        turn_on()
        try:
            code = subprocess.call([
                scrcpy, "--serial=" + SERIAL, "--turn-screen-off", "--keep-active",
                "--power-off-on-close", "--no-audio", "--no-clipboard-autosync",
                "--max-size=1280", "--max-fps=15", "--window-title=安卓 AI 开发手机",
            ])
            if code:
                raise RuntimeError(f"scrcpy 退出码：{code}")
        finally:
            turn_off()
        result = {"final_state": "OFF"}
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("已中断。", file=sys.stderr)
        sys.exit(130)
    except (RuntimeError, OSError, subprocess.SubprocessError) as error:
        print(f"错误：{error}", file=sys.stderr)
        sys.exit(1)
