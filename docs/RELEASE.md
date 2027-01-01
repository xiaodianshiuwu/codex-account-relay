## Codex Relay

- 新增 Linux x64 桌面包，支持 Wayland 和 X11。
- 使用本机额度守护时，运行 `sh install.sh --chatgpt-share`，退出 ChatGPT 后从 **ChatGPT (Shared Codex)** 入口启动，共用外部 Codex app-server。
- 手动切号直接写入保存的凭据，不再联网校验、检查额度、检测运行任务或要求额外勾选重启许可。
- macOS 按普通版安装路径和 PID 操作，隔离 Codex API Runtime 与 `.codex-api`，不停止共享 daemon。
- 恢复聊天失败仍保留新账号。自动接力按阈值触发，按缓存用量或列表顺序选号，不再预检目标。
- **升级提醒**：开启自动接力即允许重启普通版，正在运行的任务可能中断。全部账号耗尽时可能重复换号，升级前请根据需要关闭自动接力。

| 文件 | 安装方法 |
| --- | --- |
| `CodexRelay-<版本>-macOS-arm64.zip` | macOS 14+，解压后替换「应用程序」里的 Codex Relay |
| `CodexRelay-<版本>-Windows-x64.zip` | 完整解压，运行 CodexRelay.exe，保留同目录的 runtime |
| `CodexRelay-<版本>-Linux-x64.zip` | 安装 GTK 3、WebKitGTK 4.1 和 xdg-utils，解压后运行 `sh install.sh` |
| `SHA256SUMS.txt` | 校验三个平台的 ZIP |

升级前请退出 Relay 并停止独立守护，**不要删除账号目录或备份**。发布流水线在三个系统上构建并测试安装包，验证使用隔离数据，不会切换真实账号。Mac 使用临时签名、未经公证；Windows 未签名。请安装官方 Codex CLI，Windows 另需 WebView2 Runtime。

[安装与平台说明](https://github.com/xiaodianshiuwu/codex-account-relay/blob/main/docs/PLATFORMS.md) · [操作与排障](https://github.com/xiaodianshiuwu/codex-account-relay/blob/main/docs/OPERATIONS.md)
