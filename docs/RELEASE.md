## Codex Relay 0.6.0

首个同时提供 **macOS Apple Silicon** 与 **Windows x64** 桌面包的版本。已有用户升级前，请先停止独立守护并退出旧版 Relay，保留原有账号目录。

| 下载文件 | 使用方法 |
|---|---|
| `CodexRelay-v0.6.0-macOS-arm64.zip` | macOS 14+，解压后将应用拖入「应用程序」 |
| `CodexRelay-v0.6.0-Windows-x64.zip` | 完整解压后运行 CodexRelay.exe，请保留 runtime 文件夹 |
| `SHA256SUMS.txt` | 核对上面两个压缩包 |

### 这次更新

- 重做概览、账号、会话、设置和诊断页面，提供中文、繁体中文、英语、日语及深浅主题。
- 手动切号无需额度查询。目标额度为零、过期或未知时仍可选择。支持中文长别名、同名显示、留空自动命名。
- Windows 新增托盘、头像、设备码登录、原聊天中断与续跑、本机及 SSH 独立额度守护。
- 支持压缩会话统计，改善账号刷新、取消登录、凭据轮换和切号失败恢复。自动续跑会重新核对目标轮次和回执。
- 双端包均由 GitHub Actions 构建并在对应系统运行自检。Windows 额外运行 WebView2 界面测试。

### 使用前请注意

需要官方 Codex CLI 及桌面应用，Windows 还需要 WebView2 Runtime。Mac 使用临时签名且未经公证，Windows 未签名。测试使用隔离账号和模拟桌面服务。真实登录、桌面重启、业务聊天发送和远程 SSH 环境仍需实机确认。原聊天接口兼容性取决于 Codex 版本。

[安装与平台说明](https://github.com/xiaodianshiuwu/codex-account-relay/blob/v0.6.0/docs/PLATFORMS.md) · [操作与排障](https://github.com/xiaodianshiuwu/codex-account-relay/blob/v0.6.0/docs/OPERATIONS.md)
