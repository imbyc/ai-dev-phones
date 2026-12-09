#!/usr/bin/env python3
"""iPhone USB 开发手机控制；当前直接 CoreDevice 路线经 iOS 27 实测。"""
import argparse
import json
import os
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile
import time

PMD = None
UDID = None
ENV = None


def pmd(*args, timeout=45):
    result = subprocess.run([str(PMD), *args], env=ENV, capture_output=True,
                            text=True, timeout=timeout)
    if result.returncode:
        raise RuntimeError(result.stderr.strip()[-2500:] or "iPhone 调试命令失败")
    return result.stdout


def core(*args):
    return pmd("developer", "core-device", *args)


def status():
    info = json.loads(core("get-display-info"))
    display = next((d for d in info.get("displays", []) if d.get("primary")), {})
    backlight = display.get("backlightState", info.get("backlightState"))
    if backlight not in ("off", "activeOn", "activeDim"):
        raise RuntimeError(f"无法确认屏幕电源状态：{backlight!r}；先核对当前开发镜像的返回值")
    return {"udid": UDID, "backlight_state": backlight,
            "screen_state": "OFF" if backlight == "off" else "ON",
            "size": display.get("nativeSize"), "orientation": display.get("currentOrientation"),
            "lock_state": None}


def wait_screen(target):
    end = time.monotonic() + 15
    while True:
        current = status()
        if current["screen_state"] == target:
            return current
        if time.monotonic() >= end:
            raise RuntimeError("未达到目标屏幕状态：" + json.dumps(current, ensure_ascii=False))
        time.sleep(0.3)


def on():
    current = status()
    if current["screen_state"] == "OFF":
        core("hid", "button", "lock", "press")
        wait_screen("ON")
        core("hid", "drag", "0.5", "0.99", "0.5", "0.25", "--edge", "bottom", "--duration", "0.5")
        time.sleep(0.4)
    return wait_screen("ON")


def off():
    if status()["screen_state"] != "OFF":
        core("hid", "button", "lock", "press")
    return wait_screen("OFF")


def coordinate(value):
    number = float(value)
    if not 0 <= number <= 1:
        raise argparse.ArgumentTypeError("坐标必须在 0 到 1 之间")
    return number


def main():
    global PMD, UDID, ENV
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--udid", required=True, help="目标 iPhone 的调试 UDID")
    parser.add_argument("--pmd", default=os.environ.get("PMD3_BIN") or shutil.which("pymobiledevice3"),
                        help="pymobiledevice3 可执行路径；也可设置 PMD3_BIN")
    sub = parser.add_subparsers(dest="action", required=True)
    for name in ("status", "on", "off", "home", "prepare", "check"):
        sub.add_parser(name)
    shot = sub.add_parser("screenshot", help="自动唤醒后保存 PNG；不自动灭屏")
    shot.add_argument("path")
    launch = sub.add_parser("launch", help="自动唤醒并启动 bundle ID 对应的应用")
    launch.add_argument("bundle_id")
    tap = sub.add_parser("tap", help="原生方向的归一化坐标，范围 0..1")
    tap.add_argument("x", type=coordinate)
    tap.add_argument("y", type=coordinate)
    swipe = sub.add_parser("swipe", help="原生方向的归一化拖动坐标，范围 0..1")
    for name in ("x1", "y1", "x2", "y2"):
        swipe.add_argument(name, type=coordinate)
    args = parser.parse_args()
    if not args.pmd:
        parser.error("找不到 pymobiledevice3；用 --pmd 指定安装环境的可执行文件")
    PMD = Path(args.pmd).expanduser().resolve()
    if not PMD.is_file() or not os.access(PMD, os.X_OK):
        parser.error("--pmd 不是可执行文件")
    UDID = args.udid
    ENV = {**os.environ, "PYMOBILEDEVICE3_UDID": UDID}
    if args.action == "status":
        result = status()
    elif args.action == "on":
        result = on()
    elif args.action == "off":
        result = off()
    elif args.action == "prepare":
        pmd("mounter", "auto-mount", timeout=600)
        result = status()
    elif args.action == "home":
        on()
        core("hid", "button", "home", "press")
        result = status()
    elif args.action == "launch":
        on()
        core("launch-application", args.bundle_id, "--no-kill-existing")
        result = {"launched": args.bundle_id}
    elif args.action == "tap":
        on()
        core("hid", "tap", str(args.x), str(args.y))
        result = {"tap": [args.x, args.y]}
    elif args.action == "swipe":
        on()
        core("hid", "drag", *[str(getattr(args, n)) for n in ("x1", "y1", "x2", "y2")])
        result = {"swipe": [getattr(args, n) for n in ("x1", "y1", "x2", "y2")]}
    elif args.action == "screenshot":
        on()
        target = Path(args.path).expanduser().resolve()
        fd, temporary = tempfile.mkstemp(prefix=".iphone-shot-", suffix=".png", dir=target.parent)
        os.close(fd)
        try:
            core("screen-capture", "screenshot", temporary)
            if Path(temporary).read_bytes()[:8] != b"\x89PNG\r\n\x1a\n":
                raise RuntimeError("设备未返回 PNG 截图")
            os.replace(temporary, target)
        finally:
            Path(temporary).unlink(missing_ok=True)
        result = {"screenshot": str(target), "bytes": target.stat().st_size}
    else:
        try:
            for index in range(3):
                off()
                on()
                core("launch-application", "com.apple.Preferences", "--no-kill-existing")
                print(f"PASS: 第 {index + 1} 次灭屏→唤醒→打开设置", flush=True)
        finally:
            off()
        result = {"passed": 3, "final_state": "OFF"}
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("已中断。", file=sys.stderr)
        sys.exit(130)
    except (RuntimeError, OSError, ValueError, subprocess.SubprocessError) as error:
        print(f"错误：{error}", file=sys.stderr)
        sys.exit(1)
