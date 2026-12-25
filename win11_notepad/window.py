"""Main Windows 11 Notepad Window: rounded CSD frame, tabs, menus, editor, overlays, printing."""
import cairo
import ctypes
import datetime
import os
import urllib.parse
import webbrowser
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Pango

_X11_LIB = None
_X11_DPY = None


def _get_x11():
    global _X11_LIB
    if _X11_LIB is False:
        return None
    if _X11_LIB is None:
        try:
            lib = ctypes.cdll.LoadLibrary("libX11.so.6")
            lib.XOpenDisplay.restype = ctypes.c_void_p
            lib.XInternAtom.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int]
            lib.XInternAtom.restype = ctypes.c_ulong
            lib.XChangeProperty.argtypes = [
                ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong,
                ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_int,
            ]
            lib.XDeleteProperty.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong]
            lib.XFlush.argtypes = [ctypes.c_void_p]
            _X11_LIB = lib
        except Exception:
            _X11_LIB = False
            return None
    return _X11_LIB


def _get_x11_display(x11):
    """One shared connection: opening it on every configure event made resizing lag."""
    global _X11_DPY
    if _X11_DPY is None:
        _X11_DPY = x11.XOpenDisplay(None)
    return _X11_DPY

from .theme import get_palette, build_css, set_cairo_color, rounded_rect, ease_out_cubic
from .document import (
    DocumentTab, encode_text, lost_characters, read_document, LINE_ENDINGS, ENCODINGS, get_encoding_label,
)
from .fileio import file_signature, write_file
from .i18n import tr
from . import markdown_engine as md
from . import icons
from .tabbar import Win11TabBar
from .menubar import Win11MenuBar
from .statusbar import Win11StatusBar
from .scrollbar import Win11ScrollOverlay
from .menus import Win11PopupMenu, MenuItemSpec
from .editor import EditorView, font_extra_leading
from .findbar import FindReplaceBar
from .resize import ResizeFrame
from .settings_view import SettingsView, normalize_style_key
from .dialogs import (
    SmokeDialogOverlay,
    PageSetupDialog,
    show_save_prompt,
    show_goto_dialog,
    show_link_dialog,
    show_table_dialog,
    show_info_dialog,
)


class NotepadWindow(Gtk.ApplicationWindow):
    def __init__(self, app, config, initial_tabs=None):
        super().__init__(application=app)
        self.app = app
        self.config = config
        self.lang = config.get("language", "en")
        self.use_system_title_bar = bool(config.get("use_system_title_bar", False))
        self.palette = get_palette(config.get("theme", "system"))

        self.set_title(tr(self.lang, "app_title"))
        self.set_icon_list(icons.make_app_icon_list())
        self.set_decorated(self.use_system_title_bar)
        self.set_app_paintable(True)
        vis = self.get_screen().get_rgba_visual()
        if vis:
            self.set_visual(vis)

        w = int(config.get("window_width", 1068))
        h = int(config.get("window_height", 611))
        self.set_default_size(w, h)
        self.set_size_request(420, 300)

        self.is_maximized_state = False
        self.in_settings = False
        self.tabs = []
        self.active_idx = 0
        self._css_provider = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_screen(
            self.get_screen(), self._css_provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )

        self._active_menu = None
        self._active_menu_id = None
        self._settings_anim_id = 0
        self._close_queue = []
        self._max_button_state = None
        self._external_check_id = 0
        self._file_monitor = None

        # Root overlay (hosts main chrome + full-window ContentDialog smoke overlay)
        self.root_overlay = Gtk.Overlay()
        self.root_overlay.get_style_context().add_class("np-root")
        self.frame = ResizeFrame(self.root_overlay, self._on_edge_press)
        self.add(self.frame)
        self._update_resize_frame()

        self.main_vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.root_overlay.add(self.main_vbox)

        # Title / Tab bar
        self.tabbar = Win11TabBar(self)
        self.main_vbox.pack_start(self.tabbar, False, False, 0)

        # Content stack: "editor" vs "settings"
        self.content_stack = Gtk.Stack()
        self.content_stack.set_transition_type(Gtk.StackTransitionType.NONE)
        self.content_stack.set_hhomogeneous(False)
        self.main_vbox.pack_start(self.content_stack, True, True, 0)

        # --- Editor Page ---
        self.editor_page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.content_stack.add_named(self.editor_page, "editor")

        self.menubar = Win11MenuBar(self)
        self.editor_page.pack_start(self.menubar, False, False, 0)

        self.editor_overlay = Gtk.Overlay()
        self.editor_page.pack_start(self.editor_overlay, True, True, 0)

        self.text_view = EditorView(lambda: self.palette)
        self.text_view.get_style_context().add_class("np-editor")
        self.text_view.set_left_margin(16)
        self.text_view.set_right_margin(16)
        self.text_view.set_top_margin(16)
        self.text_view.set_bottom_margin(14)
        self.text_view.connect("button-press-event", self._on_editor_button_press)
        self.text_view.connect("scroll-event", self._on_editor_scroll)
        self.text_view.connect("key-press-event", self._on_editor_key_press)

        self.scroll_container = Win11ScrollOverlay(self.text_view, lambda: self.palette)
        self.editor_overlay.add(self.scroll_container)

        self.findbar = FindReplaceBar(self)
        self.editor_overlay.add_overlay(self.findbar)

        self.statusbar = Win11StatusBar(self)
        self.editor_page.pack_end(self.statusbar, False, False, 0)

        # --- Settings Page ---
        self.settings_view = SettingsView(self)
        self.content_stack.add_named(self.settings_view, "settings")

        self.dialog_mgr = SmokeDialogOverlay(self)

        # Initialize tabs
        if initial_tabs:
            for t in initial_tabs:
                self._attach_tab(t)
        else:
            self._attach_tab(DocumentTab(word_wrap=self.config.get("word_wrap", True)))
        self.select_tab(0)

        # Events for CSD frame, focus, close
        self.connect("draw", self._on_draw_frame)
        self.connect_after("draw", self._on_draw_frame_after)
        self.connect("key-press-event", self._on_key_press)
        self.connect("window-state-event", self._on_win_state)
        self.connect("realize", lambda *_: self._sync_win11_max_button())
        self.connect("map-event", lambda *_: self._sync_win11_max_button())
        self.connect("configure-event", lambda *_: self._sync_win11_max_button())
        self.connect("notify::is-active", self._on_active_changed)
        self.connect("delete-event", self._on_delete_event)
        self.connect("destroy", self._on_destroy)

        self.apply_theme()
        self.show_all()
        self.update_statusbar_visibility()
        self.findbar.hide()
        if config.get("window_maximized", False):
            self.maximize()

    # ---------------- Theme, Language & Title Bar ----------------
    def apply_theme(self):
        self.palette = get_palette(self.config.get("theme", "system"))
        self._css_provider.load_from_data(build_css(self.palette))
        self.tabbar.queue_draw()
        self.menubar.queue_draw()
        self.statusbar.queue_draw()
        self.scroll_container._redraw()
        self.settings_view.refresh_theme()
        self.apply_editor_font_and_wrap()
        self.queue_draw()

    def set_language(self, lang: str):
        self.lang = lang
        self.config.set("language", lang)
        self.findbar.refresh_language()
        self.settings_view.refresh_language()
        self._update_window_title()
        self.tabbar.queue_draw()
        self.menubar.queue_draw()
        self.statusbar.queue_draw()

    def set_use_system_title_bar(self, enabled: bool):
        enabled = bool(enabled)
        self.use_system_title_bar = enabled
        self.config.set("use_system_title_bar", enabled)
        if self.get_mapped():
            x, y = self.get_position()
            w, h = self.get_size()
            self.hide()
            self.set_decorated(enabled)
            self.move(x, y)
            self.resize(w, h)
            self.show()
            self.present()
        else:
            self.set_decorated(enabled)
        self._sync_win11_max_button()
        self._update_resize_frame()
        self.tabbar.queue_draw()
        self.queue_draw()

    def _sync_win11_max_button(self):
        """Advertise _WIN11_MAX_BUTTON on X11 when using Win11 CSD so WMs/daemons do not overlay duplicate buttons."""
        gw = self.get_window()
        if not gw or not hasattr(gw, "get_xid"):
            return
        x11 = _get_x11()
        if not x11:
            return
        try:
            xid = gw.get_xid()
            w = max(200, self.get_allocated_width())
            state = (xid, w, self.use_system_title_bar)
            dpy = _get_x11_display(x11)
            if not dpy or state == self._max_button_state:
                return
            prop = x11.XInternAtom(dpy, b"_WIN11_MAX_BUTTON", False)
            if self.use_system_title_bar:
                x11.XDeleteProperty(dpy, xid, prop)
            else:
                card = x11.XInternAtom(dpy, b"CARDINAL", False)
                vals = (ctypes.c_long * 4)(w - Win11TabBar.CAPTION_W * 2, 0, Win11TabBar.CAPTION_W, Win11TabBar.CAPTION_H)
                x11.XChangeProperty(dpy, xid, prop, card, 32, 0, vals, 4)
            x11.XFlush(dpy)
            self._max_button_state = state
        except Exception:
            pass

    def apply_editor_font_and_wrap(self):
        doc = self.current_doc()
        if not doc:
            return
        fam = self.config.get("font_family", "Consolas")
        st_key = normalize_style_key(self.config.get("font_style", "regular"))
        base_sz = int(self.config.get("font_size", 11))
        scaled_sz = max(4.0, base_sz * (doc.zoom / 100.0))
        fd = Pango.FontDescription(fam)
        fd.set_size(int(scaled_sz * Pango.SCALE))
        if st_key in ("bold", "bold_italic"):
            fd.set_weight(Pango.Weight.BOLD)
        if st_key in ("italic", "bold_italic"):
            fd.set_style(Pango.Style.ITALIC)
        self.text_view.override_font(fd)
        context = self.text_view.get_pango_context()
        extra = font_extra_leading(context.get_metrics(fd, None))
        self.text_view.set_pixels_above_lines(extra)
        self.text_view.set_pixels_inside_wrap(extra)
        doc.style_tags(self.palette, fd, context, self.text_view.get_left_margin())
        self.text_view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR if doc.word_wrap else Gtk.WrapMode.NONE)
        self.statusbar.queue_draw()
        self.menubar.queue_draw()

    def update_statusbar_visibility(self):
        vis = self.config.get("status_bar_visible", True)
        self.statusbar.set_visible(vis)

    # ---------------- CSD Frame & Edge Resize ----------------
    def _on_edge_press(self, edge, event):
        self.begin_resize_drag(edge, event.button, int(event.x_root), int(event.y_root), event.time)

    def _update_resize_frame(self):
        self.frame.set_enabled(not (self.is_maximized_state or self.use_system_title_bar))

    def begin_move_drag(self, event):
        super().begin_move_drag(event.button, int(event.x_root), int(event.y_root), event.time)

    def toggle_maximize(self):
        if self.is_maximized_state:
            self.unmaximize()
        else:
            self.maximize()

    def _on_win_state(self, w, event):
        self.is_maximized_state = bool(event.new_window_state & Gdk.WindowState.MAXIMIZED)
        if self.config.get("window_maximized") != self.is_maximized_state:
            self.config.set("window_maximized", self.is_maximized_state)
        self.tabbar.set_compact(self.is_maximized_state and not self.use_system_title_bar)
        self._update_resize_frame()
        self.tabbar.queue_draw()
        self.queue_draw()
        return False

    def _on_draw_frame(self, w, cr):
        aw, ah = w.get_allocated_width(), w.get_allocated_height()
        p = self.palette
        r = 0.0 if (self.is_maximized_state or self.use_system_title_bar) else 8.0

        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)

        set_cairo_color(cr, p["win_bg"])
        rounded_rect(cr, 0, 0, aw, ah, r)
        cr.fill()
        return False

    def _on_draw_frame_after(self, w, cr):
        if self.is_maximized_state or self.use_system_title_bar:
            return False
        aw, ah = w.get_allocated_width(), w.get_allocated_height()
        r = 8.0
        p = self.palette

        # Mask child surfaces (tabbar, statusbar, editor, hover highlights, overlays) to rounded frame
        cr.save()
        cr.set_operator(cairo.OPERATOR_DEST_IN)
        cr.set_source_rgba(0, 0, 0, 1)
        rounded_rect(cr, 0, 0, aw, ah, r)
        cr.fill()

        cr.set_operator(cairo.OPERATOR_OVER)
        set_cairo_color(cr, p["win_border"] if self.looks_active else p["win_border_inactive"])
        rounded_rect(cr, 0.5, 0.5, aw - 1.0, ah - 1.0, r - 0.5)
        cr.set_line_width(1.0)
        cr.stroke()
        cr.restore()
        return False

    # ---------------- Tabs & Document Management ----------------
    def current_doc(self) -> DocumentTab:
        if 0 <= self.active_idx < len(self.tabs):
            return self.tabs[self.active_idx]
        return None

    def _attach_tab(self, doc: DocumentTab):
        doc.on_changed = self._on_doc_changed
        doc.buf.connect("mark-set", self._on_cursor_moved, doc)
        self.tabs.append(doc)
        self._session_changed()

    def _on_doc_changed(self, doc: DocumentTab):
        self.tabbar.queue_draw()
        if doc is self.current_doc():
            self.statusbar.queue_draw()
            self._update_window_title()
        self._session_changed()

    def _session_changed(self):
        """Something worth keeping changed: have the app store the open tabs soon."""
        if self.app:
            self.app.schedule_session_save()

    def _on_cursor_moved(self, buf, loc, mark, doc: DocumentTab):
        if doc is self.current_doc() and mark == buf.get_insert():
            self.statusbar.queue_draw()
            self.menubar.queue_draw()

    def _update_window_title(self):
        doc = self.current_doc()
        if doc:
            self.set_title(f"{doc.get_display_title(self.lang)} - {tr(self.lang, 'app_title')}")

    def select_tab(self, idx: int):
        if not (0 <= idx < len(self.tabs)):
            return
        self.active_idx = idx
        doc = self.tabs[idx]
        self.text_view.set_buffer(doc.buf)
        self.apply_editor_font_and_wrap()
        self._update_window_title()
        self.tabbar.queue_draw()
        self.menubar.queue_draw()
        self.statusbar.queue_draw()
        self._watch_file(doc)
        self._session_changed()
        if not self.in_settings:
            self.text_view.grab_focus()

    def reorder_tab(self, src: int, dst: int):
        if src == dst or not (0 <= src < len(self.tabs)) or not (0 <= dst < len(self.tabs)):
            return
        tab = self.tabs.pop(src)
        self.tabs.insert(dst, tab)
        if self.active_idx == src:
            self.active_idx = dst
        elif src < self.active_idx <= dst:
            self.active_idx -= 1
        elif dst <= self.active_idx < src:
            self.active_idx += 1
        self.tabbar.queue_draw()
        self._session_changed()

    def new_tab(self, mode: str = "plain"):
        t = DocumentTab(mode=mode, word_wrap=self.config.get("word_wrap", True))
        self._attach_tab(t)
        self.select_tab(len(self.tabs) - 1)

    def close_tab(self, idx: int, on_done=None):
        if not (0 <= idx < len(self.tabs)):
            if on_done: on_done(True)
            return
        doc = self.tabs[idx]
        if doc.modified:
            self.select_tab(idx)
            def _after(choice):
                if choice == "cancel":
                    if on_done: on_done(False)
                    return
                if choice == "save":
                    if not self.save_doc(doc):
                        if on_done: on_done(False)
                        return
                self._animate_close_tab(idx, on_done)
            show_save_prompt(self.dialog_mgr, self.root_overlay, self.palette, doc.get_prompt_filename(self.lang), _after, lang=self.lang)
        else:
            self._animate_close_tab(idx, on_done)

    def _animate_close_tab(self, idx: int, on_done=None):
        if not (0 <= idx < len(self.tabs)):
            if on_done: on_done(True)
            return
        if len(self.tabs) == 1:
            # Closing last tab opens a clean empty tab or closes? In Win11 Notepad, closing last tab closes window!
            self._remove_tab_now(idx)
            if on_done: on_done(True)
            return

        doc = self.tabs[idx]
        if doc.closing:
            return
        doc.closing = True
        start_ms = GLib.get_monotonic_time() // 1000

        def _tick():
            now = GLib.get_monotonic_time() // 1000
            p = min(1.0, (now - start_ms) / 110.0)
            doc.anim_width_scale = max(0.0, 1.0 - ease_out_cubic(p))
            self.tabbar.queue_draw()
            if p >= 1.0:
                if doc in self.tabs:
                    self._remove_tab_now(self.tabs.index(doc))
                if on_done: on_done(True)
                return False
            return True

        GLib.timeout_add(16, _tick)

    def _remove_tab_now(self, idx: int):
        self.tabs.pop(idx).on_changed = None
        self._session_changed()
        if not self.tabs:
            self.destroy()
            return
        new_idx = min(idx, len(self.tabs) - 1)
        self.select_tab(new_idx)

    def close_other_tabs(self, keep_idx: int):
        others = [t for i, t in enumerate(self.tabs) if i != keep_idx]
        self._close_batch(others)

    def close_right_tabs(self, from_idx: int):
        rights = list(self.tabs[from_idx + 1:])
        self._close_batch(rights)

    def _close_batch(self, targets: list):
        if not targets:
            return
        doc = targets.pop(0)
        if doc not in self.tabs:
            self._close_batch(targets)
            return
        idx = self.tabs.index(doc)
        self.close_tab(idx, on_done=lambda ok: self._close_batch(targets) if ok else None)

    # ---------------- Settings Navigation (200ms drill-in) ----------------
    def open_settings(self):
        if self.in_settings:
            return
        self.in_settings = True
        self.settings_view.refresh_theme()
        self.content_stack.set_visible_child_name("settings")
        self.tabbar.queue_draw()
        self._animate_stack_child(self.settings_view)

    def close_settings(self):
        if not self.in_settings:
            return
        self.in_settings = False
        self.content_stack.set_visible_child_name("editor")
        self.tabbar.queue_draw()
        self._animate_stack_child(self.editor_page)
        self.text_view.grab_focus()

    def _animate_stack_child(self, widget: Gtk.Widget):
        if self._settings_anim_id:
            GLib.source_remove(self._settings_anim_id)
        start_ms = GLib.get_monotonic_time() // 1000
        widget.set_opacity(0.0)

        def _tick():
            now = GLib.get_monotonic_time() // 1000
            p = min(1.0, (now - start_ms) / 180.0)
            widget.set_opacity(ease_out_cubic(p))
            if p >= 1.0:
                self._settings_anim_id = 0
                return False
            return True

        self._settings_anim_id = GLib.timeout_add(16, _tick)

    # ---------------- File Operations ----------------
    def open_file_dialog(self):
        lang = self.lang
        dlg = Gtk.FileChooserDialog(
            title=tr(lang, "open"),
            transient_for=self,
            action=Gtk.FileChooserAction.OPEN,
        )
        dlg.add_buttons(tr(lang, "cancel"), Gtk.ResponseType.CANCEL, tr(lang, "open"), Gtk.ResponseType.OK)
        f_txt = Gtk.FileFilter(); f_txt.set_name(tr(lang, "filter_txt")); f_txt.add_pattern("*.txt"); f_txt.add_pattern("*.md")
        f_all = Gtk.FileFilter(); f_all.set_name(tr(lang, "filter_all")); f_all.add_pattern("*")
        dlg.add_filter(f_txt); dlg.add_filter(f_all)
        res = dlg.run()
        path = dlg.get_filename()
        dlg.destroy()
        if res == Gtk.ResponseType.OK and path:
            self.open_path(path)

    def _error(self, key: str, err):
        show_info_dialog(self.dialog_mgr, self.root_overlay, self.palette, tr(self.lang, "app_title"), tr(self.lang, key, err=err), lang=self.lang)

    def _find_open_tab(self, path: str):
        """Return (window, index) of the tab that already shows this file."""
        real = os.path.realpath(path)
        for win in (self.app.notepad_windows if self.app else [self]):
            for i, t in enumerate(win.tabs):
                if t.file_path and os.path.realpath(t.file_path) == real:
                    return win, i
        return None, -1

    def open_path(self, path: str):
        """Open a file and return the window that shows it."""
        path = os.path.abspath(path)
        # Two tabs editing the same file would overwrite each other
        win, idx = self._find_open_tab(path)
        if win:
            win.close_settings()
            win.select_tab(idx)
            win.queue_external_check()
            self.config.add_recent_file(path)
            return win
        try:
            text, enc, eol, sig = read_document(path)
        except Exception as e:
            self._error("open_err", e)
            return self

        is_md = path.lower().endswith((".md", ".markdown"))
        cur = self.current_doc()
        # Reuse single empty unmodified tab, else open new tab
        reuse = (cur is not None and cur.file_path is None and not cur.modified and not cur.get_text())
        tab = cur if reuse else DocumentTab(word_wrap=self.config.get("word_wrap", True))
        tab.file_path = path
        tab.encoding = enc
        tab.line_ending = eol
        tab.load_source(text, "markdown_formatted" if is_md else "plain", strict=True)
        tab.mark_saved(path, sig)
        self.config.add_recent_file(path)

        # If open_files_mode == new_window and current window already has content
        if not reuse and self.app and self.config.get("open_files_mode", "new_tab") == "new_window":
            return self.app.open_new_window([tab])
        if not reuse:
            self._attach_tab(tab)
            self.select_tab(len(self.tabs) - 1)
        else:
            self.select_tab(self.active_idx)
        return self

    # ---------------- Changes made by other programs ----------------
    @property
    def looks_active(self) -> bool:
        """The window keeps its active look while one of its menus holds the focus."""
        return self.is_active() or self._active_menu is not None

    def _on_active_changed(self, *_):
        for bar in (self.tabbar, self.menubar, self.statusbar):
            bar.queue_draw()
        self.queue_draw()
        self.queue_external_check()

    def _watch_file(self, doc: DocumentTab):
        if self._file_monitor:
            self._file_monitor.cancel()
            self._file_monitor = None
        if doc.file_path:
            try:
                self._file_monitor = Gio.File.new_for_path(doc.file_path).monitor_file(Gio.FileMonitorFlags.NONE, None)
                self._file_monitor.connect("changed", lambda *_: self.queue_external_check())
            except GLib.Error:
                pass   # no notification on this file system: focus changes still trigger a check
            self.queue_external_check()

    def queue_external_check(self):
        """Look at the current file again shortly, merging bursts of notifications."""
        if self._external_check_id:
            GLib.source_remove(self._external_check_id)
        self._external_check_id = GLib.timeout_add(250, self._run_external_check)

    def _run_external_check(self):
        self._external_check_id = 0
        if self.is_active() and not self.dialog_mgr.is_open():
            self.check_external_change(self.current_doc())
        return False

    def check_external_change(self, doc: DocumentTab):
        if not doc or not doc.file_path:
            return
        sig = file_signature(doc.file_path)
        if sig == doc.disk_sig:
            return
        if sig is None:
            # Deleted or moved: this tab now holds the only copy
            doc.forget_saved_state()
            self._on_doc_changed(doc)
            return
        try:
            text, enc, eol, sig = read_document(doc.file_path)
        except OSError:
            return
        if text in (doc.saved_source, doc.source_text()):
            doc.set_saved_state(text, enc, eol, sig)
            self._on_doc_changed(doc)
            return
        name = os.path.basename(doc.file_path)
        lang = self.lang
        choice = self.dialog_mgr.ask(
            self.root_overlay, self.palette, tr(lang, "changed_title"),
            tr(lang, "changed_body_dirty" if doc.modified else "changed_body", filename=name),
            [("reload", tr(lang, "reload")), ("cancel", tr(lang, "keep_mine"))],
        )
        if doc not in self.tabs:
            return
        if choice == "reload":
            line = doc.get_cursor_line_col()[0] - 1
            mode = doc.mode
            doc.encoding, doc.line_ending = enc, eol
            doc.load_source(text, mode, strict=True)
            doc.mark_saved(doc.file_path, sig)
            doc.buf.place_cursor(doc.buf.get_iter_at_line(min(line, doc.buf.get_line_count() - 1)))
            if doc is self.current_doc():
                self.text_view.scroll_to_mark(doc.buf.get_insert(), 0.1, False, 0.0, 0.0)
        else:
            doc.forget_saved_state(sig)
        self._on_doc_changed(doc)
        self.text_view.grab_focus()

    def _confirm_overwrite(self, doc: DocumentTab) -> bool:
        """Before saving over the tab's own file, make sure nobody changed it meanwhile."""
        sig = file_signature(doc.file_path)
        if sig is None or sig == doc.disk_sig:
            return True
        try:
            on_disk = read_document(doc.file_path)[0]
        except OSError:
            return True
        if on_disk in (doc.saved_source, doc.source_text()):
            return True
        lang = self.lang
        return self.dialog_mgr.ask(
            self.root_overlay, self.palette, tr(lang, "changed_title"),
            tr(lang, "overwrite_body", filename=os.path.basename(doc.file_path)),
            [("overwrite", tr(lang, "overwrite")), ("cancel", tr(lang, "cancel"))],
        ) == "overwrite"

    def save_doc(self, doc: DocumentTab = None, save_as: bool = False) -> bool:
        doc = doc or self.current_doc()
        if not doc:
            return False
        path = doc.file_path
        enc_choice, eol_choice = doc.encoding, doc.line_ending
        if save_as or not path:
            lang = self.lang
            dlg = Gtk.FileChooserDialog(
                title=tr(lang, "save_as"),
                transient_for=self,
                action=Gtk.FileChooserAction.SAVE,
            )
            dlg.set_do_overwrite_confirmation(True)
            dlg.add_buttons(tr(lang, "cancel"), Gtk.ResponseType.CANCEL, tr(lang, "save"), Gtk.ResponseType.OK)
            dlg.set_current_name(doc.get_prompt_filename(lang))

            # Extra Encoding & EOL selectors inside Save As dialog
            extra = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            extra.pack_start(Gtk.Label(label=tr(lang, "encoding_lbl")), False, False, 0)
            cb_enc = Gtk.ComboBoxText()
            for idx, (ename, _, _) in enumerate(ENCODINGS):
                cb_enc.append_text(get_encoding_label(ename, lang))
                if ename == doc.encoding:
                    cb_enc.set_active(idx)
            extra.pack_start(cb_enc, False, False, 0)

            extra.pack_start(Gtk.Label(label=tr(lang, "eol_lbl")), False, False, 0)
            cb_eol = Gtk.ComboBoxText()
            eol_keys = list(LINE_ENDINGS.keys())
            for idx, k in enumerate(eol_keys):
                cb_eol.append_text(LINE_ENDINGS[k][0])
                if k == doc.line_ending:
                    cb_eol.set_active(idx)
            extra.pack_start(cb_eol, False, False, 0)
            extra.show_all()
            dlg.set_extra_widget(extra)

            res = dlg.run()
            chosen = dlg.get_filename()
            enc_idx = cb_enc.get_active()
            enc_choice = ENCODINGS[enc_idx][0] if 0 <= enc_idx < len(ENCODINGS) else doc.encoding
            eol_choice = eol_keys[cb_eol.get_active()] if cb_eol.get_active() >= 0 else doc.line_ending
            dlg.destroy()
            if res != Gtk.ResponseType.OK or not chosen:
                return False
            path = chosen   # the file chooser already confirmed replacing it
        elif not self._confirm_overwrite(doc):
            return False

        text = doc.source_text()
        lost = lost_characters(text, enc_choice)
        if lost:
            lang = self.lang
            choice = self.dialog_mgr.ask(
                self.root_overlay, self.palette, tr(lang, "ansi_loss_title"),
                tr(lang, "ansi_loss_body", filename=os.path.basename(path), chars=" ".join(lost[:12]) + (" …" if len(lost) > 12 else "")),
                [("utf8", tr(lang, "save_as_utf8")), ("anyway", tr(lang, "save_anyway")), ("cancel", tr(lang, "cancel"))],
            )
            if choice == "cancel":
                return False
            if choice == "utf8":
                enc_choice = "UTF-8"
        try:
            write_file(path, encode_text(text, enc_choice, eol_choice), sync="later")
        except Exception as e:
            self._error("save_err", e)
            return False

        doc.encoding, doc.line_ending = enc_choice, eol_choice
        doc.mark_saved(path)
        self.config.add_recent_file(path)
        if doc is self.current_doc():
            self._watch_file(doc)
        self._session_changed()
        self.tabbar.queue_draw()
        self.statusbar.queue_draw()
        self._update_window_title()
        return True

    def save_all(self):
        for t in list(self.tabs):
            if t.modified or not t.file_path:
                self.save_doc(t)

    # ---------------- Printing & Page Setup ----------------
    def open_page_setup(self):
        dlg = PageSetupDialog(self, self.config.get("page_setup"), lang=self.lang)
        res = dlg.run()
        if res == Gtk.ResponseType.OK:
            self.config.set("page_setup", dlg.result())
        dlg.destroy()

    def print_current(self):
        doc = self.current_doc()
        if not doc:
            return
        ps_cfg = self.config.get("page_setup", {})
        op = Gtk.PrintOperation()
        ps = Gtk.PageSetup()
        ps.set_orientation(
            Gtk.PageOrientation.LANDSCAPE if ps_cfg.get("orientation") == "landscape" else Gtk.PageOrientation.PORTRAIT
        )
        ps.set_left_margin(float(ps_cfg.get("margin_left", 20)), Gtk.Unit.MM)
        ps.set_right_margin(float(ps_cfg.get("margin_right", 20)), Gtk.Unit.MM)
        ps.set_top_margin(float(ps_cfg.get("margin_top", 25)), Gtk.Unit.MM)
        ps.set_bottom_margin(float(ps_cfg.get("margin_bottom", 25)), Gtk.Unit.MM)
        op.set_default_page_setup(ps)

        lines = doc.get_text().splitlines() or [""]
        pages = []

        def _begin(operation, context):
            layout = context.create_pango_layout()
            fam = self.config.get("font_family", "Consolas")
            sz = int(self.config.get("font_size", 11))
            layout.set_font_description(Pango.FontDescription(f"{fam} {sz}"))
            layout.set_width(int(context.get_width() * Pango.SCALE))
            layout.set_text("\n".join(lines), -1)
            line_h = max(14, int(sz * 1.45))
            per_page = max(1, int((context.get_height() - 40) // line_h))
            nonlocal pages
            wrapped = [layout.get_line(i) for i in range(layout.get_line_count())]
            pages = [wrapped[i:i + per_page] for i in range(0, len(wrapped), per_page)] or [[]]
            operation.set_n_pages(len(pages))

        def _draw(operation, context, page_nr):
            cr = context.get_cairo_context()
            cr.set_source_rgb(0, 0, 0)
            fam = self.config.get("font_family", "Consolas")
            sz = int(self.config.get("font_size", 11))
            hdr = ps_cfg.get("header", "").replace("&f", doc.get_display_title(self.lang)).replace("&p", str(page_nr + 1))
            ftr = ps_cfg.get("footer", "").replace("&f", doc.get_display_title(self.lang)).replace("&p", str(page_nr + 1))

            from gi.repository import PangoCairo
            if hdr:
                hl = context.create_pango_layout()
                hl.set_font_description(Pango.FontDescription(f"Segoe UI {max(8, sz - 2)}"))
                hl.set_text(hdr, -1)
                cr.move_to(0, 0)
                PangoCairo.show_layout(cr, hl)

            y = 24.0
            line_h = max(14, int(sz * 1.45))
            if page_nr < len(pages):
                for pl in pages[page_nr]:
                    cr.move_to(0, y)
                    PangoCairo.show_layout_line(cr, pl)
                    y += line_h

            if ftr:
                fl = context.create_pango_layout()
                fl.set_font_description(Pango.FontDescription(f"Segoe UI {max(8, sz - 2)}"))
                fl.set_text(ftr, -1)
                cr.move_to(0, context.get_height() - 16)
                PangoCairo.show_layout(cr, fl)

        op.connect("begin-print", _begin)
        op.connect("draw-page", _draw)
        op.run(Gtk.PrintOperationAction.PRINT_DIALOG, self)

    # ---------------- Editing & Formatting Actions ----------------
    def get_formatting_states(self) -> dict:
        doc = self.current_doc()
        if not doc:
            return {}
        return md.get_active_inline_states(doc.buf)

    def _toggle_markdown_mode(self, target_mode: str):
        doc = self.current_doc()
        if not doc or doc.mode == target_mode:
            return
        if "markdown_formatted" in (doc.mode, target_mode):
            line = doc.get_cursor_line_col()[0] - 1
            doc.load_source(doc.source_text(), target_mode)
            doc.buf.place_cursor(doc.buf.get_iter_at_line(min(line, doc.buf.get_line_count() - 1)))
        else:
            doc.mode = target_mode
        self._on_doc_changed(doc)
        self.apply_editor_font_and_wrap()

    def _insert_datetime(self):
        doc = self.current_doc()
        if doc:
            now = datetime.datetime.now().strftime(tr(self.lang, "date_fmt"))
            doc.buf.insert_at_cursor(now)

    def _search_web(self):
        doc = self.current_doc()
        if not doc:
            return
        bounds = doc.buf.get_selection_bounds()
        if not bounds:
            return
        q = doc.buf.get_text(bounds[0], bounds[1], True).strip()
        if q:
            webbrowser.open("https://www.bing.com/search?q=" + urllib.parse.quote_plus(q))

    def _zoom_step(self, delta: int = None, absolute: int = None):
        doc = self.current_doc()
        if not doc:
            return
        if absolute is not None:
            doc.zoom = absolute
        else:
            doc.zoom = max(10, min(500, doc.zoom + delta))
        self.apply_editor_font_and_wrap()

    def _transform_selection(self, fn):
        doc = self.current_doc()
        if not doc:
            return
        bounds = doc.buf.get_selection_bounds()
        if bounds:
            s, e = bounds
        else:
            s, e = doc.buf.get_start_iter(), doc.buf.get_end_iter()
        txt = doc.buf.get_text(s, e, True)
        so = s.get_offset()
        new_txt = fn(txt)
        with doc.undo_mgr.group():
            doc.buf.delete(s, e)
            doc.buf.insert(doc.buf.get_iter_at_offset(so), new_txt)

    # ---------------- Menus & Popups ----------------
    DROPDOWN_MENUS = {"arquivo", "editar", "exibir", "headings", "lists", "table", "overflow", "writing"}

    def _on_menu_outside_motion(self, x_root: float, y_root: float):
        if self.in_settings or not self._active_menu or not self._active_menu_id:
            return
        mb_win = self.menubar.get_window()
        if not mb_win:
            return
        _, mb_x, mb_y = mb_win.get_origin()
        mx = x_root - mb_x
        my = y_root - mb_y
        if 0 <= mx <= self.menubar.get_allocated_width() and 0 <= my <= self.menubar.HEIGHT:
            hit = self.menubar._hit(mx, my)
            if hit:
                iid, ix, iy, iw, ih, _ = hit
                if iid in self.DROPDOWN_MENUS and iid != self._active_menu_id:
                    self.on_menubar_action(iid, (ix, iy + ih, iw), self.menubar._overflow_ids)

    def _popup_menu(self, anchor_xy, items, min_width=96, top_actions=None, table_grid_cb=None, menu_id=None,
                    item_height=0, center=False, above=False, shortcuts_left=False):
        if self._active_menu:
            self._active_menu.close_menu(notify_parent=False)
        wx, wy = self.get_position()
        rx = int(wx + anchor_xy[0])
        ry = int(wy + anchor_xy[1])
        self._active_menu_id = menu_id
        self.menubar.set_open_item(menu_id)

        def _closed():
            if self._active_menu is not m:
                return
            self._active_menu = None
            self._active_menu_id = None
            self.menubar.set_open_item(None)

        m = Win11PopupMenu(
            self, items, lambda: self.palette,
            min_width=min_width, top_actions=top_actions,
            table_grid_cb=table_grid_cb, on_close_cb=_closed,
            on_outside_motion=self._on_menu_outside_motion if menu_id in self.DROPDOWN_MENUS else None,
            lang=self.lang, item_height=item_height, shortcuts_left=shortcuts_left,
        )
        self._active_menu = m
        m.show_at(rx, ry, center=center, above=above)

    def on_menubar_action(self, iid: str, anchor, overflow_ids: list):
        doc = self.current_doc()
        lang = self.lang
        ax, ay = anchor[0], self.tabbar.height + anchor[1]
        # Toolbar menus open centered below their button
        mid = (ax + (anchor[2] if len(anchor) > 2 else 0) / 2, ay + 4)

        if iid == "arquivo":
            rec_files = self.config.get("recent_files", [])
            rec_sub = [
                MenuItemSpec(os.path.basename(p), callback=lambda p=p: self.open_path(p))
                for p in rec_files if os.path.exists(p)
            ] or [MenuItemSpec(tr(lang, "no_recent"), enabled=False)]
            if rec_files:
                rec_sub.append(MenuItemSpec(separator=True))
                rec_sub.append(MenuItemSpec(tr(lang, "clear_list"), callback=self.config.clear_recent_files))

            items = [
                MenuItemSpec(tr(lang, "new_tab"), "Ctrl+N", lambda: self.new_tab("plain")),
                MenuItemSpec(tr(lang, "new_window"), "Ctrl+Shift+N", lambda: self.app.open_new_window() if self.app else None),
                MenuItemSpec(tr(lang, "new_md_tab"), callback=lambda: self.new_tab("markdown_formatted")),
                MenuItemSpec(tr(lang, "open"), "Ctrl+O", self.open_file_dialog),
                MenuItemSpec(tr(lang, "recent"), submenu=rec_sub, enabled=self.config.get("recent_files_enabled", True)),
                MenuItemSpec(tr(lang, "save"), "Ctrl+S", lambda: self.save_doc(doc)),
                MenuItemSpec(tr(lang, "save_as"), "Ctrl+Shift+S", lambda: self.save_doc(doc, save_as=True)),
                MenuItemSpec(tr(lang, "save_all"), "Ctrl+Alt+S", self.save_all),
                MenuItemSpec(separator=True),
                MenuItemSpec(tr(lang, "page_setup"), callback=self.open_page_setup),
                MenuItemSpec(tr(lang, "print"), "Ctrl+P", self.print_current),
                MenuItemSpec(separator=True),
                MenuItemSpec(tr(lang, "close_tab"), "Ctrl+W", lambda: self.close_tab(self.active_idx)),
                MenuItemSpec(tr(lang, "close_window"), "Ctrl+Shift+W", self.request_close_window),
                MenuItemSpec(tr(lang, "exit"), callback=lambda: self.app.quit_all() if self.app else self.request_close_window()),
            ]
            self._popup_menu((ax, ay), items, menu_id="arquivo", shortcuts_left=True)

        elif iid == "editar":
            has_sel = bool(doc and doc.buf.get_has_selection())
            can_undo = bool(doc and doc.undo_mgr.can_undo())
            has_txt = bool(doc and doc.buf.get_char_count() > 0)
            items = [
                MenuItemSpec(tr(lang, "undo"), "Ctrl+Z", lambda: doc.undo_mgr.undo() if doc else None, enabled=can_undo),
                MenuItemSpec(separator=True),
                MenuItemSpec(tr(lang, "cut"), "Ctrl+X", lambda: self.text_view.emit("cut-clipboard"), enabled=has_sel),
                MenuItemSpec(tr(lang, "copy"), "Ctrl+C", lambda: self.text_view.emit("copy-clipboard"), enabled=has_sel),
                MenuItemSpec(tr(lang, "paste"), "Ctrl+V", lambda: self.text_view.emit("paste-clipboard")),
                MenuItemSpec(tr(lang, "delete"), "Del", lambda: doc.buf.delete_selection(True, True) if doc else None, enabled=has_sel),
                MenuItemSpec(separator=True),
                MenuItemSpec(tr(lang, "clear_fmt"), callback=lambda: md.clear_formatting(doc) if doc else None, enabled=has_txt),
                MenuItemSpec(tr(lang, "search_web"), "Ctrl+E", self._search_web, enabled=has_sel),
                MenuItemSpec(separator=True),
                MenuItemSpec(tr(lang, "find"), "Ctrl+F", lambda: self.findbar.open_bar(False), enabled=has_txt),
                MenuItemSpec(tr(lang, "find_next"), "F3", self.findbar.find_next, enabled=has_txt),
                MenuItemSpec(tr(lang, "find_prev"), "Shift+F3", self.findbar.find_prev, enabled=has_txt),
                MenuItemSpec(tr(lang, "replace"), "Ctrl+H", lambda: self.findbar.open_bar(True)),
                MenuItemSpec(tr(lang, "go_to"), "Ctrl+G", self._open_goto),
                MenuItemSpec(separator=True),
                MenuItemSpec(tr(lang, "select_all"), "Ctrl+A", lambda: doc.buf.select_range(doc.buf.get_start_iter(), doc.buf.get_end_iter()) if doc else None),
                MenuItemSpec(tr(lang, "time_date"), "F5", self._insert_datetime),
                MenuItemSpec(separator=True),
                MenuItemSpec(tr(lang, "font"), callback=self.open_settings),
            ]
            self._popup_menu((ax, ay), items, menu_id="editar")

        elif iid == "exibir":
            zoom_sub = [
                MenuItemSpec(tr(lang, "zoom_in"), tr(lang, "ctrl_plus"), lambda: self._zoom_step(10)),
                MenuItemSpec(tr(lang, "zoom_out"), tr(lang, "ctrl_minus"), lambda: self._zoom_step(-10)),
                MenuItemSpec(tr(lang, "zoom_restore"), "Ctrl+0", lambda: self._zoom_step(absolute=100)),
            ]
            is_md = bool(doc and doc.mode != "plain")
            md_sub = [
                MenuItemSpec(tr(lang, "formatted"), icon_fn=icons.draw_formatted_view_glyph, radio_selected=(doc and doc.mode == "markdown_formatted"), callback=lambda: self._toggle_markdown_mode("markdown_formatted")),
                MenuItemSpec(tr(lang, "markdown_syntax_short"), icon_fn=icons.draw_syntax_view_glyph, radio_selected=(doc and doc.mode == "markdown_syntax"), callback=lambda: self._toggle_markdown_mode("markdown_syntax")),
            ]
            items = [
                MenuItemSpec(tr(lang, "zoom"), submenu=zoom_sub),
                MenuItemSpec(tr(lang, "status_bar"), checked=self.config.get("status_bar_visible", True), callback=self._toggle_status_bar),
                MenuItemSpec(tr(lang, "word_wrap"), checked=bool(doc and doc.word_wrap), callback=self._toggle_word_wrap),
                MenuItemSpec(tr(lang, "markdown"), submenu=md_sub, enabled=is_md),
            ]
            self._popup_menu((ax, ay), items, menu_id="exibir")

        elif iid == "headings":
            cur_h = self.get_formatting_states().get("heading", "body")
            items = [
                MenuItemSpec(tr(lang, key), radio_selected=(cur_h == key), font_size=fsize, height=row_h,
                             callback=lambda k=key: (md.apply_heading(doc, k), self.apply_editor_font_and_wrap()))
                for key, fsize, row_h in md.HEADING_MENU
            ]
            self._popup_menu(mid, items, min_width=180, menu_id="headings", center=True)

        elif iid == "lists":
            in_list = bool(doc) and md.is_list_line(doc)
            items = [
                MenuItemSpec(tr(lang, "bulleted_list"), callback=lambda: (md.toggle_list(doc, False), self.apply_editor_font_and_wrap())),
                MenuItemSpec(tr(lang, "numbered_list"), callback=lambda: (md.toggle_list(doc, True), self.apply_editor_font_and_wrap())),
                MenuItemSpec(tr(lang, "increase_indent"), callback=lambda: md.indent_line(doc, True), enabled=in_list),
                MenuItemSpec(tr(lang, "decrease_indent"), callback=lambda: md.indent_line(doc, False), enabled=in_list),
            ]
            self._popup_menu(mid, items, min_width=180, menu_id="lists", item_height=38, center=True)

        elif iid == "bold":
            if doc:
                md.toggle_inline_tag(doc, "bold")
                self.apply_editor_font_and_wrap()
        elif iid == "italic":
            if doc:
                md.toggle_inline_tag(doc, "italic")
                self.apply_editor_font_and_wrap()
        elif iid == "strike":
            if doc:
                md.toggle_inline_tag(doc, "strike")
                self.apply_editor_font_and_wrap()
        elif iid == "link":
            self._open_link()
        elif iid == "table":
            items = [
                MenuItemSpec(tr(lang, "insert_table"), callback=self._open_table_dialog),
            ]
            self._popup_menu(
                mid, items, center=True,
                table_grid_cb=lambda c, r: (md.insert_table_markdown(doc, c, r, col_word=tr(lang, "col_word")), self.apply_editor_font_and_wrap()) if doc else None,
                menu_id="table",
            )
        elif iid == "clearfmt":
            if doc:
                md.clear_formatting(doc)
                self.menubar.queue_draw()
        elif iid == "overflow":
            map_items = {
                "headings": MenuItemSpec(tr(lang, "headings"), callback=lambda: self.on_menubar_action("headings", anchor, [])),
                "lists": MenuItemSpec(tr(lang, "lists"), callback=lambda: self.on_menubar_action("lists", anchor, [])),
                "bold": MenuItemSpec(tr(lang, "bold"), "Ctrl+B", lambda: self.on_menubar_action("bold", anchor, [])),
                "italic": MenuItemSpec(tr(lang, "italic"), "Ctrl+I", lambda: self.on_menubar_action("italic", anchor, [])),
                "strike": MenuItemSpec(tr(lang, "strike"), "Ctrl+Shift+X", lambda: self.on_menubar_action("strike", anchor, [])),
                "link": MenuItemSpec(tr(lang, "link"), "Ctrl+K", lambda: self.on_menubar_action("link", anchor, [])),
                "table": MenuItemSpec(tr(lang, "table"), callback=self._open_table_dialog),
                "clearfmt": MenuItemSpec(tr(lang, "clear_fmt"), tr(lang, "ctrl_space"), lambda: self.on_menubar_action("clearfmt", anchor, [])),
            }
            self._popup_menu(mid, [map_items[k] for k in overflow_ids if k in map_items], menu_id="overflow", center=True)
        elif iid == "writing":
            items = [
                MenuItemSpec(tr(lang, "uppercase"), callback=lambda: self._transform_selection(str.upper)),
                MenuItemSpec(tr(lang, "lowercase"), callback=lambda: self._transform_selection(str.lower)),
                MenuItemSpec(tr(lang, "capitalize_words"), callback=lambda: self._transform_selection(str.title)),
                MenuItemSpec(separator=True),
                MenuItemSpec(tr(lang, "remove_extra_spaces"), callback=lambda: self._transform_selection(lambda s: " ".join(s.split()))),
                MenuItemSpec(tr(lang, "sort_lines"), callback=lambda: self._transform_selection(lambda s: "\n".join(sorted(s.splitlines())))),
            ]
            self._popup_menu(mid, items, menu_id="writing", center=True)
        elif iid == "whatsnew":
            show_info_dialog(
                self.dialog_mgr, self.root_overlay, self.palette,
                tr(lang, "whats_new_title"), tr(lang, "whats_new_body"), lang=lang,
            )
        elif iid == "settings":
            self.open_settings()

    def on_statusbar_click(self, sid: str, sx: float):
        doc = self.current_doc()
        if not doc:
            return
        lang = self.lang
        # Menus open right above the status bar
        top = (sx, self.get_allocated_height() - self.statusbar.HEIGHT - 4)
        if sid == "lncol":
            self._open_goto()
        elif sid == "format":
            if doc.mode == "markdown_formatted":
                self._toggle_markdown_mode("markdown_syntax")
            elif doc.mode == "markdown_syntax":
                self._toggle_markdown_mode("markdown_formatted")
            else:
                self._toggle_markdown_mode("markdown_formatted")
        elif sid == "zoom":
            items = [
                MenuItemSpec(f"{tr(lang, 'zoom_in')} (+10%)", "Ctrl++", lambda: self._zoom_step(10)),
                MenuItemSpec(f"{tr(lang, 'zoom_out')} (-10%)", "Ctrl+-", lambda: self._zoom_step(-10)),
                MenuItemSpec("100%", "Ctrl+0", lambda: self._zoom_step(absolute=100)),
            ]
            self._popup_menu(top, items, above=True)
        elif sid == "eol":
            items = [
                MenuItemSpec(lbl, radio_selected=(doc.line_ending == k), callback=lambda k=k: self._set_eol(k))
                for k, (lbl, _) in LINE_ENDINGS.items()
            ]
            self._popup_menu(top, items, above=True)
        elif sid == "enc":
            items = [
                MenuItemSpec(get_encoding_label(ename, lang), radio_selected=(doc.encoding == ename), callback=lambda en=ename: self._set_encoding(en))
                for ename, _, _ in ENCODINGS
            ]
            self._popup_menu(top, items, above=True)

    def _set_eol(self, k: str):
        doc = self.current_doc()
        if doc and doc.line_ending != k:
            doc.line_ending = k
            doc.notify_changed()

    def _set_encoding(self, ename: str):
        doc = self.current_doc()
        if doc and doc.encoding != ename:
            doc.encoding = ename
            doc.notify_changed()

    def show_tab_context_menu(self, idx: int, event):
        lang = self.lang
        items = [
            MenuItemSpec(tr(lang, "new_tab"), "Ctrl+N", lambda: self.new_tab("plain")),
            MenuItemSpec(separator=True),
            MenuItemSpec(tr(lang, "close_tab"), "Ctrl+W", lambda: self.close_tab(idx)),
            MenuItemSpec(tr(lang, "close_other_tabs"), callback=lambda: self.close_other_tabs(idx), enabled=len(self.tabs) > 1),
            MenuItemSpec(tr(lang, "close_right_tabs"), callback=lambda: self.close_right_tabs(idx), enabled=idx < len(self.tabs) - 1),
        ]
        self._popup_menu((event.x, event.y), items, min_width=280)

    def _on_editor_button_press(self, tv, event):
        if event.button == 3:
            doc = self.current_doc()
            lang = self.lang
            has_sel = bool(doc and doc.buf.get_has_selection())
            can_undo = bool(doc and doc.undo_mgr.can_undo())
            top_actions = [
                MenuItemSpec(tr(lang, "cut"), icon_fn=icons.draw_scissors_glyph, enabled=has_sel, callback=lambda: self.text_view.emit("cut-clipboard")),
                MenuItemSpec(tr(lang, "copy"), icon_fn=icons.draw_copy_glyph, enabled=has_sel, callback=lambda: self.text_view.emit("copy-clipboard")),
                MenuItemSpec(tr(lang, "paste"), icon_fn=icons.draw_paste_glyph, callback=lambda: self.text_view.emit("paste-clipboard")),
                MenuItemSpec(tr(lang, "select_all"), icon_fn=icons.draw_select_all_glyph, callback=lambda: doc.buf.select_range(doc.buf.get_start_iter(), doc.buf.get_end_iter()) if doc else None),
                MenuItemSpec(tr(lang, "delete"), icon_fn=icons.draw_trash_glyph, enabled=has_sel, callback=lambda: doc.buf.delete_selection(True, True) if doc else None),
            ]
            items = [
                MenuItemSpec(tr(lang, "undo"), icon_fn=icons.draw_undo_glyph, callback=lambda: doc.undo_mgr.undo() if doc else None, enabled=can_undo),
                MenuItemSpec(tr(lang, "insert_table"), icon_fn=icons.draw_table_glyph, callback=self._open_table_dialog),
                MenuItemSpec(separator=True),
                MenuItemSpec(tr(lang, "search_web"), icon_fn=icons.draw_search_glyph, callback=self._search_web, enabled=has_sel),
                MenuItemSpec(separator=True),
                MenuItemSpec(tr(lang, "time_date"), icon_fn=icons.draw_clock_glyph, callback=self._insert_datetime),
            ]
            wx, wy = self.get_position()
            self._popup_menu((event.x_root - wx, event.y_root - wy), items, top_actions=top_actions, item_height=40)
            return True
        return False

    def _on_editor_scroll(self, tv, event):
        if event.state & Gdk.ModifierType.CONTROL_MASK:
            if event.direction == Gdk.ScrollDirection.UP or (event.direction == Gdk.ScrollDirection.SMOOTH and event.delta_y < 0):
                self._zoom_step(10)
                return True
            if event.direction == Gdk.ScrollDirection.DOWN or (event.direction == Gdk.ScrollDirection.SMOOTH and event.delta_y > 0):
                self._zoom_step(-10)
                return True
        return False

    def _on_editor_key_press(self, tv, event):
        if event.keyval == Gdk.KEY_Delete:
            doc = self.current_doc()
            if doc and doc.buf.get_has_selection():
                doc.buf.delete_selection(True, True)
                return True
        return False

    # ---------------- Dialog Launchers ----------------
    def _open_goto(self):
        doc = self.current_doc()
        if not doc:
            return
        ln, _ = doc.get_cursor_line_col()
        max_ln = doc.buf.get_line_count()

        def _go(target):
            it = doc.buf.get_iter_at_line(target - 1)
            doc.buf.place_cursor(it)
            self.text_view.scroll_to_iter(it, 0.2, False, 0.0, 0.5)
            self.text_view.grab_focus()

        show_goto_dialog(self.dialog_mgr, self.root_overlay, self.palette, ln, max_ln, _go, lang=self.lang)

    def _open_link(self):
        doc = self.current_doc()
        if not doc:
            return
        bounds = doc.buf.get_selection_bounds()
        sel_txt = doc.buf.get_text(bounds[0], bounds[1], True) if bounds else ""

        def _ins(txt, url):
            if doc.mode == "plain":
                doc.mode = "markdown_formatted"
            if bounds:
                doc.buf.delete(bounds[0], bounds[1])
            if doc.mode == "markdown_syntax":
                doc.buf.insert_at_cursor(f"[{txt}]({url})")
            else:
                off = doc.buf.get_iter_at_mark(doc.buf.get_insert()).get_offset()
                doc.buf.insert_at_cursor(txt)
                # Characters that would end the Markdown link early
                for ch, code in ((" ", "%20"), ("(", "%28"), (")", "%29")):
                    url = url.replace(ch, code)
                t = md.link_tag(doc.buf, url)
                if t:
                    doc.buf.apply_tag(t, doc.buf.get_iter_at_offset(off), doc.buf.get_iter_at_offset(off + len(txt)))
            self.apply_editor_font_and_wrap()

        show_link_dialog(self.dialog_mgr, self.root_overlay, self.palette, sel_txt, _ins, lang=self.lang)

    def _open_table_dialog(self):
        doc = self.current_doc()
        if not doc:
            return
        show_table_dialog(
            self.dialog_mgr, self.root_overlay, self.palette,
            lambda c, r: (md.insert_table_markdown(doc, c, r, col_word=tr(self.lang, "col_word")), self.apply_editor_font_and_wrap()),
            lang=self.lang,
        )

    def show_help_dialog(self):
        show_info_dialog(
            self.dialog_mgr, self.root_overlay, self.palette,
            tr(self.lang, "help_shortcuts"), tr(self.lang, "help_body"), lang=self.lang,
        )

    def _toggle_status_bar(self):
        cur = self.config.get("status_bar_visible", True)
        self.config.set("status_bar_visible", not cur)
        self.update_statusbar_visibility()

    def _toggle_word_wrap(self):
        doc = self.current_doc()
        if doc:
            doc.word_wrap = not doc.word_wrap
            self.config.set("word_wrap", doc.word_wrap)
            self.apply_editor_font_and_wrap()

    # ---------------- Keyboard Shortcuts ----------------
    def _on_key_press(self, w, event):
        kv = event.keyval
        if kv == Gdk.KEY_Escape:
            if self.dialog_mgr.handle_escape():
                return True
            if self.findbar.get_visible():
                self.findbar.close_bar()
                return True
            if self.in_settings:
                self.close_settings()
                return True
            return False
        if self.dialog_mgr.is_open():
            return False   # shortcuts must not act on the document behind a question

        ctrl = bool(event.state & Gdk.ModifierType.CONTROL_MASK)
        shift = bool(event.state & Gdk.ModifierType.SHIFT_MASK)
        alt = bool(event.state & Gdk.ModifierType.MOD1_MASK)
        doc = self.current_doc()

        if kv == Gdk.KEY_F3:
            if shift:
                self.findbar.find_prev()
            else:
                self.findbar.find_next()
            return True
        if kv == Gdk.KEY_F5:
            self._insert_datetime()
            return True

        if not ctrl:
            return False

        key = Gdk.keyval_name(kv).lower()
        if key == "n" and shift:
            self.app.open_new_window()
            return True
        if key == "n":
            self.new_tab("plain")
            return True
        if key == "t":
            self.new_tab("plain")
            return True
        if key == "o":
            self.open_file_dialog()
            return True
        if key == "s" and alt:
            self.save_all()
            return True
        if key == "s" and shift:
            self.save_doc(doc, save_as=True)
            return True
        if key == "s":
            self.save_doc(doc)
            return True
        if key == "p":
            self.print_current()
            return True
        if key == "w" and shift:
            self.request_close_window()
            return True
        if key == "w":
            self.close_tab(self.active_idx)
            return True
        if key == "f":
            self.findbar.open_bar(False)
            return True
        if key == "h":
            self.findbar.open_bar(True)
            return True
        if key == "g":
            self._open_goto()
            return True
        if key == "e":
            self._search_web()
            return True
        if key == "z" and shift:
            if doc: doc.undo_mgr.redo()
            return True
        if key == "z":
            if doc: doc.undo_mgr.undo()
            return True
        if key == "y":
            if doc: doc.undo_mgr.redo()
            return True
        if key == "b" and doc:
            md.toggle_inline_tag(doc, "bold"); self.apply_editor_font_and_wrap()
            return True
        if key == "i" and doc:
            md.toggle_inline_tag(doc, "italic"); self.apply_editor_font_and_wrap()
            return True
        if key == "x" and shift and doc:
            md.toggle_inline_tag(doc, "strike"); self.apply_editor_font_and_wrap()
            return True
        if key == "k" and doc:
            self._open_link()
            return True
        if key == "space" and doc:
            md.clear_formatting(doc); self.menubar.queue_draw()
            return True
        if key in ("plus", "equal", "kp_add"):
            self._zoom_step(10)
            return True
        if key in ("minus", "kp_subtract"):
            self._zoom_step(-10)
            return True
        if key in ("0", "kp_0"):
            self._zoom_step(absolute=100)
            return True
        if kv in (Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab):
            if len(self.tabs) > 1:
                step = -1 if shift else 1
                self.select_tab((self.active_idx + step) % len(self.tabs))
                return True
        return False

    # ---------------- Window Close & Session ----------------
    def export_session_state(self) -> dict:
        tabs_data = []
        for t in self.tabs:
            tabs_data.append({
                "file_path": t.file_path,
                "text": t.source_text() if (t.modified or not t.file_path) else "",
                "modified": t.modified,
                "encoding": t.encoding,
                "line_ending": t.line_ending,
                "mode": t.mode,
                "zoom": t.zoom,
                "word_wrap": t.word_wrap,
                "disk_sig": t.disk_sig,
            })
        return {"active_idx": self.active_idx, "tabs": tabs_data}

    def request_close_window(self, on_closed=None):
        if not self.is_maximized_state:
            w, h = self.get_size()
            self.config.set("window_width", w)
            self.config.set("window_height", h)

        # Session auto-restore applies only when 1 window is open (or on the final window closed).
        # When multiple windows are open, closing any non-final window prompts for unsaved changes
        # and clears/skips session restoration for those closed tabs.
        sole_window = (self.app is None) or (len(self.app.notepad_windows) <= 1)
        if sole_window and self.config.get("startup_mode", "restore") == "restore":
            if self.app:
                self.app.persist_session_for(self)
            else:
                self.config.save_session([self.export_session_state()] if self.tabs else [])
            self.destroy()
            if on_closed:
                on_closed()
            return

        dirty = [t for t in self.tabs if t.modified]
        if not dirty:
            if not self.app:
                self.config.save_session([])
            self.destroy()
            if on_closed:
                on_closed()
            return

        def _prompt_next(rem):
            if not rem:
                if not self.app:
                    self.config.save_session([])
                self.destroy()
                if on_closed:
                    on_closed()
                return
            d = rem.pop(0)
            if d in self.tabs:
                self.select_tab(self.tabs.index(d))
            def _after(choice):
                if choice == "cancel":
                    return
                if choice == "save":
                    if not self.save_doc(d):
                        return
                _prompt_next(rem)
            show_save_prompt(self.dialog_mgr, self.root_overlay, self.palette, d.get_prompt_filename(self.lang), _after, lang=self.lang)

        _prompt_next(dirty)

    def _on_destroy(self, *_):
        if self._external_check_id:
            GLib.source_remove(self._external_check_id)
            self._external_check_id = 0
        if self._file_monitor:
            self._file_monitor.cancel()
            self._file_monitor = None
        self.dialog_mgr.dismiss()

    def _on_delete_event(self, w, event):
        self.request_close_window()
        return True
