#!/usr/bin/env bash
# FastFind Lite 启动器
#
# 默认行为：启动服务 + 打开一个「独立应用窗口」（没有浏览器地址栏/标签栏），
#           光标已经停在搜索框里，打开就能直接打字搜。关掉窗口服务仍在后台常驻，
#           下次点图标秒开；想彻底退出点网页右下角「退出程序」。
#
#   bash start.sh                              正常启动（开始菜单图标走的就是这个）
#   bash start.sh --root /home --root /data    首次指定数据盘（界面里也能图形化设置）
#   bash start.sh --refresh 10                 每 10 分钟自动刷新索引
#   bash start.sh --no-window                  只启动服务、不开窗口（开机自启用）
#   bash start.sh --port 9000                  换端口（被占用时还会自动顺延）
#
# --app / --no-window / --no-browser 由本脚本消费，其余参数原样传给 fastfind.py。
cd "$(dirname "$0")" || exit 1

if ! command -v python3 >/dev/null 2>&1; then
  echo "错误：未找到 python3。请先确认系统已安装 Python 3（银河麒麟 V10 SP1 桌面版默认自带）。"
  exit 1
fi

PORTFILE="$HOME/.local/share/fastfind/port"
PORT=8765
NO_WINDOW=0
ARGS=()
PREV=""
for a in "$@"; do
  case "$a" in
    --app) ;;                                  # 显式要求独立窗口，本来就是默认
    --no-window|--no-browser) NO_WINDOW=1 ;;
    *)
      [ "$PREV" = "--port" ] && PORT="$a"
      ARGS+=("$a")
      ;;
  esac
  PREV="$a"
done

# 优先用 Chromium/Chrome/Edge 的 --app 模式打开无地址栏独立窗口；
# 只有 Firefox 时退化为新窗口；再不行交给 xdg-open 打开普通标签页（功能不受影响）。
open_window() {
  local url="$1" b
  for b in chromium chromium-browser google-chrome google-chrome-stable \
           microsoft-edge microsoft-edge-stable brave-browser uos-browser qaxbrowser; do
    if command -v "$b" >/dev/null 2>&1; then
      "$b" --app="$url" --no-first-run --no-default-browser-check >/dev/null 2>&1 &
      return 0
    fi
  done
  if command -v firefox >/dev/null 2>&1; then
    firefox --new-window "$url" >/dev/null 2>&1 &
    return 0
  fi
  (xdg-open "$url" >/dev/null 2>&1 || python3 -m webbrowser -t "$url") &
  return 0
}

probe() {
  python3 -c "import urllib.request,sys; urllib.request.urlopen('http://127.0.0.1:'+sys.argv[1]+'/api/stats', timeout=1)" "$1" >/dev/null 2>&1
}

# 已有实例就直接开窗，不重复启动服务
LIVE=""
if probe "$PORT"; then
  LIVE="$PORT"
elif [ -f "$PORTFILE" ]; then
  OLD=$(cat "$PORTFILE" 2>/dev/null | tr -d '[:space:]')
  if [ -n "$OLD" ] && probe "$OLD"; then LIVE="$OLD"; fi
fi
if [ -n "$LIVE" ]; then
  echo "FastFind 已在运行，直接打开界面 http://127.0.0.1:$LIVE/"
  [ "$NO_WINDOW" = "0" ] && open_window "http://127.0.0.1:$LIVE/"
  exit 0
fi

# 首次启动：先安排一个延迟开窗任务（等服务写好真实端口文件），再前台运行服务
rm -f "$PORTFILE"
if [ "$NO_WINDOW" = "0" ]; then
  (
    RP=""
    for i in $(seq 1 60); do
      sleep 0.2
      RP=$(python3 -c 'import sys,os; p=sys.argv[1]; print(open(p).read().strip()) if os.path.isfile(p) else print("")' "$PORTFILE" 2>/dev/null)
      [ -n "$RP" ] && break
    done
    [ -z "$RP" ] && RP="$PORT"
    open_window "http://127.0.0.1:$RP/"
  ) &
fi

echo "FastFind Lite 启动中：http://127.0.0.1:$PORT/"
echo "按 Ctrl+C 退出；也可在界面右下角点「退出程序」。首次使用会自动建立文件名索引。"
exec python3 fastfind.py serve --no-browser "${ARGS[@]}"
