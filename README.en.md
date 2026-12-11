# FastFind — Everything-style offline filename search for Linux

[简体中文 / Chinese README](README.md) · [MIT License](LICENSE)

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.6+](https://img.shields.io/badge/Python-3.6%2B-blue.svg)](https://www.python.org/)
[![Zero dependency](https://img.shields.io/badge/dependency-zero-green.svg)](https://github.com/yangyaohope/fastfind)

**FastFind is a zero-dependency, fully offline, instant filename search tool for Linux — an
Everything alternative that needs no internet, no compilation, no root privileges, and works on
any CPU architecture.** It uses only the Python 3 standard library.

It was originally built for air-gapped **Kylin V10 SP1 (银河麒麟) aarch64** desktops where no
native FSearch package was available, and also runs on UnionTech UOS, Ubuntu and other Linux
distributions on x86_64, ARM64 / aarch64, loongarch64 and mips64el.

> ⚠️ FastFind searches **file names only**, not file contents. For full-text search use Recoll
> or your desktop's built-in global search.

## Why another file search tool?

Windows' **Everything** is fast because it reads the NTFS Master File Table (MFT) and the USN
change journal. Linux filesystems such as ext4 and xfs have no equivalent, so Everything cannot
be ported. **FSearch** is the closest native alternative, but on some Chinese Linux distributions
— especially aarch64 machines whose package indexes were never synced — no compatible build is
available, and compiling from source requires a full GTK/GLib development stack.

FastFind takes a simpler route: walk the directories once, build a **SQLite filename index**, load
it into memory, and match queries there. The trade-off is an initial indexing pass and periodic
rebuilds instead of real-time updates; the benefit is that it runs anywhere with Python 3.

## Features

- Instant, as-you-type filename search with Chinese support
- Multiple AND keywords, `*` / `?` wildcards, `re:` regular expressions, path scoping
- Sort by name, modification time or size; open files, open containing folders, copy paths
- Asynchronous background index rebuild (SQLite atomic swap) — queries keep working during rebuild
- Scheduled refresh (`--refresh N`) as an alternative to filesystem monitoring
- Standalone app window via Chromium/Chrome/Edge `--app` mode (Firefox falls back to a normal window)
- Start-menu entry, icon, autostart, single-instance reuse, graphical configuration of index roots
- Binds to `127.0.0.1` only, with a path whitelist on file-open requests
- **Python 3 standard library only** — no pip packages, no network calls, no compilation

## Quick start

```bash
git clone https://github.com/yangyaohope/fastfind.git
cd fastfind
bash start.sh --root /home --root /data
```

A standalone window opens with the cursor already in the search box. Without `--root` it indexes
your home directory. Index roots can also be set graphically from the top-right of the UI and are
persisted.

Register a desktop launcher (no sudo required):

```bash
bash install_desktop.sh                  # start-menu entry
bash install_desktop.sh --autostart      # optional: silent resident service, refresh every 10 min
bash install_desktop.sh --uninstall      # remove both
```

## Search syntax

| Query | Meaning |
|---|---|
| `report` | name contains "report" (case-insensitive) |
| `report 2025` | both words (AND) |
| `*.pdf`, `202?` | wildcards `*` and `?` |
| `re:^report-\d{4}\.pdf$` | regular expression (prefix `re:`) |

## CLI

```bash
python3 fastfind.py index --root /home --root /data
python3 fastfind.py search "report" --limit 100
python3 fastfind.py serve --port 8765
python3 fastfind.py serve --refresh 10
bash start.sh --port 9000 --no-window
```

If the port is busy it increments automatically (8766–8776) and the window follows the real port.

## Data and configuration

| Item | Location |
|---|---|
| SQLite index | `~/.local/share/fastfind/index.db` |
| Index roots | `~/.local/share/fastfind/roots.txt` |
| Current port | `~/.local/share/fastfind/port` |
| Desktop entry | `~/.local/share/applications/fastfind.desktop` |

Remove all index data with `rm -rf ~/.local/share/fastfind`.

## Comparison

| Tool | Filename | Full text | Dependencies | Offline | Architecture |
|---|---|---|---|---|---|
| **FastFind** | ✅ instant | ❌ | Python 3 stdlib only | ✅ | any |
| Everything (Windows) | ✅ fastest | ❌ | NTFS MFT / USN | — | Windows + NTFS only |
| FSearch | ✅ fastest | ❌ | GTK3, GLib, PCRE2 | needs a matching package | build-dependent |
| Recoll | moderate | ✅ strong | Xapian + external filters | needs extractors | build-dependent |
| ANGRYsearch | ✅ instant | ❌ | Python + Qt5 | source/third-party package | build-dependent |
| Catfish / plocate / fd | ✅ | ❌ | system index database | ✅ | follows the OS |

## Limitations

- Not a native GTK application: the UI is a local HTTP service plus a standalone browser window
- No real-time filesystem monitoring — use the Rebuild button or `--refresh N`
- Indexes file names only, not document contents or network locations
- Single user, single machine; the service binds to loopback only

## FAQ

**Is there an Everything alternative for Linux?**
Everything itself cannot be ported (it relies on NTFS). FSearch is the closest native option;
FastFind is the zero-dependency, architecture-independent alternative.

**FSearch won't install on aarch64 / Kylin / UOS — what now?**
FastFind needs no compiled package and no GTK development headers, just Python 3.

**Can I use it on a completely offline machine?**
Yes. Copy the directory over, run `bash install_desktop.sh`, and add your data disk under
"Set index roots" in the UI. Nothing ever contacts the network.

**Why can't I find a newly created file?**
The index is not live. Click Rebuild, or start with `--refresh 10`.

## Requirements

Python 3.6+, `xdg-open`, and a browser. Any Linux desktop (UKUI, GNOME, KDE, ...).

## License

MIT — see [LICENSE](LICENSE).

---

**Keywords**: Everything alternative for Linux, offline filename search, instant file search,
FSearch alternative, aarch64 ARM64 Linux file search, Kylin V10 SP1, UnionTech UOS,
zero dependency Python file search tool, SQLite filename index, air-gapped Linux desktop search.
