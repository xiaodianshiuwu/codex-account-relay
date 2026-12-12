package main

import (
	_ "embed"
	"encoding/json"
	webview "github.com/jchv/go-webview2"
	"strings"
	"syscall"
	"unsafe"
)

//go:embed ui/tray.png
var iconPNG []byte

type trayItem struct{ Label, Op, ID string }
type iconData struct {
	Size               uint32
	Window             uintptr
	ID, Flags, Message uint32
	Icon               uintptr
	Tip                [128]uint16
	State, Mask        uint32
	Info               [256]uint16
	Version            uint32
	Title              [64]uint16
	InfoFlags          uint32
	GUID               [16]byte
	Balloon            uintptr
}

var user = syscall.NewLazyDLL("user32.dll")
var controls = syscall.NewLazyDLL("comctl32.dll")
var notify = syscall.NewLazyDLL("shell32.dll").NewProc("Shell_NotifyIconW")

func wide(s string) *uint16 {
	ptr, _ := syscall.UTF16PtrFromString(strings.ReplaceAll(s, "\x00", ""))
	return ptr
}

// Install and update the notification icon exclusively on the WebView UI thread.
func installTray(w webview.WebView, token string) func() {
	hwnd := uintptr(w.Window())
	icon, _, _ := user.NewProc("CreateIconFromResourceEx").Call(uintptr(unsafe.Pointer(&iconPNG[0])), uintptr(len(iconPNG)), 1, 0x30000, 32, 32, 0)
	if icon == 0 {
		icon, _, _ = user.NewProc("LoadIconW").Call(0, 32512)
	}
	user.NewProc("SendMessageW").Call(hwnd, 128, 0, icon)
	user.NewProc("SendMessageW").Call(hwnd, 128, 1, icon)
	data := &iconData{Window: hwnd, ID: 1, Flags: 7, Message: 0x8042, Icon: icon}
	data.Size = uint32(unsafe.Sizeof(*data))
	copy(data.Tip[:], syscall.StringToUTF16("Codex Relay"))
	register := func() bool {
		ok, _, _ := notify.Call(0, uintptr(unsafe.Pointer(data)))
		return ok != 0
	}
	restart, _, _ := user.NewProc("RegisterWindowMessageW").Call(uintptr(unsafe.Pointer(wide("TaskbarCreated"))))
	active := false
	var items []trayItem
	show := func() {
		user.NewProc("ShowWindow").Call(hwnd, 9)
		user.NewProc("SetForegroundWindow").Call(hwnd)
	}
	menu := func() {
		list := items
		h, _, _ := user.NewProc("CreatePopupMenu").Call()
		defer user.NewProc("DestroyMenu").Call(h)
		for i, item := range list {
			label := wide(strings.ReplaceAll(item.Label, "&", "&&"))
			user.NewProc("AppendMenuW").Call(h, 0, uintptr(i+1), uintptr(unsafe.Pointer(label)))
		}
		var pos [2]int32
		user.NewProc("GetCursorPos").Call(uintptr(unsafe.Pointer(&pos)))
		user.NewProc("SetForegroundWindow").Call(hwnd)
		choice, _, _ := user.NewProc("TrackPopupMenu").Call(h, 0x102, uintptr(pos[0]), uintptr(pos[1]), 0, hwnd, 0)
		user.NewProc("PostMessageW").Call(hwnd, 0, 0, 0)
		if choice == 0 || choice > uintptr(len(list)) {
			return
		}
		item := list[choice-1]
		if item.Op == "exit" {
			w.Terminate()
			return
		}
		show()
		args, _ := json.Marshal([]string{item.Op, item.ID})
		w.Dispatch(func() { w.Eval("window.trayAction?.(..." + string(args) + ")") })
	}
	callback := syscall.NewCallback(func(h, msg, wp, lp, id, ref uintptr) uintptr {
		switch msg {
		case uintptr(data.Message):
			if lp == 0x202 {
				show()
			} else if lp == 0x205 {
				menu()
			}
			return 0
		case 0x10:
			if active && len(items) > 0 {
				user.NewProc("ShowWindow").Call(h, 0)
				return 0
			}
		case restart:
			active = register()
		}
		r, _, _ := controls.NewProc("DefSubclassProc").Call(h, msg, wp, lp)
		return r
	})
	installed, _, _ := controls.NewProc("SetWindowSubclass").Call(hwnd, callback, 1, 0)
	active = installed != 0 && register()
	w.Bind("updateTray", func(key string, list []trayItem) bool {
		if key != token {
			return false
		}
		w.Dispatch(func() { items = list })
		return true
	})
	return func() {
		controls.NewProc("RemoveWindowSubclass").Call(hwnd, callback, 1)
		notify.Call(2, uintptr(unsafe.Pointer(data)))
		user.NewProc("DestroyIcon").Call(icon)
	}
}
