# Win11 Notepad for Linux

An independent, clean-room re-creation of the **Windows 11 Notepad** (`11.2609`) app for Linux, built with **Python 3 + GTK 3 + Cairo + Pango** (developed and tested on Linux Mint / Cinnamon). Its layout, colors, icons, timings, animations, menus, and behaviours were measured directly from Windows 11; **no Microsoft code or proprietary binaries are used** — all code and vector icons are original.

License: [Apache-2.0](LICENSE).

## Features

- **Windows 11 Fluent Chrome** — borderless CSD window (`1140×585` default) with 8 px rounded corners, 8-edge resize, drag-to-move title bar, and `46×29 px` caption buttons (`#c42b1c` red Close hover), plus an optional **"Use system title bar"** checkbox in Settings.
- **Tab Strip & Session Restore** — 41 px title/tab bar (32 px when maximized) with seamless active tab join, live first-line preview for untitled tabs, modified dot (`•` turning into `×` on hover), drag-to-reorder, middle-click close, tab context menu, smooth tab-close collapse animation (`110 ms`), and persistent session restore.
- **Your Text Is Safe** — open tabs are autosaved and come back after a crash, power cut or logout; files are replaced atomically; the app asks before overwriting changes made by another program or saving characters ANSI cannot store; opening and saving a file leaves its bytes unchanged, Markdown included, unless it mixes line-ending styles.
- **Menus & Flyouts** — `File`, `Edit`, `View` menus and submenus with `150 ms` vertical reveal animation, automatic hover-switching across open menubar dropdowns, outside-click dismissal, and full keyboard shortcuts (`Ctrl+N/W/O/S/Shift+S/Alt+S/P/Z/Y/F/H/G/E/A`, `F3`, `Shift+F3`, `F5`, `Ctrl++/-/0`).
- **Markdown & Formatting Toolbar** — `Headings` (`H1`–`H6`, `Body`), `Lists`, `Bold`, `Italic`, `Strikethrough`, `Link`, `Table` (interactive `5×5` grid picker + column/row dialog), `Clear formatting`, and live toggling between **Formatted** and **Markdown syntax** views.
- **Floating Find & Replace** — centered overlay card (`167 ms` entrance, `120 ms` Replace row reveal) with live match count, highlighting, `Match case`, `Whole word`, and `Wrap around`.
- **Animated Overlay Scrollbar** — `2 px` idle pill thumb expanding smoothly (`170 ms`) to a `12 px` track with `▲`/`▼` stepper arrows on hover.
- **Encodings & Line Endings** — open/save/convert `UTF-8`, `UTF-8 with BOM`, `UTF-16 LE`, `UTF-16 BE`, `ANSI`, and `Windows (CRLF)` / `Unix (LF)` / `Macintosh (CR)`.
- **In-Window Settings** — **App theme** (`Light`, `Dark`, `Use system setting`), **Display language** (`English` default and `Português (Brasil)`, applied immediately), **Use system title bar**, **Font** family/style/size with live preview, **Word wrap**, **Formatting**, **Recent files**, and **Status bar** toggles.
- **Dialogs & Printing** — Fluent `ContentDialog` overlays with full-window smoke dim (`Save / Don't save / Cancel`, `Go to line`, `Link`, `Insert table`), plus `Page setup` with live preview and native printing.

## Install

### From the `.deb` (Debian, Ubuntu, Linux Mint)

Download `win11-notepad_<version>_all.deb` from the [Releases](../../releases) page, then:

```bash
sudo apt install ./win11-notepad_1.2.0_all.deb
```

### Local User Install (from source)

```bash
git clone https://github.com/Grekto-dev/win11-notepad.git
cd win11-notepad
./install.sh
```

To uninstall:

```bash
./install.sh --uninstall
```

### Run directly

```bash
./win11-notepad [file ...]
```

## Build `.deb` Package

```bash
./scripts/build-deb.sh
```

Produces `dist/win11-notepad_<version>_all.deb` and its `.sha256` checksum.

## Tests

```bash
xvfb-run -a python3 -m unittest -v tests/test_notepad.py tests/test_data_safety.py tests/test_resize.py tests/test_look.py
```

## Documentation

- [SPEC.md](SPEC.md) — measured Windows 11 Notepad geometry, color palettes, menus, and animation timings.
