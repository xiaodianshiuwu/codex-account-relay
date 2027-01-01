package main

import (
	"os"
	"os/exec"
	"path/filepath"
	"syscall"

	webview "github.com/jchv/go-webview2"
)

type WebView = webview.WebView

func backend(dir string) *exec.Cmd {
	cmd := exec.Command(filepath.Join(dir, "runtime", "python.exe"), "-B", "-X", "utf8", "-m", "codex_relay.windows_bridge")
	cmd.Dir = dir
	cmd.SysProcAttr = &syscall.SysProcAttr{HideWindow: true, CreationFlags: 0x08000000}
	return cmd
}

func newWindow() WebView {
	w := webview.NewWithOptions(webview.WebViewOptions{AutoFocus: true, DataPath: filepath.Join(os.Getenv("LOCALAPPDATA"), "CodexRelay", "WebView2"), WindowOptions: webview.WindowOptions{Title: "Codex Relay", Width: 1180, Height: 800, Center: true}})
	if w == nil {
		panic("WebView2 unavailable")
	}
	w.SetSize(840, 580, webview.HintMin)
	return w
}
