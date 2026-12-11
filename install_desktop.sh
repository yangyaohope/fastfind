#!/usr/bin/env bash
# 把 FastFind Lite 注册成开始菜单里的桌面应用（只写用户家目录，不需要 root）
#
#   bash install_desktop.sh                 安装开始菜单入口（只需做一次）
#   bash install_desktop.sh --autostart    同时设置登录后后台常驻（不弹窗，每 10 分钟刷新索引）
#   bash install_desktop.sh --uninstall   移除上面创建的入口
#
# 安装后：点开始菜单「FastFind 文件搜索」就打开独立窗口、光标已在搜索框，直接打字即可。
# 数据盘不用敲命令，在界面上点「设置索引目录」填进去就行。
#
# 从 Windows / U 盘拷来的 .sh 常丢失执行权限，用 `bash 脚本名` 运行即可。
set -u
DIR="$(cd "$(dirname "$0")" && pwd)"
START="$DIR/start.sh"
ICON="$DIR/fastfind.svg"
APPS="$HOME/.local/share/applications"
AUTO="$HOME/.config/autostart"
DESKTOP="$APPS/fastfind.desktop"

if [ "${1:-}" = "--uninstall" ]; then
  rm -f "$DESKTOP" "$AUTO/fastfind.desktop"
  echo "已移除开始菜单入口与开机自启。索引数据仍在 ~/.local/share/fastfind/，"
  echo "如需彻底清理请执行： rm -rf ~/.local/share/fastfind"
  exit 0
fi

if ! command -v python3 >/dev/null 2>&1; then
  echo "错误：未找到 python3。FastFind Lite 需要 Python 3（麒麟 V10 SP1 桌面版默认自带）。"
  exit 1
fi
if [ ! -f "$START" ] || [ ! -f "$DIR/fastfind.py" ] || [ ! -f "$ICON" ]; then
  echo "错误：目录下缺少 start.sh / fastfind.py / fastfind.svg，请保持解压后的目录结构完整。"
  exit 1
fi

chmod +x "$START" "$DIR/fastfind.py" 2>/dev/null || true
mkdir -p "$APPS"

cat > "$DESKTOP" <<EOF
[Desktop Entry]
Type=Application
Version=1.0
Name=FastFind 文件搜索
Name[zh_CN]=FastFind 文件搜索
GenericName=File Search
Comment=离线文件名即时搜索（Everything 式，无需联网）
Comment[zh_CN]=离线文件名即时搜索（Everything 式，无需联网）
Exec=/bin/bash "$START" --app
Icon=$ICON
Path=$DIR
Terminal=false
Categories=Utility;FileTools;System;
Keywords=search;find;everything;文件;搜索;文件名;
StartupNotify=false
EOF
chmod 644 "$DESKTOP"

if [ "${1:-}" = "--autostart" ]; then
  mkdir -p "$AUTO"
  cat > "$AUTO/fastfind.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=FastFind 文件搜索
Comment=登录后后台常驻（不弹窗）并每 10 分钟刷新索引
Exec=/bin/bash "$START" --no-window --refresh 10
Icon=$ICON
Path=$DIR
Terminal=false
X-GNOME-Autostart-enabled=true
EOF
  chmod 644 "$AUTO/fastfind.desktop"
  echo "已设置开机自启：登录后服务静默常驻（不弹窗），每 10 分钟自动刷新索引；"
  echo "要点图标才会打开搜索窗口，直接复用已跑起来的服务，秒开。"
fi

# 部分 UKUI 桌面需要刷新桌面数据库才能立刻在开始菜单搜到
if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database "$APPS" >/dev/null 2>&1 || true
fi

echo "安装完成。以后只需在开始菜单点「FastFind 文件搜索」——"
echo "  会打开一个独立窗口，光标已在搜索框，直接打字就出结果，不用再敲命令。"
echo "资料在数据盘：界面上点「设置索引目录」把 /data 之类路径填进去即可（会记住）。"
echo "想登录后自动常驻：再执行一次  bash install_desktop.sh --autostart"
