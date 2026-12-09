# 排障、验收与交接

## 先定位哪一层失效

| 现象 | 优先检查 |
| --- | --- |
| USB 层都找不到手机 | 数据线、接口、是否真的有数据连接；充电不等于数据连接 |
| 安卓 unauthorized | 手机端允许 USB 调试；不是锁屏密码问题 |
| iPhone 信任或配对失败 | 手机端信任确认、目标 UDID；不要导出配对私钥到聊天或技能 |
| 能发现设备，但不能启动开发服务 | 开发者模式、镜像、系统与工具版本；iPhone prepare 的真实错误 |
| 屏幕熄灭后点击失效 | 先状态检查与唤醒，再截图确认界面，不盲目重发点击 |
| 已亮屏但不能继续 | 是否仍在锁屏、安全确认或其他弹窗；亮屏不是解锁 |
| 手机灭屏但电脑仍有画面 | 可能是正常安卓黑屏投屏；结合物理面板与虚拟显示状态 |
| 命令退出 0 但效果没生效 | 检查日志及实际状态；一加 scrcpy --stay-awake 就发生过这种情况 |
| iPhone off 反而点亮 | 是否直接用了切换语义的侧边键、是否多任务并发或人工同时操作；用技能脚本先读状态 |
| 新系统返回不认识的状态 | 明确报错，读取当前版本文档与返回值；不把未知状态当已就绪 |

只对可恢复故障做有界重试。USB 断开、缺少授权、安全密码锁或缺少服务需要改变外部条件时，明确指出缺失项；不要永久轮询、自动重启整台电脑或反复重启手机。

## 首次接入与控制逻辑修改后的验收

按实际改动选必要检查。手机会亮灭、测试会打开系统设置；业务任务中避免无意义重复验收。

1. 核对唯一目标、型号、系统、工具版本、原设置和更改后的值。
2. 至少一次主动 off → 确认 OFF → on → 确认亮屏并实际操作测试页面；首次建立控制入口可运行脚本 check 的三轮验证。
3. iPhone 重复 off，确认第二次不会点亮。对未知状态先离线验证“拒绝发电源键”，再按实际设备协议调整。
4. 不再发送触控，等待配置的自然超时，确认熄屏后仍能唤醒、获取新画面并操作。
5. 使用安卓黑屏投屏时，验证超过自动息屏阈值后仍有可解码画面和实际操作；检查日志、物理面板电源与退出后的 OFF。录屏帧率会随页面静止降低，不能只凭总帧数推断交互上限。
6. 最终 off，并记录最后状态。业务页面需要确认的结果以实际画面／状态为准，不能只看 PNG 文件头或应用启动响应。

iPhone 的离线边界测试随技能收录，使用临时模拟工具，不连接真实手机：

```bash
SKILL="$HOME/.codex/skills/ai-dev-phones"
python3 "$SKILL/scripts/test_ios_power.py"
```

它验证重复 off 不发电源键、未知状态拒绝输入、显式 UDID 覆盖继承的目标以及缺少设备参数时不调用底层工具。

运行语法与 frontmatter 验证并不证明真机功能。反过来，同一手机短测通过也不证明别的系统或重启路径通过。

## 后续长期恢复测试

只有用户要求或当前接入任务确实需要时执行：隔夜闲置、实际拔插、手机重启、Mac 恢复运行。分别记录是否需要重新信任、开启开发者模式、重新挂载镜像或启动其他代理。重启、断线期间保留业务上下文，不把它们隐藏成普通点击超时。

## 任务结束收尾

安卓普通任务示例：

```bash
(
  set -e
  SKILL="$HOME/.codex/skills/ai-dev-phones"
  SERIAL='已确认的目标序列号'
  trap 'python3 "$SKILL/scripts/android.py" --serial "$SERIAL" off' EXIT
  python3 "$SKILL/scripts/android.py" --serial "$SERIAL" on
  adb -s "$SERIAL" shell am start -a android.settings.DISPLAY_SETTINGS
  python3 "$SKILL/scripts/android.py" --serial "$SERIAL" screenshot /tmp/android-screen.png
)
```

iPhone 普通任务示例：

```bash
(
  set -e
  SKILL="$HOME/.codex/skills/ai-dev-phones"
  UDID='已确认的目标 UDID'
  PMD='/所选环境/bin/pymobiledevice3'
  trap 'python3 "$SKILL/scripts/ios.py" --udid "$UDID" --pmd "$PMD" off' EXIT
  python3 "$SKILL/scripts/ios.py" --udid "$UDID" --pmd "$PMD" launch com.apple.Preferences
  python3 "$SKILL/scripts/ios.py" --udid "$UDID" --pmd "$PMD" screenshot /tmp/iphone-screen.png
)
```

退出码 0 表示命令完成；1 表示执行或连接错误；2 为参数错误；130 为中断。check 的输出含每轮 PASS 和最终 JSON，安卓 mirror 还含 scrcpy 日志，不能将其全部 stdout 当成单个 JSON。截图等单次成功动作才输出单个 JSON。

## 每台设备的记录内容

记录到用户指定的设备文档或现有实战目录：日期、设备／系统、明确选择参数、电脑工具版本及可执行路径、原设置／新设置／恢复方式、测试命令和实际结果、证据位置、最后屏幕状态、未测项目与下一步。账号密码、配对记录、签名私钥和私人应用内容不进入文档或技能。

参数化脚本和本机配置分开。更新技能时只收录有新证据支持的差异；不要把一次厂商限制推广为所有 Android 的限制。发布或迁移技能前检查本机设备记录的必要性，虚拟环境按锁定清单重建，不复制整个 .venv。
