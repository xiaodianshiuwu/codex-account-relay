## Codex Relay 0.6.1

这是 0.6.0 的补丁版，保留原有功能与账号数据，提供 **macOS Apple Silicon** 和 **Windows x64** 两份完整安装包。

- macOS 可识别较新 ChatGPT 桌面版的会话界面就绪信号，同时兼容旧信号。
- 如果目标账号已校验、原 app-server 仍在运行，仅界面等待超时或原聊天链接未能确认打开，保留新账号并在应用中分别提示，不会继续发送续跑消息。
- 凭据身份不符、启动失败或原 app-server 退出／被替换时，仍按原有保护流程回滚。

| 文件 | 安装方法 |
| --- | --- |
| `CodexRelay-v0.6.1-macOS-arm64.zip` | macOS 14+，解压后替换「应用程序」里的 Codex Relay |
| `CodexRelay-v0.6.1-Windows-x64.zip` | 完整解压，运行 CodexRelay.exe，保留同目录的 runtime |
| `SHA256SUMS.txt` | 校验以上两份 ZIP |

升级前请退出 Relay 并停止独立守护，**不要删除账号目录或备份**。发布流水线在两个系统上构建并测试安装包，验证使用隔离数据，不会切换真实账号。Mac 使用临时签名、未经公证；Windows 未签名。仍需官方 Codex CLI 和桌面应用，Windows 另需 WebView2 Runtime。

[安装与平台说明](https://github.com/xiaodianshiuwu/codex-account-relay/blob/v0.6.1/docs/PLATFORMS.md) · [操作与排障](https://github.com/xiaodianshiuwu/codex-account-relay/blob/v0.6.1/docs/OPERATIONS.md)
