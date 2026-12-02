## Win11 Notepad for Linux 1.0.1

### Fixes
- Advertise `_WIN11_MAX_BUTTON` (`CARDINAL[4]`) on X11 when using the custom Win11 CSD frame so external Cinnamon/X11 CSD button overlays (such as `win11-snapd`) do not draw a second set of caption buttons on top of the title bar and instead integrate cleanly with the native Maximize button.
- Clear `_WIN11_MAX_BUTTON` when switching to **Use system title bar**.
