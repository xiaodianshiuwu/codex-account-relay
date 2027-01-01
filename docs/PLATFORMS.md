# 桌面平台与运行环境

Codex Relay 0.6.2 提供两个桌面包，共用账号、切号、会话、续跑回执和额度守护后端。请保留整个应用目录。两端均内置 Python 运行时。

| 项目 | macOS 14+ · Apple Silicon | Windows · x64 | Linux · x64 |
|---|---|---|---|
| 界面 | SwiftUI | Go 与 [WebView2](https://github.com/jchv/go-webview2) | GTK 3 和 WebKitGTK 4.1 |
| 启动 | Codex Relay.app | CodexRelay.exe 与同目录的 runtime | `~/.local/bin/codex-relay-gui` |
| Python | 内置 | 内置 | 内置 |
| 快捷入口 | 菜单栏 | 系统托盘，左键显示，右键打开菜单 | |
| 原聊天连接 | CODEX_HOME 下的 ipc/ipc.sock | [Codex 命名管道](https://github.com/openai/codex/blob/main/codex-rs/tui/src/ide_context/ipc.rs) | 独立 app-server：`codex app-server daemon` |
| 独立额度守护 | 本机、SSH | 本机、SSH | 本机、SSH |
| 守护记录 | ~/Library/Application Support/CodexDesktopGuard | %USERPROFILE%/.codex-relay/guard | `~/.codex-relay/guard` |
| 自动接力入口 | 设置 | 自动接力 | 自动接力 |
| 签名 | ad-hoc 临时签名，未公证 | 未签名 | 未签名 |

## 安装与使用

安装并登录官方 Codex CLI 和 Codex 桌面应用。Windows 请先检查能否在终端运行 `codex --version`，需要时安装 [微软 WebView2 Evergreen Runtime](https://developer.microsoft.com/microsoft-edge/webview2/)。商店版 Codex 的应用目录与 CLI 可执行文件不同，可用 CODEX_RELAY_CODEX 指定 CLI。Windows 另有 CLI 切号模式，使用前先退出桌面应用。

两端支持捕获及隔离登录、设备码、重命名、自定义头像、额度同步、诊断、明暗主题和四种语言。可搜索会话、查看 JSONL 或 Zstandard 压缩记录的统计信息、恢复原聊天，或在切换时指定续跑提示词。账号仓库默认位于当前用户的 .codex-relay，使用本机文件保存，未额外加密。路径覆盖和数据管理见[操作说明](OPERATIONS.md)。

## Linux

请先安装以下系统依赖：GTK 3、WebKitGTK 4.1 和 xdg-utils。

- Debian / Ubuntu：`sudo apt install -y libwebkit2gtk-4.1-0 xdg-utils`
- Fedora：`sudo dnf install -y gtk3 webkit2gtk4.1 xdg-utils`
- Arch Linux：`sudo pacman -S --needed gtk3 webkit2gtk-4.1 xdg-utils`

解压安装包，在该目录打开终端并运行：

| 使用场景 | 安装命令 |
| --- | --- |
| 常规安装 | `sh install.sh` |
| 同时配置 ChatGPT 本机会话守护 | `sh install.sh --chatgpt-share` |

启动器安装到 `~/.local/bin`，程序文件保存在 `~/.local/share/codex-relay`，安装包已包含 Python。支持 Wayland 和 X11。关闭窗口后，自动接力随程序退出，独立守护继续运行。已在 Ubuntu 24.04 验证；二进制按 Ubuntu 24.04 的 glibc 构建，较旧发行版可能无法运行。

### 让 ChatGPT 和 Relay 共用 Codex app-server

1. 安装独立的 [Codex CLI](https://chatgpt.com/codex/install.sh)，确认能运行 `codex --version` 和 `chatgpt`，然后完全退出 ChatGPT。
2. 在 Linux 发布包目录运行 `sh install.sh --chatgpt-share`。安装程序会将 `chatgpt-share` 放入 `~/.local/bin`，并在 `~/.local/share/applications` 创建 `chatgpt-share.desktop`。如果设置了 `XDG_DATA_HOME`，桌面入口位于该目录下的 `applications`。
3. 从应用菜单选择 **ChatGPT (Shared Codex)**，或运行 `~/.local/bin/chatgpt-share`。启动器先运行 `codex app-server daemon start`，再将 ChatGPT 连接到同一服务。若 ChatGPT 的命令名不同，请在启动器中将 `CHATGPT_BIN` 设为可执行文件的绝对路径。
4. 在 ChatGPT 中打开目标会话，再在 Relay 的「额度守护」中选择本机和对应会话。每次重新打开 ChatGPT 时都使用此入口。

## 自动化的边界

- 关闭主窗口后，若程序仍驻留菜单栏或托盘，自动接力仍会检查。通过菜单退出程序可结束检查。独立守护要在守护页面单独停止。
- 原聊天功能依赖正在运行的 Codex 桌面应用与兼容的本地接口。若目标未加载、仍在等待审批、协议已变化或发送回执不确定，先检查原聊天，再决定后续操作。
- SSH 守护需本机有 OpenSSH 客户端、已确认的主机密钥及非交互式登录，远程主机需有兼容的 shell 和 Codex 代理。先在 Codex 中打开远程聊天。远程守护不替换本机或远程登录凭据。
- 额度数据只参与自动选号和守护。手动切到零额度账号后，服务仍可能拒绝下一次请求。

## 构建与验证

Windows 在仓库根目录使用 Python 3.14 和 Go 1.23+ 执行 `python tools/build_windows.py`，脚本验证 [Python 嵌入包](https://www.python.org/downloads/release/python-3147/) 的 SHA-256。前端打入 EXE，通过标准输入输出连接本地后端，不启动 HTTP 服务。macOS 构建和发版见[开发说明](DEVELOPMENT.md)。

CI 在两种系统上运行打包程序。命名管道、Unix socket、SSH 帧、工作轮次、凭据及额度使用隔离测试数据。Windows 的独立进程测试模拟引擎单步结果，另用状态机测试核对中断和恢复决策。未在真实账号、真实 SSH 主机或完整商店版桌面环境中验证登录、切号重启及消息发送。