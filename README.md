# AI Dev Phones · AI 专用开发手机

[![CI](https://github.com/imbyc/ai-dev-phones/actions/workflows/ci.yml/badge.svg)](https://github.com/imbyc/ai-dev-phones/actions/workflows/ci.yml)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)

让电脑上的 AI 接入真实开发手机，**按需唤醒、截图和操作，任务结束后灭屏**。

An agent skill and USB control scripts for dedicated Android and iPhone test devices. Includes onboarding, read-only diagnostics, explicit device selection, wake/sleep controls and verified operating notes. HarmonyOS support is planned.

## 已有能力

| 能力 | Android | iPhone |
| --- | --- | --- |
| 首次接入、授权和设置说明 | 已提供 | 已提供 |
| 只读环境自检 | doctor | doctor |
| 查询状态、亮屏、灭屏 | 脚本 | 脚本 |
| 无密码锁屏恢复 | wakeup + dismiss-keyguard | 唤醒 + 底部上滑 |
| 截图 | 先 on，截图不会自动唤醒 | 截图按需自动唤醒 |
| 点击、滑动、应用启动 | 使用文档中的 ADB 原生命令 | 脚本提供 tap / swipe / launch |
| 物理黑屏下持续投屏与操作 | scrcpy 模式已实测 | 尚未验收 |
| 鸿蒙 | 后续独立真机适配 | — |

已实测的设备是 **一加 8T / Android 14** 和 **iPhone 13 / iOS 27.0.1**，主机为 macOS。完整的工具版本、已测与未测项目见[兼容矩阵](references/compatibility.md)。这不是对所有 Android / iOS 版本的支持承诺。

## 用提示词安装

复制下面这段话，发送给 Codex 或你使用的 AI 助手，由它完成技能安装。AI 助手需要能够访问 GitHub 并执行本机命令。

```text
请帮我安装 GitHub 上的 ai-dev-phones 技能：
https://github.com/imbyc/ai-dev-phones

请先阅读仓库中的 SKILL.md，按当前 AI 工具支持的方式安装技能，并检查脚本和参考文件是否齐全。
如果已经安装，请先检查差异，保留我的设备配置和私人记录，再完成更新。
安装完成后，告诉我如何调用这个技能，以及接入 Android 或 iPhone 前还需要准备哪些工具和手机设置。
```

仓库根目录就是一个技能目录，遵循 [Agent Skills](https://agentskills.io/specification) 的 SKILL.md + scripts + references 结构。

安装完成后，可以继续对 AI 说：

```text
使用 $ai-dev-phones，检查我通过 USB 连接的安卓开发手机，按需唤醒、打开显示设置并截图，完成后灭屏。
```

技能会指导 AI 选择目标和工具，并处理首次授权、设置、验证与收尾。它不会独立常驻运行。

## 准备工具

控制脚本只使用 Python 标准库，按 Python 3.9+ 编写。Android 需要 ADB；黑屏投屏额外需要 scrcpy。iPhone 的外部工具环境已用 Python 3.14 + pymobiledevice3 11.71.0 验证。

Android 的 Mac / Homebrew 示例：

```bash
brew install --cask android-platform-tools
brew install scrcpy
adb devices -l
```

iPhone 推荐使用独立环境；只安装所需平台的工具：

```bash
SKILL="$HOME/.codex/skills/ai-dev-phones"
IOS_ENV="$HOME/.local/share/ai-dev-phones/venv"
python3.14 -m venv "$IOS_ENV"
"$IOS_ENV/bin/python" -m pip install -r "$SKILL/scripts/ios-requirements-macos-py314.lock.txt"
"$IOS_ENV/bin/pymobiledevice3" usbmux list --usb --simple
```

完整步骤：[Android](references/android.md) · [iPhone](references/ios.md)。手机需要允许 USB 调试或信任电脑；iPhone 还要核实开发者模式和匹配的开发镜像。当前已验证的 iPhone 直接控制路线没有额外安装完整 Xcode，其他版本需另行确认。

## 先做只读自检

下面参数由当前设备列表获得，不自动选择第一台。自检不会亮灭屏、开启开发者模式、重启手机或挂载镜像。

```bash
SKILL="$HOME/.codex/skills/ai-dev-phones"
python3 "$SKILL/scripts/doctor.py" --platform android --serial YOUR_ANDROID_SERIAL
python3 "$SKILL/scripts/doctor.py" --platform ios --udid YOUR_IPHONE_UDID \
  --pmd "$HOME/.local/share/ai-dev-phones/venv/bin/pymobiledevice3"
```

未指定目标时会列出设备并返回 `needs_selection`。`ready=true` 仅表示只读前置检查通过，仍需真机验证是否能唤醒、解锁并操作。Android 的可选 scrcpy 缺失不会阻止普通 ADB 就绪。退出码 0 表示所选平台的必要检查通过，1 表示缺失／未完成，2 表示参数错误。

自检 JSON 包含设备标识与本机工具路径。提交公开 Issue 前替换这些值，保留检查状态和错误原因。

## 控制示例

Android：

```bash
SKILL="$HOME/.codex/skills/ai-dev-phones"
SERIAL='YOUR_ANDROID_SERIAL'
python3 "$SKILL/scripts/android.py" --serial "$SERIAL" on
python3 "$SKILL/scripts/android.py" --serial "$SERIAL" screenshot /tmp/android-screen.png
python3 "$SKILL/scripts/android.py" --serial "$SERIAL" off
# 物理黑屏投屏，关闭窗口后灭屏
python3 "$SKILL/scripts/android.py" --serial "$SERIAL" mirror
```

iPhone：

```bash
SKILL="$HOME/.codex/skills/ai-dev-phones"
UDID='YOUR_IPHONE_UDID'
PMD="$HOME/.local/share/ai-dev-phones/venv/bin/pymobiledevice3"
python3 "$SKILL/scripts/ios.py" --udid "$UDID" --pmd "$PMD" launch com.apple.Preferences
python3 "$SKILL/scripts/ios.py" --udid "$UDID" --pmd "$PMD" screenshot /tmp/iphone-screen.png
python3 "$SKILL/scripts/ios.py" --udid "$UDID" --pmd "$PMD" off
```

任务结束用 trap / finally 收尾灭屏，详见[排障、验收和收尾](references/recovery-and-validation.md)。

## 重要差异

- 亮屏不等于已解锁；本项目面向用户授权的专用测试机，不绕过密码锁。
- iPhone 侧边键会切换亮灭状态，脚本先查询再操作，重复 off 不应误点亮。
- iPhone `lock_state=null` 表示没有独立锁屏结果，不能解释为已解锁；需截图和实际页面确认。
- Android 原生命令用像素坐标，iOS 脚本用面板原生方向的 0..1 坐标。
- 同一手机避免并行控制。Mac 可以关闭显示器，系统休眠、断电或 USB 断开后无法继续发送操作。
- 30 秒自动息屏是本次测试配置，应按自己的设备记录原值、选择超时并保留恢复方法。

## 本机配置与公开材料

可以复制 [devices.example.json](devices.example.json) 为 `devices.local.json`，只记录设备别名和非秘密元数据。它是供用户／Agent 读取的记录示例，脚本仍使用显式命令行参数，不自动加载配置。

真实设备标识、本机笔记、截图、配对记录、私钥和虚拟环境不进入仓库。依赖工具按上游方式单独安装，本仓库不打包其二进制或手机开发镜像。

## 测试与贡献

无需手机或外部 SDK 即可运行离线测试：

```bash
python3 -m unittest discover -s scripts -p 'test_*.py' -v
python3 scripts/validate_release.py
```

CI 在 macOS 和 Linux 的 Python 3.11 / 3.14 上运行离线测试；这不代表 Linux 真机控制已验收。真机结果与离线结果分别记录。贡献方式和机型报告格式见 [CONTRIBUTING.md](CONTRIBUTING.md)，后续计划见 [ROADMAP.md](ROADMAP.md)。

## 许可证与依赖

本仓库原创技能指令、文档和脚本采用 [Apache-2.0](LICENSE)。外部工具保留自己的许可证和使用条款，详见 [THIRD_PARTY.md](THIRD_PARTY.md)。
