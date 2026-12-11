# FastFind — Everything-style offline filename search for Linux | 银河麒麟 / UOS 离线文件名秒搜

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.6+](https://img.shields.io/badge/Python-3.6%2B-blue.svg)](https://www.python.org/)
[![Platform: Linux](https://img.shields.io/badge/Platform-Linux-lightgrey.svg)](https://github.com/yangyaohope/fastfind)
[![Zero dependency](https://img.shields.io/badge/dependency-zero-green.svg)](https://github.com/yangyaohope/fastfind)
[![Offline ready](https://img.shields.io/badge/network-not%20required-green.svg)](https://github.com/yangyaohope/fastfind)

[简体中文](README.md) · [English](README.en.md)

**一个零依赖、完全离线的文件名即时搜索工具（Everything alternative for Linux）。**
只用 Python 3 标准库，不联网、不编译、不需要 root、不挑 CPU 架构——输入即出结果。

> **An Everything alternative for Linux that works fully offline.** FastFind is a zero-dependency,
> instant **filename search** tool for Linux desktops — originally built for **银河麒麟 V10 SP1
> (Kylin V10 SP1) aarch64** air-gapped machines, also usable on 统信 UOS, Ubuntu and other
> distributions on **x86_64 / ARM64 / aarch64 / loongarch64 / mips64el**.

## 目录

- [FastFind 是什么](#fastfind-是什么)
- [为什么需要它](#为什么需要它)
- [特性](#特性)
- [适用场景](#适用场景)
- [快速开始](#快速开始)
- [桌面集成](#桌面集成)
- [搜索语法](#搜索语法)
- [命令行用法](#命令行用法)
- [数据与配置](#数据与配置)
- [与其他搜索工具对比](#与其他搜索工具对比)
- [工作原理与限制](#工作原理与限制)
- [常见问题](#常见问题)
- [环境要求](#环境要求)
- [许可证](#许可证)

## FastFind 是什么

*What is FastFind*

FastFind 是一个**本地文件名搜索引擎**：先遍历指定目录建立 SQLite 索引，再把索引载入内存做匹配，
因此在百万级文件名下仍能做到输入即出。它提供独立应用窗口、开始菜单入口和一套本地网页界面，
只绑定 `127.0.0.1`，数据不出本机。

**只搜文件名，不搜正文。** 按内容找文档请用系统自带全局搜索或 Recoll。

## 为什么需要它

*Why an Everything alternative for Linux*

Windows 上的 **Everything** 依赖 NTFS 的 MFT 主文件表与 USN 变更日志实现秒搜，这套机制在
ext4 / xfs 上不存在，所以 Everything 没有 Linux 原生版。社区里最接近的是 **FSearch**，但在部分
国产系统（尤其是 **aarch64 且软件源未同步的离线环境**）里拿不到适配包，源码编译又要凑齐 GTK / GLib
开发库。

FastFind 换了一条更保守的路：**自己遍历目录建一份 SQLite 文件名索引**。代价是首次建库要等一会儿、
新文件需手动或定时重建索引；换来的是在任何架构、任何离线环境里都能确定跑起来。

## 特性

*Features*

- 中文文件名、空格分隔多关键词（AND）、`*` `?` 通配符、`re:` 正则、限定目录
- 按名称 / 修改时间 / 大小排序，双击打开文件，打开所在文件夹，复制完整路径
- 索引后台异步重建，重建期间旧索引照常可查；支持定时自动刷新
- 独立应用窗口（Chromium / Chrome / Edge 的 `--app` 模式，Firefox 退化为普通窗口），打开后光标已在搜索框
- 开始菜单入口、图标、开机自启；关闭窗口后服务常驻，再次点图标秒开
- 图形化设置索引目录，不用记命令行参数
- 只监听 `127.0.0.1`，对打开路径做白名单校验
- **Python 3 标准库实现，零第三方依赖、零网络请求、零编译**

## 适用场景

*Use cases*

| 场景 | 说明 |
|---|---|
| 离线 / 隔离内网机器 | 不能装包、不能联网、不能用 apt 源时，拷一个目录就能用 |
| 国产 Linux 桌面 | 银河麒麟 V10 SP1、统信 UOS、优麒麟等 UKUI / GNOME 环境 |
| ARM64 / 非 x86 架构 | aarch64、飞腾、鲲鹏、龙芯 loongarch64、mips64el 均可 |
| 无 root 权限 | 不写系统目录、不改软件源，全部数据放在用户家目录 |
| 只想按文件名找文件 | 比全文检索轻得多，索引小、启动快 |

## 快速开始

*Quick start*

```bash
git clone https://github.com/yangyaohope/fastfind.git
cd fastfind
bash start.sh --root /home --root /data     # --root 可重复，指定要索引的目录
```

浏览器会自动打开独立窗口，直接打字即可。若不传 `--root`，默认索引家目录；也可在界面右上角
「设置索引目录」里改，配置会记住。

## 桌面集成

*Desktop integration*

```bash
bash install_desktop.sh                  # 注册开始菜单入口，不需要 sudo
bash install_desktop.sh --autostart      # 可选：登录后静默常驻，每 10 分钟刷新索引
bash install_desktop.sh --uninstall      # 移除入口与自启
```

之后点「FastFind 文件搜索」就行，不用每次敲命令。彻底退出请点界面右下角「退出程序」。

## 搜索语法

*Search syntax*

| 输入 | 含义 |
|---|---|
| `报告` | 名称包含「报告」（大小写不敏感） |
| `报告 2025` | 同时包含两个词（AND） |
| `*.pdf` / `202?年` | 通配符 `*` 与 `?` |
| `re:^report-\d{4}\.pdf$` | 正则（以 `re:` 开头） |

## 命令行用法

*CLI*

```bash
python3 fastfind.py index --root /home --root /data    # 建立/重建索引
python3 fastfind.py search "报告" --limit 100          # 终端里搜索
python3 fastfind.py serve --port 8765                  # 只启动服务与网页界面
python3 fastfind.py serve --refresh 10                 # 每 10 分钟自动重建索引
bash start.sh --port 9000 --no-window                 # 换端口、不开窗口
```

端口被占用时自动顺延（8766…8776），窗口会跟着实际端口打开。

## 数据与配置

*Data and config*

| 内容 | 位置 |
|---|---|
| 索引数据库 | `~/.local/share/fastfind/index.db` |
| 索引目录配置 | `~/.local/share/fastfind/roots.txt` |
| 当前服务端口 | `~/.local/share/fastfind/port` |
| 桌面入口 | `~/.local/share/applications/fastfind.desktop` |

清理索引：`rm -rf ~/.local/share/fastfind`。

## 与其他搜索工具对比

*Comparison*

| 工具 | 搜文件名 | 搜正文 | 依赖 | 离线可用 | 架构限制 |
|---|---|---|---|---|---|
| **FastFind** | ✅ 输入即出 | ❌ | 仅 Python 3 标准库 | ✅ 开箱即用 | 无 |
| Everything (Windows) | ✅ 极快 | ❌ | NTFS MFT / USN | — | 仅 Windows + NTFS |
| FSearch | ✅ 极快 | ❌ | GTK3 / GLib / PCRE2 | 需对应架构的包 | 取决于是否有编译包 |
| Recoll | 一般 | ✅ 强 | Xapian + 外部过滤器 | 需备齐提取器 | 取决于是否有编译包 |
| ANGRYsearch | ✅ 极快 | ❌ | Python + Qt5 | 需源码/第三方包 | 取决于是否有编译包 |
| Catfish / plocate / fd | ✅ | ❌ | 系统索引数据库 | ✅ | 跟随系统 |

选型建议：按名字找文件用 FastFind 或 FSearch；按正文找文档用 Recoll 或系统全局搜索；
在 **aarch64 离线麒麟 / UOS** 上装不了原生包时，FastFind 是零依赖兜底方案。

## 工作原理与限制

*How it works & Limitations*

建索引时遍历根目录（自动跳过 `/proc` `/sys` `/dev` `/run` `/snap` 等），把文件名、路径、大小、
修改时间写进 SQLite；查询时把索引载入内存做匹配。后台重建用临时库原子替换，不会中断正在进行的查询。

- **不是原生 GTK 程序**：界面是本地 HTTP 服务 + 独立浏览器窗口，外观接近但底层不同
- **不实时监控文件系统**：新文件需点「重建索引」，或用 `--refresh N` 定时刷新
- **只索引文件名**：不解析文档内容，也不索引网络位置
- **单机单用户**：服务只绑定回环地址，不提供远程访问

## 常见问题

*FAQ*

**Q：aarch64 / 飞腾 / 鲲鹏 上装不了 FSearch，有替代吗？**
有。FastFind 不需要编译、不需要 GTK 开发库，Python 3 标准库即可运行，任意 CPU 架构通用。

**Q：银河麒麟 V10 SP1 离线机器怎么快速搜文件？**
把本仓库目录拷进去，跑 `bash install_desktop.sh` 注册开始菜单，之后点图标即可；资料在数据盘就在
界面「设置索引目录」里加一次路径。

**Q：Linux 上有类似 Everything 的软件吗？**
Everything 本身依赖 NTFS 特性无法移植；FSearch 是最接近的原生替代品，FastFind 则是零依赖、
不挑架构的 Everything-style 方案。

**Q：新文件搜不到？**
索引不是实时的。点界面「重建索引」，或用 `bash start.sh --refresh 10` 每 10 分钟自动刷新。

**Q：能搜 Word / PDF 里的内容吗？**
不能，只搜文件名。全文检索请用系统全局搜索或 Recoll。

## 环境要求

*Requirements*

Python 3.6+（仅标准库）、`xdg-open`、一个浏览器。Linux 桌面环境（UKUI / GNOME / KDE 均可）。

## 许可证

*License*

[MIT](LICENSE) · Copyright (c) 2026 yangyaohope

---

**Keywords**: Everything alternative for Linux, offline filename search, 离线文件搜索,
银河麒麟 文件搜索, Kylin V10 SP1, 统信 UOS, aarch64 ARM64 file search, FSearch alternative,
zero dependency Python file search, SQLite filename index, air-gapped Linux desktop search.
