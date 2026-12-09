# 第三方工具与许可证

本仓库原创指令、文档和 Python 包装脚本采用 Apache-2.0。以下工具单独安装，保留各自的许可证与使用条款；本仓库不包含它们的二进制、源码、设备镜像或配对材料。

| 工具 | 用途 | 上游与许可证／条款 |
| --- | --- | --- |
| Android SDK Platform Tools / ADB | Android USB 调试与命令 | [Android 官方下载与条款](https://developer.android.com/tools/releases/platform-tools) |
| scrcpy | Android 显示与控制 | [项目](https://github.com/Genymobile/scrcpy)、[Apache-2.0](https://github.com/Genymobile/scrcpy/blob/master/LICENSE) |
| pymobiledevice3 | iPhone USB、开发服务和控制 | [项目](https://github.com/doronz88/pymobiledevice3)、[GPL-3.0](https://github.com/doronz88/pymobiledevice3/blob/master/LICENSE) |
| Python | 运行本项目脚本 | [Python 许可说明](https://docs.python.org/3/license.html) |

`ios-requirements-macos-py314.lock.txt` 是已验证环境的包版本清单，不是这些包的再分发。安装的传递依赖也有各自许可证。若计划把外部工具、依赖或镜像放进新的分发包，应重新检查对应上游的分发要求，而不是认为本仓库许可证自动覆盖它们。
