# 安卓：首次接入、设置与操作

## 1. 工具和连接

Mac 需要 ADB（Android Platform Tools）与 Python 3。黑屏投屏额外需要 scrcpy；ffprobe 仅用于验收录屏。先检查现有工具，缺少时再安装。已使用 Homebrew 的 Mac 可按需运行：

```bash
brew install --cask android-platform-tools
brew install scrcpy
```

不重复部署现有环境；Python 仅用标准库。

```bash
command -v adb
adb version
adb devices -l
command -v scrcpy
scrcpy --version
```

在手机开启开发者选项和 USB 调试，使用有数据能力的线缆。`unauthorized` 表示手机端未授权当前电脑，请用户允许 USB 调试并勾选始终允许。没有弹窗先拔插数据线。部分厂商还区分 USB 调试和“USB 调试（安全设置）”；仅当实际注入权限报错时核实对应开关。

获得唯一目标后，所有命令使用 `-s` 或脚本 `--serial`。

## 2. 记录初始状态和手机设置

```bash
SERIAL='从 adb devices -l 选择的目标序列号'
adb -s "$SERIAL" shell getprop ro.product.model
adb -s "$SERIAL" shell getprop ro.build.version.release
adb -s "$SERIAL" shell settings get system screen_off_timeout
adb -s "$SERIAL" shell settings get global stay_on_while_plugged_in
adb -s "$SERIAL" shell dumpsys window policy
```

专用无密码机可用短时间自动息屏作为兜底，当前一加为 30 秒。保持充电常亮关闭，普通任务用完主动灭屏。先保存超时和其他被修改设置的原值。

本次一加的 `settings put system screen_off_timeout` 报缺少 WRITE_SETTINGS；通过“设置 → 显示与亮度 → 自动息屏”正常选择 30 秒，原值 5 分钟。其他机型先实测，不默认关闭系统权限监控或提升权限来写设置。

## 3. 技能脚本

```bash
SKILL="$HOME/.codex/skills/ai-dev-phones"
SERIAL='目标序列号'
python3 "$SKILL/scripts/android.py" --serial "$SERIAL" status
python3 "$SKILL/scripts/android.py" --serial "$SERIAL" on
python3 "$SKILL/scripts/android.py" --serial "$SERIAL" screenshot /tmp/android-screen.png
python3 "$SKILL/scripts/android.py" --serial "$SERIAL" off
```

脚本支持 status、on、off、screenshot PATH、mirror、check。截图不自动唤醒；on 使用明确的 KEYCODE_WAKEUP 和 wm dismiss-keyguard，等待 ON 且锁屏收起；off 使用明确的 KEYCODE_SLEEP 并等待 OFF。不能收起有密码的安全锁屏时明确失败。

状态中的 keyguard_showing / keyguard_secure 为字符串 `"true"` / `"false"`，暂不可得为 null；不要把 null 当 false。熄屏后 showing=true、secure=false 可以是正常滑动锁屏。

## 4. 实际操作手机

先 on，再看截图或控件树决定坐标。ADB tap / swipe 为当前显示的像素坐标；不要直接搬用其他机型或旧截图的坐标。

```bash
# 打开本次验证使用的系统页面
adb -s "$SERIAL" shell am start -a android.settings.DISPLAY_SETTINGS
# 返回或回桌面
adb -s "$SERIAL" shell input keyevent KEYCODE_BACK
adb -s "$SERIAL" shell input keyevent KEYCODE_HOME
# 坐标来自当前观察
adb -s "$SERIAL" shell input tap "$X" "$Y"
adb -s "$SERIAL" shell input swipe "$X1" "$Y1" "$X2" "$Y2" 400
# 控件树保存在手机临时目录；按需读取，结束删除本次临时文件
adb -s "$SERIAL" shell uiautomator dump /data/local/tmp/ai-phone-layout.xml
adb -s "$SERIAL" exec-out cat /data/local/tmp/ai-phone-layout.xml
```

业务应用的启动入口按用户的应用和当前工具能力选择，不把显示设置页面当成通用应用启动方式。点击后通过新截图或页面状态确认结果。

## 5. 黑屏投屏

```bash
python3 "$SKILL/scripts/android.py" --serial "$SERIAL" mirror
```

手机物理面板关闭，电脑窗口继续显示和接收操作。脚本采用 scrcpy `--turn-screen-off --keep-active --power-off-on-close`，关闭音频转发和自动剪贴板同步，最高 15 fps、最长边 1280；退出后再确认系统 OFF。

一加的 `--stay-awake` 曾因 WRITE_SECURE_SETTINGS 被拒绝，虽然 scrcpy 录制成功且退出 0，常亮设置实际仍是 0。当前用实测有效的 `--keep-active`，先检查安装版本的 `scrcpy --help` 是否支持；旧版本不支持时不要静默去掉保持活跃能力。

黑屏投屏期间 Android DisplayPowerController 可能报告 ON。结合 scrcpy 日志和 `dumpsys SurfaceFlinger` 中的物理面板 powerMode=Off 与虚拟显示 On 判断，不能只看一处 ON 就认为烧屏。

## 6. 收尾和恢复

用 trap / finally 执行 off。恢复本机自动息屏原值：同一设置页面选回 5 分钟；不同手机按自己保存的原值恢复。仅退出投屏和停止调用脚本即可停止当前控制方式，没有默认常驻或开机服务。

官方参考：[ADB](https://developer.android.com/tools/adb)、[scrcpy 屏幕操作](https://github.com/Genymobile/scrcpy/blob/master/doc/device.md)。
