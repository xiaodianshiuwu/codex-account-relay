# Codex Relay 0.6 桌面端

| 能力 | macOS 14+ | Windows x64 |
|---|---|---|
| 桌面窗口 | SwiftUI，Apple Silicon 构建 | Go + Microsoft Edge WebView2 |
| 隔离登录、捕获当前账号、显示名称、用量、诊断 | 支持 | 支持 |
| 搜索会话、只读分析 JSONL / Zstandard 压缩记录 | 支持 | 支持 |
| 手动切号和选择原会话 | 支持 | 桌面模式使用 Codex 注册的 URL，CLI 模式须先关闭桌面应用 |
| 自动接力 | 可选续跑提示词 | 阈值切号，可指定恢复窗口，不自动发言 |
| 中断、续跑回执、本机与 SSH 额度守护 | macOS 桌面 IPC | 暂无等价通信实现 |
| 菜单栏、自定义头像 | 支持 | 暂无 |
| 语言与外观 | 简中、繁中、英文、日文，浅色、深色、系统 | 同左 |

## Windows 安装与使用

解压整个 CodexRelay-Windows-x64.zip，保留 CodexRelay.exe 与 runtime 目录的相对位置。缺少 Microsoft Edge WebView2 Runtime 时，请安装 [微软提供的 Evergreen Runtime](https://developer.microsoft.com/microsoft-edge/webview2/)。电脑上需要能运行官方 Codex CLI。桌面恢复还需要安装 Codex 桌面端。不要把独立 ChatGPT 应用或命令行程序当作桌面端。

先在官方应用登录，再在账号页捕获，也可以添加另一个账号。数据保存在当前用户的 .codex-relay 目录。CODEX_RELAY_HOME 和 CODEX_HOME 可覆盖默认路径。只在本机使用这些文件，勿将数据目录打包分享。Windows 自动接力仅在窗口运行时按设置检查，需单独启用和授权重启。保存 Windows 自动接力设置会写入空提示词。未核实运行状态时自动切换会被阻止。

## 开发与验证

在仓库根目录用 Python 3.14 和 Go 1.23+ 执行 `python tools/build_windows.py`。该脚本校验 [Python 官方嵌入包](https://www.python.org/downloads/release/python-3147/) SHA-256，编译 WebView2 桌面程序并生成 dist/CodexRelay-Windows-x64.zip。窗口内资源直接嵌入 EXE，无 HTTP 服务。Go 依赖见 windows/go.mod 和 go.sum，绑定库见 [go-webview2](https://github.com/jchv/go-webview2)。

GitHub Actions 的 Windows desktop 任务在 windows-latest 上构建、解压、执行内置后端与 WebView2 测试，通过后上传压缩包。隔离测试使用模拟账号与聊天记录，不执行真实登录、真实进程退出、真实切号或业务消息发送。macOS 打包方式见 DEVELOPMENT.md。两端均未进行商业签名，macOS 使用 ad-hoc 签名。Linux、Tk 和旧安装脚本保留为历史源码。
