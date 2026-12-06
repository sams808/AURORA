"""Compatibility fixes for pyqtgraph on the Qt versions AURORA ships with.

SVG export: Qt 6.12's QSvgGenerator writes closed paths as '... L0,0 Z', with the close command as its own token.
pyqtgraph 0.14's SVGExporter.correctCoordinates reads every token of a path as 'x,y' and fails on the 'Z'
(ValueError: not enough values to unpack), so every SVG export of a plot failed. install() wraps that function: each
'Z' token gets a dummy coordinate the exporter can transform, and the dummy is removed again afterwards, so every
subpath keeps its close command. Plain functions and strings only (no Qt object at module level).
"""
from __future__ import annotations

import importlib
import re

_DUMMY = re.compile(r"([Zz])-?[\d.]+(?:e[-+]?\d+)?,-?[\d.]+(?:e[-+]?\d+)?")


def _fixed(orig):
    def correct(node, defs, item, options):
        for p in node.getElementsByTagName("path"):
            d = p.getAttribute("d")
            if "Z" in d or "z" in d:
                p.setAttribute("d", " ".join(f"{t}0,0" if t in ("Z", "z") else t for t in d.split()))
        out = orig(node, defs, item, options)
        for p in node.getElementsByTagName("path"):
            d = p.getAttribute("d")
            if "Z" in d or "z" in d:
                p.setAttribute("d", _DUMMY.sub(r"\1", d))
        return out
    correct._aurora = True
    return correct


def install() -> bool:
    """Patch pyqtgraph's SVG exporter and menus once (idempotent). Returns True when the SVG patch is in place."""
    _tie_menus()
    try:
        mod = importlib.import_module("pyqtgraph.exporters.SVGExporter")
    except ImportError:
        return False
    fn = getattr(mod, "correctCoordinates", None)
    if fn is None:
        return False
    if not getattr(fn, "_aurora", False):
        mod.correctCoordinates = _fixed(fn)
    return True


# ----------------------------------------------------------------------------- menus die with their item
# pyqtgraph gives a ViewBox, a PlotItem and a GradientEditorItem a PARENTLESS right-click menu, owned only by a Python
# attribute, while the menu's QWidgetActions belong to the item (PlotItem) or to the menu and its sub-menus hold the
# action widgets. When the item goes, the menu is left to Python's garbage collector, which frees it with its helper
# objects in any order; on PySide6 6.11.3 (the frozen builds) that crashed in QMenu's destructor (QWidgetAction::
# releaseWidget -> setParent -> a style re-polish: a segfault inside a gc.collect after the theme tests' plots, gdb
# 2026-12-06). Each menu is now deleted by Qt, at once, when its item is destroyed: never by the collector.
_MENU_ATTRS = {"ViewBox": "menu", "PlotItem": "ctrlMenu", "GradientEditorItem": "menu"}


def tie_menu(owner, menu) -> None:
    """Delete `menu` when `owner` (a QObject) is destroyed; a no-op for None, a parented menu or one already tied."""
    if menu is None or getattr(menu, "_aurora_tied", False):
        return
    try:
        if menu.parent() is not None:
            return
    except RuntimeError:                                    # its C++ object is gone already
        return
    import shiboken6

    def drop(_obj=None, m=menu) -> None:
        if shiboken6.isValid(m):
            shiboken6.delete(m)
    owner.destroyed.connect(drop)
    menu._aurora_tied = True


def _tie_menus() -> None:
    try:
        import pyqtgraph as pg
    except ImportError:
        return
    for cls_name, attr in _MENU_ATTRS.items():
        cls = getattr(pg, cls_name, None)
        if cls is None or getattr(cls.__init__, "_aurora", False):
            continue

        def make_init(orig, attr=attr):
            def __init__(self, *args, **kwargs):
                orig(self, *args, **kwargs)
                tie_menu(self, getattr(self, attr, None))
            __init__._aurora = True
            return __init__
        cls.__init__ = make_init(cls.__init__)
    vb = getattr(pg, "ViewBox", None)
    if vb is not None and not getattr(vb.setMenuEnabled, "_aurora", False):
        orig = vb.setMenuEnabled

        def setMenuEnabled(self, enableMenu=True):         # noqa: N802 (pyqtgraph's name)
            orig(self, enableMenu)
            tie_menu(self, getattr(self, "menu", None))
        setMenuEnabled._aurora = True
        vb.setMenuEnabled = setMenuEnabled
