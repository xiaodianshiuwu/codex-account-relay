<div align="center">

<img src="desktop/Assets/AppIcon.iconset/icon_128x128.png" width="88" alt="Codex Relay">

# Codex Relay

**换一个账号，接着刚才的聊天。**
在 macOS、Windows 和 Linux 上管理 Codex 账号、查看额度、分析会话，或等额度恢复后继续原任务。

[![Release](https://img.shields.io/github/v/release/xiaodianshiuwu/codex-account-relay?style=flat-square&color=5955cf&label=Release)](https://github.com/xiaodianshiuwu/codex-account-relay/releases/latest)
[![macOS](https://github.com/xiaodianshiuwu/codex-account-relay/actions/workflows/cross-platform.yml/badge.svg?branch=main)](https://github.com/xiaodianshiuwu/codex-account-relay/actions/workflows/cross-platform.yml)
[![Windows](https://github.com/xiaodianshiuwu/codex-account-relay/actions/workflows/windows.yml/badge.svg?branch=main)](https://github.com/xiaodianshiuwu/codex-account-relay/actions/workflows/windows.yml)
[![Linux](https://github.com/xiaodianshiuwu/codex-account-relay/actions/workflows/linux.yml/badge.svg?branch=main)](https://github.com/xiaodianshiuwu/codex-account-relay/actions/workflows/linux.yml)
[![MIT](https://img.shields.io/badge/License-MIT-087969?style=flat-square)](LICENSE)

[下载](#下载与安装)　·　[开始使用](#第一次使用)　·　[自动接力](#自动接力与额度守护)　·　[常见问题](#常见问题)　·　[English](#english)

</div>

<table>
<tr><td width="50%"><img alt="Windows 浅色概览，当前账号、小时和周额度、最近会话" src="docs/images/windows.png"></td><td width="50%"><img alt="macOS 深色概览" src="docs/images/macos.png"></td></tr>
<tr><td align="center"><b>Windows</b> · 浅色</td><td align="center"><b>macOS</b> · 深色</td></tr>
</table>

## 下载与安装

| 平台 | 正式版下载 | 安装方式 |
| --- | --- | --- |
| **Windows x64** | [下载 Windows ZIP](https://github.com/xiaodianshiuwu/codex-account-relay/releases/download/v0.6.2/CodexRelay-v0.6.2-Windows-x64.zip) | 完整解压，运行 `CodexRelay.exe`，保留同目录的 `runtime` |
| **macOS 14+ · Apple Silicon** | [下载 macOS ZIP](https://github.com/xiaodianshiuwu/codex-account-relay/releases/download/v0.6.2/CodexRelay-v0.6.2-macOS-arm64.zip) | 解压，将 `Codex Relay.app` 拖入「应用程序」 |
| **Linux x64** | [下载 Linux ZIP](https://github.com/xiaodianshiuwu/codex-account-relay/releases/download/v0.6.2/CodexRelay-v0.6.2-Linux-x64.zip) | 解压后进入 `CodexRelay` 目录，运行 `sh install.sh` |
| **完整性校验** | [SHA256SUMS.txt](https://github.com/xiaodianshiuwu/codex-account-relay/releases/latest/download/SHA256SUMS.txt) | Windows 用 `Get-FileHash`，Mac 用 `shasum -a 256`，Linux 用 `sha256sum` |

请先安装并登录 [Codex CLI](https://github.com/openai/codex)。三个平台均已内置 Python 运行时，macOS 和 Windows 桌面接力需安装 Codex 桌面应用。Windows 如果缺少浏览器运行时，请安装 [WebView2 Evergreen Runtime](https://developer.microsoft.com/microsoft-edge/webview2/)。Windows 包未签名，Mac 包使用临时签名，未经 Apple 公证。

> [!TIP]
> 从旧版升级时，先停止独立守护并退出 Relay，再替换应用。保留用户目录下的 `.codex-relay`。升级后检查自动接力的目标聊天、提示词和启用状态。

### Linux

请先安装以下系统依赖：GTK 3、WebKitGTK 4.1 和 xdg-utils。

- Debian / Ubuntu：`sudo apt install -y libwebkit2gtk-4.1-0 xdg-utils`
- Fedora：`sudo dnf install -y gtk3 webkit2gtk4.1 xdg-utils`
- Arch Linux：`sudo pacman -S --needed gtk3 webkit2gtk-4.1 xdg-utils`

解压安装包，在该目录打开终端并运行：

| 使用场景 | 安装命令 |
| --- | --- |
| 常规安装 | `sh install.sh` |
| 同时配置 ChatGPT 本机会话守护 | `sh install.sh --chatgpt-share` |

安装包已包含 Python。安装后运行 `~/.local/bin/codex-relay-gui`，支持 Wayland 和 X11。关闭窗口会停止自动接力，独立守护仍在后台运行。已在 Ubuntu 24.04 验证；二进制按 Ubuntu 24.04 的 glibc 构建，较旧发行版可能无法运行。

使用[官方安装脚本](https://chatgpt.com/codex/install.sh)安装独立的 Codex CLI。仅使用 CLI 时，可以查看会话、查询额度和切换账号，切换时请取消勾选「重启并恢复」。

**在 ChatGPT 中使用本机额度守护**，请先完全退出 ChatGPT，在解压目录运行 `sh install.sh --chatgpt-share`。这条命令会同时安装 Relay、`chatgpt-share` 和 `chatgpt-share.desktop`。以后从应用菜单打开 **ChatGPT (Shared Codex)**。启动器先启动外部 Codex app-server，再让 ChatGPT 和 Relay 共用它。打开目标会话后，在 Relay 的「额度守护」中选择该会话。[配置说明](docs/PLATFORMS.md#linux)

## 第一次使用

1. **保存当前账号。** 在「账号」选择「捕获当前账号」。添加其他账号时可使用独立的浏览器登录流程或设备码。别名可留空，也可填写中文，显示名和头像随时可以改。
2. **找到原聊天。** 在「会话」按标题、项目目录或 ID 搜索，按创建账号筛选。打开详情可以查看输入、输出、缓存命中率和压缩记录。支持 `.jsonl` 和 `.jsonl.zst`。
3. **决定切号后做什么。** 选择目标账号，可以只切号、重新打开指定聊天，或再填写续跑提示词。桌面切号会关闭并重启 Codex，请先看清确认页上的账号和聊天。

**手动切号不查询额度。** 目标账号剩余 0%、数据过期或暂时无法查询时仍能切换，无需 `--force`。服务端仍可能拒绝新的模型请求。直接使用已保存的凭据，保留切换前的备份。打开聊天失败会保留新账号。

**与 Codex API 分开运行。** macOS 按普通版的安装路径和进程号操作，跳过独立的 `.codex-api` 目录和 Codex API Runtime。桌面切号会中断普通版正在运行的任务。

<details>
<summary><b>查看会话分析和额度守护界面</b></summary>

![会话搜索与分析](docs/images/sessions.png)

![本机和 SSH 额度守护](docs/images/guard.png)

预览使用模拟账号和会话。Mac 图片由 SwiftUI 离屏渲染，Windows 图片来自相同前端的 Chromium 预览。

</details>

## 自动接力与额度守护

| 想做的事 | 自动接力 | 额度守护 |
| --- | --- | --- |
| 额度不足时 | 选择另一个可用账号 | 保留账号，等待额度恢复 |
| Codex 桌面应用 | 切换时重启 | 保持运行 |
| 适用聊天 | 指定的本机聊天 | 本机或已连接的 SSH 聊天 |
| 退出 Relay 后 | 停止新检查 | 独立进程继续监控 |
| 设置入口 | Mac「设置」或 Windows / Linux「自动接力」 | 「额度守护」 |

**换号继续。** 设置剩余额度阈值和检查间隔，选择「最佳额度」或「账号顺序」。开启自动接力即允许重启普通版。目标账号不做在线预检，按缓存用量或列表顺序选取。所有账号都耗尽时仍可能反复切换。提示词留空时只执行切号和所选的会话恢复。填写提示词时必须指定原聊天，收到新轮次 ID 后才会报告续跑成功。

**原账号等待。** 先在 Codex 中打开聊天，再到「额度守护」选择主机和会话。默认 5 小时额度剩余 ≤ 5% 时暂停，恢复到 ≥ 10% 后继续。可调整两项阈值、检查间隔和续跑文字。周额度用于展示，服务明确拒绝请求时继续等待。修改设置后重新开始守护才会应用新配置。

> [!IMPORTANT]
> 同一个本机聊天请只用一种自动化。停止守护会取消后续自动操作，当前任务保持原状。聊天正在等待审批或回执不明确时，Relay 不会代替你审批或重复发送。

## 常见问题

<details>
<summary><b>关掉窗口后还在检查吗？</b></summary>

Mac 菜单栏或 Windows 托盘里还能看到 Relay 时，程序仍在运行。Windows 左键显示窗口，右键可以切换账号、刷新额度或退出。已启动的独立守护需要在「额度守护」中手动停止。

</details>

<details>
<summary><b>为什么能切号，却没能继续聊天？</b></summary>

切号、重新打开会话、发送下一轮是三个步骤。先检查目标聊天是否已在 Codex 中加载，是否有待处理的输入或审批。原聊天接口随 Codex 版本变化，无法确认回执时，请先查看原聊天。可在「诊断」查看应用路径、进程和账号状态。

</details>

<details>
<summary><b>账号和聊天数据放在哪里？</b></summary>

Relay 默认把账号凭据、设置与备份保存在当前用户的 `.codex-relay`，凭据文件没有额外加密。聊天记录从 Codex 数据目录读取。请勿将账号仓库、备份或真实聊天记录上传到公开仓库。支持用 `CODEX_HOME`、`CODEX_RELAY_HOME` 和 `CODEX_RELAY_CODEX` 指定路径。

</details>

<details>
<summary><b>如何守护 SSH 上的聊天？</b></summary>

先在 Codex 连接远程主机并打开聊天。确认本机 OpenSSH 可以免交互连接该主机，再在「额度守护」筛选远程主机。远程守护使用现有的 Codex 服务，不把本机账号复制到远程。

</details>

## 测试与开发

GitHub Actions 在 Linux、Windows 和 macOS 上验证发布包。测试覆盖账号事务、回滚、原聊天回执、SSH 协议、独立守护和压缩会话。Linux 和 Windows 还会运行界面测试。自动化使用隔离凭据与模拟聊天，尚未覆盖真实账号登录、商店版桌面重启、真实 SSH 主机和业务消息发送。

[平台与依赖](docs/PLATFORMS.md) · [操作与排障](docs/OPERATIONS.md) · [开发与测试](docs/DEVELOPMENT.md) · [产品定义](docs/PRD.md) · [发布记录](https://github.com/xiaodianshiuwu/codex-account-relay/releases)

## English

**Codex Relay** manages local Codex accounts on macOS, Windows and Linux. Search conversations, inspect cache usage, switch accounts and reopen the original chat. Manual switching works even when quota is empty or unknown. Automatic handoff can switch accounts and continue a selected local chat. Quota Guard can wait for a reset on the same account, including supported SSH sessions.

Download the [v0.6.2 release](https://github.com/xiaodianshiuwu/codex-account-relay/releases/download/v0.6.2/CodexRelay-v0.6.2-Linux-x64.zip) for Linux x64, or the matching ZIP for macOS or Windows, and install the official Codex CLI.

### Linux

Install GTK 3, WebKitGTK 4.1 and xdg-utils using the command for your distribution.

| Distribution | Command |
| --- | --- |
| Debian / Ubuntu | `sudo apt install libwebkit2gtk-4.1-0 xdg-utils` |
| Fedora | `sudo dnf install gtk3 webkit2gtk4.1 xdg-utils` |
| Arch Linux | `sudo pacman -S --needed gtk3 webkit2gtk-4.1 xdg-utils` |

Extract the ZIP archive and open a terminal in the extracted folder, then run one of these commands:

| Use case | Command |
| --- | --- |
| Routine install | `sh install.sh` |
| Also set up ChatGPT local sessions | `sh install.sh --chatgpt-share` |

Launch the app with `~/.local/bin/codex-relay-gui`. The package includes Python. Supports Wayland and X11. Verified on Ubuntu 24.04; built against Ubuntu 24.04 glibc, so older distributions may not run it. The interface supports English, 简体中文, 繁體中文 and 日本語. Credentials are stored locally without additional encryption. Desktop integration depends on the installed Codex version.

#### ChatGPT local sessions

To use ChatGPT with local Quota Guard, quit ChatGPT completely, then run `sh install.sh --chatgpt-share` in the extracted folder. After installing, reopen ChatGPT from the application menu by choosing **ChatGPT (Shared Codex)** — do not launch ChatGPT directly. The `chatgpt-share` launcher starts a standalone Codex app-server first, then connects ChatGPT to the same service so ChatGPT and Relay share local sessions. Open the target session in ChatGPT, then select it in Relay's **Quota Guard**. See [docs/PLATFORMS.md](docs/PLATFORMS.md#linux) for details.

---

独立开源项目，与 OpenAI 无隶属关系。感谢 [progressrdx/codex-auto-resume](https://github.com/progressrdx/codex-auto-resume) 的原聊天协议实现。
[MIT License](LICENSE) · [第三方声明](THIRD_PARTY_NOTICES.md) · [参与贡献](CONTRIBUTING.md)
