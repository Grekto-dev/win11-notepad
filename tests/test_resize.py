"""Resizing the borderless window by dragging its edges with real pointer events (XTEST)."""
import ctypes
import ctypes.util
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import GLib, Gtk

from win11_notepad import config as cfg_mod
from win11_notepad.config import AppConfig
from win11_notepad.window import NotepadWindow

try:
    X11 = ctypes.CDLL("libX11.so.6")
    XTST = ctypes.CDLL("libXtst.so.6")
    X11.XOpenDisplay.restype = ctypes.c_void_p
    X11.XFlush.argtypes = [ctypes.c_void_p]
    XTST.XTestFakeMotionEvent.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_ulong]
    XTST.XTestFakeButtonEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong]
except OSError:
    XTST = None


def pump(ms):
    end = GLib.get_monotonic_time() + ms * 1000
    while GLib.get_monotonic_time() < end:
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        GLib.usleep(3000)


@unittest.skipUnless(XTST, "libXtst is not installed")
class TestEdgeResize(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for name, value in (("CONFIG_DIR", Path(tmp.name)), ("CONFIG_FILE", Path(tmp.name) / "s"), ("SESSION_FILE", Path(tmp.name) / "e")):
            p = mock.patch.object(cfg_mod, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.dpy = X11.XOpenDisplay(None)
        self.win = NotepadWindow(None, AppConfig())
        self.win.resize(560, 380)
        self.win.move(40, 40)
        self.win.present()
        pump(400)
        self.addCleanup(self.win.destroy)

    def pointer(self, x, y):
        XTST.XTestFakeMotionEvent(self.dpy, -1, int(x), int(y), 0)
        X11.XFlush(self.dpy)
        pump(25)

    def button(self, down):
        XTST.XTestFakeButtonEvent(self.dpy, 1, int(down), 0)
        X11.XFlush(self.dpy)
        pump(120)

    def drag(self, fx, fy, dx, dy):
        """Drag from a point given as a fraction of the window and return the size change."""
        w, h = self.win.get_size()
        _, ox, oy = self.win.get_window().get_origin()
        x = ox + {0: 2, 1: w - 3}.get(fx, w * fx)
        y = oy + {0: 2, 1: h - 3}.get(fy, h * fy)
        self.pointer(x - 1, y)
        self.pointer(x, y)
        self.button(True)
        for i in range(1, 9):
            self.pointer(x + dx * i / 8, y + dy * i / 8)
        self.button(False)
        pump(200)
        nw, nh = self.win.get_size()
        return nw - w, nh - h

    def test_edges_and_corners(self):
        for name, fx, fy, dx, dy, expected in (
            ("right", 1, .5, 40, 0, (40, 0)), ("bottom", .5, 1, 0, 32, (0, 32)),
            ("bottom right", 1, 1, -40, -32, (-40, -32)), ("left", 0, .5, 24, 0, (-24, 0)),
            ("top", .5, 0, 0, 24, (0, -24)), ("top right", 1, 0, 24, 24, (24, -24)),
        ):
            with self.subTest(name):
                got = self.drag(fx, fy, dx, dy)
                self.assertTrue(all(abs(g - e) <= 2 for g, e in zip(got, expected)), f"{got} instead of {expected}")

    def test_same_in_settings_and_behind_a_question(self):
        self.win.open_settings()
        pump(300)
        self.assertAlmostEqual(self.drag(1, .5, 40, 0)[0], 40, delta=2)
        self.win.close_settings()
        self.win.show_help_dialog()
        pump(300)
        self.assertAlmostEqual(self.drag(1, .5, -40, 0)[0], -40, delta=2)

    def test_no_handles_with_the_system_title_bar(self):
        self.win.set_use_system_title_bar(True)
        self.assertFalse(any(g.get_visible() for _, g in self.win.frame.grips))
        self.win.set_use_system_title_bar(False)
        self.assertTrue(all(g.get_visible() for _, g in self.win.frame.grips))

    def test_status_bar_items_never_overlap(self):
        for width in range(420, 1300, 40):
            segs = self.win.statusbar._compute_segments(width)
            for (_, x, w, _), (_, nx, _, _) in zip(segs, segs[1:]):
                self.assertLessEqual(x + w, nx + 1, f"at {width} px")

    def test_hidden_settings_page_does_not_limit_the_width(self):
        self.assertLessEqual(self.win.frame.get_preferred_width()[0], 420)


if __name__ == "__main__":
    unittest.main()
