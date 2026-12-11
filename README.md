# FastFind

**零依赖、离线可用的文件名即时搜索工具。** 只用 Python 3 标准库，不联网、不编译、不需要 root、不挑 CPU 架构——输入即出结果。

最初为**银河麒麟 V10 SP1（aarch64）完全离线的内网机器**编写，也适用于统信 UOS、Ubuntu 及其它 Linux 桌面，x86_64 / aarch64 / loongarch64 / mips64el 都能跑。

## 为什么会有这个东西

Windows 上的 Everything 靠 NTFS 的 MFT 主文件表 + USN 日志实现秒搜，这套机制在 ext4/xfs 上并不存在，因此没有 Linux 原生版。最接近的替代品是 FSearch，但一些国产系统（尤其是 aarch64 且软件源未同步的环境）里拿不到适配包。

FastFind 换了一条更保守的路：**自己遍历目录建一份 SQLite 文件名索引，载入内存后做前缀/子串/通配符匹配**。代价是首次建库要等一会儿、新文件需要手动或定时重建索引；换来的是在任何架构上都能确定跑起来。

## 特性

- 中文文件名、空格分隔多关键词（AND）、`*` `?` 通配符、`re:` 正则、限定目录
- 按名称 / 修改时间 / 大小排序，双击打开文件，打开所在文件夹，复制完整路径
- 索引后台异步重建，重建期间旧索引照常可查；支持定时自动刷新
- 独立应用窗口（Chromium / Chrome / Edge 的 `--app` 模式，Firefox 退化为普通窗口），打开后光标已在搜索框
- 开始菜单入口、图标、开机自启；关闭窗口后服务常驻，再次点图标秒开
- 图形化设置索引目录，不用记命令行参数
- 只监听 `127.0.0.1`，数据不出本机；对打开路径做白名单校验

> **只搜文件名，不搜正文。** 要按内容找文档请用系统自带全局搜索或 Recoll。

## 快速开始

```bash
git clone https://github.com/yangyaohope/fastfind.git
cd fastfind
bash start.sh --root /home --root /data     # --root 可重复，指定要索引的目录
```

浏览器会自动打开独立窗口，直接打字即可。若不传 `--root`，默认索引家目录；也可在界面右上角「设置索引目录」里改，配置会记住。

想从开始菜单启动（推荐）：

```bash
bash install_desktop.sh                  # 注册开始菜单入口，不需要 sudo
bash install_desktop.sh --autostart      # 可选：登录后静默常驻，每 10 分钟刷新索引
bash install_desktop.sh --uninstall      # 移除入口与自启
```

之后点「FastFind 文件搜索」就行，不用每次敲命令。彻底退出请点界面右下角「退出程序」。

## 搜索语法

| 输入 | 含义 |
|---|---|
| `报告` | 名称包含「报告」（大小写不敏感） |
| `报告 2025` | 同时包含两个词（AND） |
| `*.pdf` / `202?年` | 通配符 `*` 与 `?` |
| `re:^report-\d{4}\.pdf$` | 正则（以 `re:` 开头） |

## 命令行用法

```bash
python3 fastfind.py index --root /home --root /data    # 建立/重建索引
python3 fastfind.py search "报告" --limit 100          # 终端里搜索
python3 fastfind.py serve --port 8765                  # 只启动服务与网页界面
python3 fastfind.py serve --refresh 10                 # 每 10 分钟自动重建索引
bash start.sh --port 9000 --no-window                 # 换端口、不开窗口
```

端口被占用时自动顺延（8766…8776），窗口会跟着实际端口打开。

## 数据与配置

| 内容 | 位置 |
|---|---|
| 索引数据库 | `~/.local/share/fastfind/index.db` |
| 索引目录配置 | `~/.local/share/fastfind/roots.txt` |
| 当前服务端口 | `~/.local/share/fastfind/port` |
| 桌面入口 | `~/.local/share/applications/fastfind.desktop` |

清理索引：`rm -rf ~/.local/share/fastfind`。

## 工作原理与限制

建索引时遍历根目录（自动跳过 `/proc` `/sys` `/dev` `/run` `/snap` 等），把文件名、路径、大小、修改时间写进 SQLite；查询时把索引载入内存做匹配。后台重建用临时库原子替换，不会中断正在进行的查询。

- **不是原生 GTK 程序**：界面是本地 HTTP 服务 + 独立浏览器窗口，外观接近但底层不同
- **不实时监控文件系统**：新文件需点「重建索引」，或用 `--refresh N` 定时刷新
- **只索引文件名**：不解析文档内容，也不索引网络位置
- **单机单用户**：服务只绑定回环地址，不提供远程访问

## 环境要求

Python 3.6+（仅标准库）、`xdg-open`、一个浏览器。Linux 桌面环境（UKUI / GNOME / KDE 均可）。

## 许可证

[MIT](LICENSE)
