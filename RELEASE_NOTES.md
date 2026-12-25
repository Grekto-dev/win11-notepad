## Win11 Notepad for Linux 1.1.0

### Window
- Resizing works from every edge and corner. Only the left edge responded before.
- The window can be narrowed to 420 px. The hidden Settings page used to hold it at about 855 px.

### Your text
- Open tabs are autosaved while you type and come back after a crash, power cut or logout, in either startup mode.
- Opening a file from the file manager no longer discards the unsaved tabs of the previous session.
- Unsaved Markdown keeps its headings, bold, italic and links between sessions.
- Saving replaces the file in one step, so an interruption cannot leave it cut in half. Symlinks, hard links and permissions are kept.
- The app warns before saving characters that ANSI cannot store, and offers UTF-8.
- The app notices when another program changes or deletes an open file, and asks before overwriting those changes.
- Files containing NUL bytes are no longer cut at the first one.
- Opening and saving Markdown no longer drops the final line break or lines such as `~~~~`, nor rewrites `*` bullets. Links inserted from the toolbar keep their address.

### Fixes
- Undoing back to the saved text clears the unsaved mark. Formatting changes now set it.
- Undo restores the formatting of deleted text, and Replace all is undone in one step without losing formatting.
- Replace no longer hits the wrong text after editing or switching tabs.
- Opening a file that is already open goes to its tab instead of creating a second copy.
- Typing in large files no longer copies the whole text on every key.
