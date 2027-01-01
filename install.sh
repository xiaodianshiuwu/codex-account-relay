#!/bin/sh
set -eu

ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
SHARE="${CODEX_RELAY_SHARE:-$HOME/.local/share/codex-relay}"
BIN_DIR="${CODEX_RELAY_BIN_DIR:-$HOME/.local/bin}"

case "${1:-}" in
  ""|--chatgpt-share) ;;
  *) echo "Usage: sh install.sh [--chatgpt-share]" >&2; exit 2 ;;
esac

# 修改现有安装之前先校验发布包完整性。
for required in codex_relay desktop_guard runtime; do
  if [ ! -d "$ROOT/$required" ]; then
    echo "发布包不完整：缺少 $required" >&2
    exit 1
  fi
done
if [ ! -x "$ROOT/runtime/bin/python3.14" ]; then
  echo "发布包不完整：内置 Python 3.14 不可执行" >&2
  exit 1
fi
if [ ! -x "$ROOT/codex-relay-gui" ]; then
  echo "发布包不完整：缺少 codex-relay-gui" >&2
  exit 1
fi
if [ "${1:-}" = "--chatgpt-share" ]; then
  if [ ! -f "$ROOT/linux/chatgpt-share" ] || [ ! -f "$ROOT/linux/chatgpt-share.desktop" ]; then
    echo "发布包不完整：缺少 ChatGPT 共享入口文件" >&2
    exit 1
  fi
fi

mkdir -p "$SHARE" "$BIN_DIR"
rm -rf "$SHARE/codex_relay" "$SHARE/desktop_guard" "$SHARE/runtime"
cp -R "$ROOT/codex_relay" "$SHARE/codex_relay"
cp -R "$ROOT/desktop_guard" "$SHARE/desktop_guard"
cp -R "$ROOT/runtime" "$SHARE/runtime"
find "$SHARE/codex_relay" "$SHARE/desktop_guard" -name '__pycache__' -type d -prune -exec rm -rf {} + 2>/dev/null || true
if [ -f "$ROOT/i18n/cli.json" ]; then
  mkdir -p "$SHARE/codex_relay/resources"
  cp "$ROOT/i18n/cli.json" "$SHARE/codex_relay/resources/cli.json"
fi
cp "$ROOT/README.md" "$SHARE/README.md" 2>/dev/null || true
rm -rf "$SHARE/Resources"
if [ -d "$ROOT/desktop/Resources" ]; then
  cp -R "$ROOT/desktop/Resources" "$SHARE/Resources"
elif [ -d "$ROOT/Resources" ]; then
  cp -R "$ROOT/Resources" "$SHARE/Resources"
fi

PYTHON="$SHARE/runtime/bin/python3.14"

cat > "$BIN_DIR/codex-relay" <<EOF
#!/bin/sh
PYTHONPATH="$SHARE\${PYTHONPATH:+:\$PYTHONPATH}" exec "$PYTHON" -m codex_relay "\$@"
EOF
chmod 755 "$BIN_DIR/codex-relay"

cp "$ROOT/codex-relay-gui" "$SHARE/codex-relay-gui"
chmod 755 "$SHARE/codex-relay-gui"
cat > "$BIN_DIR/codex-relay-gui" <<EOF
#!/bin/sh
CODEX_RELAY_PYTHON="$PYTHON" exec "$SHARE/codex-relay-gui" "\$@"
EOF
chmod 755 "$BIN_DIR/codex-relay-gui"

if [ "${1:-}" = "--chatgpt-share" ]; then
  cp "$ROOT/linux/chatgpt-share" "$BIN_DIR/chatgpt-share"
  chmod 755 "$BIN_DIR/chatgpt-share"
  data="${XDG_DATA_HOME:-$HOME/.local/share}"
  mkdir -p "$data/applications"
  sed "s|^Exec=chatgpt-share %U|Exec=\"$BIN_DIR/chatgpt-share\" %U|" "$ROOT/linux/chatgpt-share.desktop" > "$data/applications/chatgpt-share.desktop"
fi

echo "安装完成"
echo "启动应用：$BIN_DIR/codex-relay-gui"