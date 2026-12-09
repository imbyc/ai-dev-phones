# iPhone：首次接入、设置与操作

## 1. 先读取真实能力

当前直接 CoreDevice 路线在 iPhone 13 / iOS 27.0.1 上验证。先检查已有工具与 USB 设备；没有完整 Xcode 不等于这条路线不能运行，也不要把此结果套到旧版 iOS。

已安装 pymobiledevice3 后：

```bash
PMD='/所选环境/bin/pymobiledevice3'
"$PMD" usbmux list --usb --simple
```

该命令仅列 UDID，不读取整个账户或备份。需要机型与版本时可使用 usbmux list 的简要设备信息，不导出全部 lockdown 数据。多设备时明确目标 UDID。

手机上确认“信任此电脑”，在“设置 → 隐私与安全性 → 开发者模式”确认开启。若开关不存在，可按当前工具帮助使用 amfi reveal-developer-mode；开启可能要求重启及手机端再次确认。只有确实出现手机端安全确认时请用户完成那一步。不要因无锁屏密码就省略信任或开发者模式。

## 2. 工具安装与固定依赖

优先复用已安装的可信环境。技能的 iOS 脚本用 `--pmd` 接受任意明确的可执行路径，不依赖原实战目录。新建环境的已验证组合是 Mac + Python 3.14 + pymobiledevice3 11.71.0，依赖快照随技能保存：

```bash
SKILL="$HOME/.codex/skills/ai-dev-phones"
IOS_ENV="$HOME/.local/share/ai-dev-phones/venv"
python3.14 -m venv "$IOS_ENV"
"$IOS_ENV/bin/python" -m pip install -r "$SKILL/scripts/ios-requirements-macos-py314.lock.txt"
PMD="$IOS_ENV/bin/pymobiledevice3"
```

锁定清单是本次 Mac / Python 3.14 环境快照，不承诺适配旧 Python 或所有系统。跨环境应检查当前上游文档和兼容版本；不要盲目升级现有工作环境。

## 3. 开发服务与设置

```bash
UDID='目标调试 UDID'
"$PMD" amfi developer-mode-status --udid "$UDID"
"$PMD" mounter auto-mount --udid "$UDID"
"$PMD" developer core-device get-display-info --udid "$UDID"
```

工具可使用无 root 的用户态开发隧道。auto-mount 在已有镜像时直接成功；首次准备可能需要下载 Apple 签名镜像、网络个性化并耗时较久。实际服务由系统和镜像共同决定，不能只看 iOS 大版本。未经任务需要不执行 replace、不更换正在工作的镜像。

当前机原为自动锁定 5 分钟，通过“设置 → 显示与亮度 → 自动锁定”改成 30 秒；开发者模式和镜像原已就绪。新机记录原值后按用户目标调整。保留按需亮屏，避免设为永不锁定。

旧版 iOS 或缺少所需服务时，记录具体能力错误，查当前官方／项目文档评估 Xcode + WebDriverAgent 等路线。签名、开发者账号与用户登录是另一组条件；不要把只发现 USB 或能截图当成已经能控制。

## 4. 技能脚本

全局参数放在子命令前。每次显式给 UDID；pymobiledevice3 来自 --pmd、PMD3_BIN 或 PATH，不自动选择其他设备。

```bash
SKILL="$HOME/.codex/skills/ai-dev-phones"
UDID='目标调试 UDID'
PMD='/所选环境/bin/pymobiledevice3'
python3 "$SKILL/scripts/ios.py" --udid "$UDID" --pmd "$PMD" status
python3 "$SKILL/scripts/ios.py" --udid "$UDID" --pmd "$PMD" on
python3 "$SKILL/scripts/ios.py" --udid "$UDID" --pmd "$PMD" launch com.apple.Preferences
python3 "$SKILL/scripts/ios.py" --udid "$UDID" --pmd "$PMD" screenshot /tmp/iphone-screen.png
python3 "$SKILL/scripts/ios.py" --udid "$UDID" --pmd "$PMD" off
```

- status：只读屏幕状态，lock_state=null 表示未取得独立锁屏结果。
- on：灭屏时先侧边键亮屏，再底部上滑；已经亮屏则保留原页。不是密码解锁器。
- off：先读状态，仅在亮屏时发送侧边键，再确认 off；重复调用不应误点亮。
- home：显式回桌面；人工点亮后仍在锁屏页时可用，再进入目标应用。
- launch BUNDLE_ID：按需唤醒、启动应用，保留已运行应用。
- screenshot PATH：按需唤醒后保存 PNG；截图仅当前本机用户可读写。
- tap X Y、swipe X1 Y1 X2 Y2：按需唤醒，坐标为面板原生方向 0..1，不是像素或屏幕点数。
- prepare：准备镜像，随后读取状态；与普通命令不同，可能发生下载。
- check：三轮灭屏、唤醒和打开设置，最终 off。

如果屏幕已经亮着但显示锁屏界面，on 不会盲目上滑，以免在正常应用中触发退出手势。结合截图选择 home，再回目标应用。

## 5. 真实状态与操作

当前设备有 backlightState=off / activeOn；脚本还将 activeDim 视为亮屏，未知值明确报错。get-lockstate 在当前镜像返回 action is not implemented，因此没有伪造“已解锁”字段。以截图和实际进入应用确认可操作性。

竖屏截图为 1170×2532，坐标中央是 0.5,0.5。点击与拖动的归一化坐标按面板原生方向计算；旋转后结合 orientation 换算。不要把 Android 像素坐标直接传入。

侧边键原始命令是 `developer core-device hid button lock press`，会切换状态，不用它代替幂等的 on/off。

## 6. 收尾与边界

用 trap / finally 调用 off。除 check 外，截图、触控和应用操作不会在每个动作结束时自动灭屏，以便完成整个任务。

当前只验收“按需唤醒操作、结束灭屏”，没有验收安卓式物理黑屏下持续投屏。隔夜、拔插和重启恢复另做实际验证；prepare 不能替代完整恢复验收。

恢复自动锁定：按记录原值恢复，当前机原值 5 分钟。技能不默认安装 App、开机自启或常驻控制服务。

官方参考：[pymobiledevice3](https://github.com/doronz88/pymobiledevice3)、[操作示例](https://doronz88.github.io/pymobiledevice3/latest/guides/cli-recipes/)、[屏幕能力](https://doronz88.github.io/pymobiledevice3/latest/guides/screen-mirroring/)。
