#!/bin/bash
# Builds dist/win11-notepad_<version>_all.deb (Debian / Ubuntu / Linux Mint).
set -e
here="$(cd "$(dirname "$0")/.." && pwd)"
cd "$here"

PKG="win11-notepad"
VERSION="$(python3 -c 'import re; print(re.search(r"__version__\s*=\s*\"([^\"]+)\"", open("win11_notepad/__init__.py").read()).group(1))')"
ROOT="$here/build/deb-root"
rm -rf "$ROOT"
DEB="dist/${PKG}_${VERSION}_all.deb"

install -d "$ROOT/DEBIAN" \
  "$ROOT/usr/lib/$PKG/bin" \
  "$ROOT/usr/lib/$PKG/data" \
  "$ROOT/usr/bin" \
  "$ROOT/usr/share/applications" \
  "$ROOT/usr/share/icons/hicolor/scalable/apps" \
  "$ROOT/usr/share/icons/hicolor/256x256/apps" \
  "$ROOT/usr/share/doc/$PKG"

cp -r win11_notepad "$ROOT/usr/lib/$PKG/win11_notepad"
find "$ROOT/usr/lib/$PKG" -name '__pycache__' -type d -prune -exec rm -rf {} +
install -m 0755 win11-notepad "$ROOT/usr/lib/$PKG/bin/win11-notepad"
install -m 0644 data/win11-notepad.svg "$ROOT/usr/lib/$PKG/data/win11-notepad.svg"
ln -s "../lib/$PKG/bin/win11-notepad" "$ROOT/usr/bin/win11-notepad"

install -m 0644 data/win11-notepad.svg "$ROOT/usr/share/icons/hicolor/scalable/apps/win11-notepad.svg"
install -m 0644 win11_notepad/assets/notepad.png "$ROOT/usr/share/icons/hicolor/256x256/apps/win11-notepad.png"
install -m 0644 data/dev.cleanroom.Win11Notepad.desktop "$ROOT/usr/share/applications/dev.cleanroom.Win11Notepad.desktop"
install -m 0644 README.md SPEC.md LICENSE "$ROOT/usr/share/doc/$PKG/"

cat > "$ROOT/usr/share/doc/$PKG/copyright" <<'CPR'
Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/
Upstream-Name: Win11 Notepad for Linux
Source: https://github.com/Grekto-dev/win11-notepad

Files: *
Copyright: 2026 Grekto-dev
License: Apache-2.0

License: Apache-2.0
 Licensed under the Apache License, Version 2.0 (the "License"); you may not use
 this software except in compliance with the License. You may obtain a copy of
 the License at http://www.apache.org/licenses/LICENSE-2.0
 .
 On Debian systems, the complete text of the Apache License, Version 2.0 can be
 found in "/usr/share/common-licenses/Apache-2.0".
CPR

SIZE="$(du -sk "$ROOT/usr" | cut -f1)"
cat > "$ROOT/DEBIAN/control" <<CTL
Package: $PKG
Version: $VERSION
Section: editors
Priority: optional
Architecture: all
Depends: python3 (>= 3.10), python3-gi, python3-gi-cairo, python3-cairo, gir1.2-gtk-3.0, gir1.2-gdkpixbuf-2.0, gir1.2-pango-1.0, librsvg2-common
Installed-Size: $SIZE
Maintainer: Grekto-dev <176182924+Grekto-dev@users.noreply.github.com>
Homepage: https://github.com/Grekto-dev/win11-notepad
Description: Windows 11-inspired clean-room text and Markdown editor for Linux
 Win11 Notepad is an independent, clean-room re-creation of the Windows 11
 Notepad app for Linux (GTK 3 + Cairo + Pango), featuring a tabbed Fluent
 interface, Markdown formatting and syntax modes, floating Find & Replace,
 encoding/EOL conversion, printing, Light/Dark/System themes, and immediate
 English / Portuguese (Brazil) language switching.
CTL

cat > "$ROOT/DEBIAN/postinst" <<'PST'
#!/bin/sh
set -e
if [ "$1" = "configure" ]; then
  command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database -q /usr/share/applications || true
  command -v gtk-update-icon-cache >/dev/null 2>&1 && gtk-update-icon-cache -q -f -t /usr/share/icons/hicolor || true
  command -v python3 >/dev/null 2>&1 && python3 -m compileall -q /usr/lib/win11-notepad/win11_notepad >/dev/null 2>&1 || true
fi
exit 0
PST
cat > "$ROOT/DEBIAN/postrm" <<'PRM'
#!/bin/sh
set -e
case "$1" in
  remove|purge)
    command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database -q /usr/share/applications || true
    command -v gtk-update-icon-cache >/dev/null 2>&1 && gtk-update-icon-cache -q -f -t /usr/share/icons/hicolor || true
    rm -rf /usr/lib/win11-notepad 2>/dev/null || true ;;
esac
exit 0
PRM
chmod 0755 "$ROOT/DEBIAN/postinst" "$ROOT/DEBIAN/postrm"

find "$ROOT" -type d -exec chmod 0755 {} +
find "$ROOT/usr" -type f ! -perm -u+x -exec chmod 0644 {} +
mkdir -p dist
fakeroot dpkg-deb --root-owner-group -Zxz --build "$ROOT" "$DEB" >/dev/null
sha256sum "$DEB" | sed "s#dist/##" > "$DEB.sha256"
rm -rf "$here/build"
echo "Built $DEB"
dpkg-deb --info "$DEB" | sed -n '1,16p'
