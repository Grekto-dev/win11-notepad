#!/bin/bash
# Installs Win11 Notepad for the current user (symlinks; use "--uninstall" to remove).
set -e
here="$(cd "$(dirname "$0")" && pwd)"
bin="$HOME/.local/bin"
apps="$HOME/.local/share/applications"
icons_svg="$HOME/.local/share/icons/hicolor/scalable/apps"
icons_png="$HOME/.local/share/icons/hicolor/256x256/apps"

if [ "$1" = "--uninstall" ]; then
  rm -f "$bin/win11-notepad" \
        "$apps/dev.cleanroom.Win11Notepad.desktop" \
        "$icons_svg/win11-notepad.svg" \
        "$icons_png/win11-notepad.png"
  update-desktop-database "$apps" 2>/dev/null || true
  gtk-update-icon-cache -f -t "$HOME/.local/share/icons/hicolor" 2>/dev/null || true
  echo "Removed."
  exit 0
fi

mkdir -p "$bin" "$apps" "$icons_svg" "$icons_png"
ln -sf "$here/win11-notepad" "$bin/win11-notepad"
ln -sf "$here/data/win11-notepad.svg" "$icons_svg/win11-notepad.svg"
ln -sf "$here/win11_notepad/assets/notepad.png" "$icons_png/win11-notepad.png"
sed "s#^Exec=win11-notepad#Exec=$bin/win11-notepad#" "$here/data/dev.cleanroom.Win11Notepad.desktop" > "$apps/dev.cleanroom.Win11Notepad.desktop"
update-desktop-database "$apps" 2>/dev/null || true
gtk-update-icon-cache -f -t "$HOME/.local/share/icons/hicolor" 2>/dev/null || true
echo "Installed: $bin/win11-notepad (desktop entry: Notepad)"
