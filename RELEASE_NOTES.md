## Win11 Notepad for Linux 1.0.3

### Improvements & Fixes
- Clip the entire Win11 custom window frame (including title bar, status bar, editor area, hover highlights, and dialog smoke overlays) to 8 px antialiased rounded corners when not maximized (`0 px` when maximized or using the system title bar), with a crisp 1 px concentric outer border.
- Enforce single-window automatic session restore semantics:
  - Closing the sole open window with unsaved/open tabs silently saves and restores all of them on next launch.
  - Opening a new autonomous window (via `Ctrl+Shift+N`, **File → New window**, or launching `win11-notepad` again via single-instance coordination) always starts clean with a single empty tab instead of duplicating restored tabs.
  - When multiple windows are open, closing any non-final window prompts to save modified documents as usual and does not schedule them for restoration; the last remaining window automatically resumes session auto-restore behavior.
