package main

/*
#cgo pkg-config: gtk+-3.0
#include <gtk/gtk.h>
static gchar **desktop_proxies(void) {
    return g_proxy_resolver_lookup(g_proxy_resolver_get_default(), "https://chatgpt.com/backend-api/wham/usage", NULL, NULL);
}
*/
import "C"
import (
	"log"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"sync"

	webview "github.com/webview/webview_go"
)

type WebView = webview.WebView

var desktopProxy = sync.OnceValue(func() string {
	if os.Getenv("https_proxy") != "" || os.Getenv("HTTPS_PROXY") != "" {
		return ""
	}
	proxies := C.desktop_proxies()
	if proxies == nil {
		return ""
	}
	defer C.g_strfreev(proxies)
	proxy := C.GoString(*proxies)
	if strings.HasPrefix(proxy, "http://") {
		return proxy
	}
	return ""
})

func backend(dir string) *exec.Cmd {
	python := os.Getenv("CODEX_RELAY_PYTHON")
	if python == "" {
		python = filepath.Join(dir, "runtime", "bin", "python3.14")
	}
	cmd := exec.Command(python, "-B", "-X", "utf8", "-m", "codex_relay.windows_bridge")
	cmd.Dir = dir
	if proxy := desktopProxy(); proxy != "" {
		cmd.Env = append(os.Environ(), "HTTPS_PROXY="+proxy)
	}
	return cmd
}

func newWindow() WebView {
	if C.gtk_init_check(nil, nil) == 0 {
		log.Fatal("Codex Relay requires a graphical session (Wayland or X11)")
	}
	w := webview.New(false)
	w.SetTitle("Codex Relay")
	w.SetSize(1180, 800, webview.HintNone)
	w.SetSize(840, 580, webview.HintMin)
	return w
}

func installTray(WebView, string) func() { return func() {} }
