#!/usr/bin/env python3
"""只读检查手机控制环境；不亮灭屏、不安装、不准备开发镜像。"""
import argparse
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


def executable(value):
    if not value:
        return None
    found = shutil.which(value)
    path = Path(found or value).expanduser().resolve()
    return str(path) if path.is_file() and os.access(path, os.X_OK) else None


def run(command, timeout, env=None):
    try:
        result = subprocess.run(command, text=True, capture_output=True,
                                timeout=timeout, env=env)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise RuntimeError(str(error)) from error
    if result.returncode:
        raise RuntimeError((result.stderr or result.stdout or "命令失败").strip()[-2000:])
    return result.stdout


def item(name, status, detail, required=True):
    return {"check": name, "status": status, "required": required, "detail": detail}


def android_checks(args):
    checks = []
    adb = executable(args.adb or os.environ.get("ADB") or "adb")
    if not adb:
        return [item("adb", "missing", "安装 Android Platform Tools 或指定 --adb")]
    try:
        checks.append(item("adb", "pass", {"path": adb, "version": run([adb, "version"], args.timeout).strip()}))
        output = run([adb, "devices", "-l"], args.timeout)
        devices = []
        for line in output.splitlines():
            fields = line.split()
            if len(fields) < 2 or fields[0] in ("List", "*", "adb:"):
                continue
            state = "no permissions" if fields[1:3] == ["no", "permissions"] else fields[1]
            devices.append({"serial": fields[0], "state": state})
        checks.append(item("android_usb_devices", "pass", devices))
    except RuntimeError as error:
        return checks + [item("android_connection", "fail", str(error))]

    if not args.serial:
        checks.append(item("android_target", "needs_selection", "使用 --serial 明确选择目标，不自动选择第一台"))
    else:
        selected = next((d for d in devices if d["serial"] == args.serial), None)
        if selected is None:
            checks.append(item("android_target", "missing", "没有匹配 --serial 的 USB 设备"))
        elif selected["state"] != "device":
            checks.append(item("android_target", "needs_attention", selected))
        else:
            checks.append(item("android_target", "pass", selected))
            try:
                state = json.loads(run([sys.executable, str(ROOT / "android.py"),
                                       "--adb", adb, "--serial", args.serial, "status"], args.timeout))
                if state.get("screen_state") not in ("ON", "OFF"):
                    raise RuntimeError("无法确认系统显示状态；查看 dumpsys 与当前系统版本")
                checks.append(item("android_screen_status", "pass", state))
                secure = state.get("keyguard_secure")
                checks.append(item("android_no_secure_keyguard",
                                   "pass" if secure == "false" else "needs_attention",
                                   "无密码锁屏" if secure == "false" else "存在安全锁屏或无法确认，不能声称可自动解锁"))
            except (RuntimeError, ValueError) as error:
                checks.append(item("android_screen_status", "fail", str(error)))

    scrcpy = executable("scrcpy")
    if not scrcpy:
        checks.append(item("scrcpy", "missing", "普通 ADB 控制可用；mirror 模式需安装 scrcpy", False))
    else:
        try:
            version = run([scrcpy, "--version"], args.timeout).splitlines()[0]
            supported = "--keep-active" in run([scrcpy, "--help"], args.timeout)
            checks.append(item("scrcpy", "pass" if supported else "needs_attention",
                               {"path": scrcpy, "version": version, "keep_active_flag": supported,
                                "note": "仅确认工具参数；物理黑屏投屏仍需真机验收"}, False))
        except RuntimeError as error:
            checks.append(item("scrcpy", "fail", str(error), False))
    return checks


def ios_checks(args):
    checks = []
    pmd = executable(args.pmd or os.environ.get("PMD3_BIN") or "pymobiledevice3")
    if not pmd:
        return [item("pymobiledevice3", "missing", "安装独立环境或用 --pmd 指定可执行文件")]
    try:
        version = run([pmd, "version"], args.timeout).strip()
        checks.append(item("pymobiledevice3", "pass", {"path": pmd, "version": version}))
        devices = json.loads(run([pmd, "usbmux", "list", "--usb", "--simple"], args.timeout))
        if not isinstance(devices, list) or not all(isinstance(d, str) for d in devices):
            raise ValueError("USB 列表格式与当前已验证工具不一致")
        checks.append(item("ios_usb_devices", "pass", devices))
    except (RuntimeError, ValueError) as error:
        return checks + [item("ios_connection", "fail", str(error))]
    if not args.udid:
        return checks + [item("ios_target", "needs_selection", "使用 --udid 明确选择目标，不自动选择第一台")]
    if args.udid not in devices:
        return checks + [item("ios_target", "missing", "没有匹配 --udid 的 USB 设备")]
    checks.append(item("ios_target", "pass", {"udid": args.udid}))
    env = {**os.environ, "PYMOBILEDEVICE3_UDID": args.udid}
    try:
        enabled = json.loads(run([pmd, "amfi", "developer-mode-status", "--udid", args.udid], args.timeout, env))
        if enabled is not True:
            return checks + [item("ios_developer_mode", "needs_attention", "在手机确认开发者模式；自检不会开启或重启手机")]
        checks.append(item("ios_developer_mode", "pass", True))
        state = json.loads(run([sys.executable, str(ROOT / "ios.py"), "--udid", args.udid,
                               "--pmd", pmd, "status"], args.timeout, env))
        if state.get("screen_state") not in ("ON", "OFF"):
            raise ValueError("无法确认屏幕状态")
        checks.append(item("ios_screen_status", "pass", state))
        checks.append(item("ios_unlock_verification", "not_checked",
                           "只读状态不证明已经解锁；需用户授权后通过截图与实际应用操作验收", False))
    except (RuntimeError, ValueError) as error:
        checks.append(item("ios_developer_service", "fail", str(error)))
    return checks


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--platform", choices=("android", "ios", "all"), default="all")
    parser.add_argument("--serial")
    parser.add_argument("--udid")
    parser.add_argument("--adb")
    parser.add_argument("--pmd")
    parser.add_argument("--timeout", type=float, default=60, help="单条只读探测的超时秒数")
    args = parser.parse_args(argv)
    if args.timeout <= 0:
        parser.error("--timeout 必须大于 0")
    checks = []
    if args.platform in ("android", "all"):
        checks.extend(android_checks(args))
    if args.platform in ("ios", "all"):
        checks.extend(ios_checks(args))
    ready = all(c["status"] == "pass" for c in checks if c["required"])
    print(json.dumps({"host": platform.system(), "python": platform.python_version(),
                      "platform": args.platform, "ready": ready,
                      "meaning": "只读前置检查，不代表真机亮灭屏或解锁已经验收",
                      "checks": checks}, ensure_ascii=False, indent=2))
    return 0 if ready else 1


if __name__ == "__main__":
    sys.exit(main())
