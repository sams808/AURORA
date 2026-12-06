"""pyqtgraph's parentless right-click menus are deleted by Qt with their item, never left to Python's garbage collector
(on PySide6 6.11.3, the frozen builds' version, a collector-freed ViewBoxMenu crashed in QMenu's destructor)."""
import gc

import pytest


@pytest.fixture()
def qapp():
    from aurora.app.main import create_app
    return create_app(["aurora-tests"])


def test_the_menus_go_with_their_plot(qapp):
    import pyqtgraph as pg
    import shiboken6
    from aurora.app import pgcompat
    pgcompat.install()
    w = pg.PlotWidget()
    pi = w.getPlotItem()
    menus = [pi.getViewBox().menu, pi.ctrlMenu]
    assert all(m is not None and m.parent() is None and m._aurora_tied for m in menus)
    gc_was = gc.isenabled()
    gc.disable()                                    # the collector must not be what frees them
    try:
        from PySide6.QtCore import QEvent
        vb = pi.getViewBox()
        w.deleteLater()
        qapp.sendPostedEvents(None, QEvent.DeferredDelete)
        assert not shiboken6.isValid(vb)                # the plot and its items are gone
        assert [shiboken6.isValid(m) for m in menus] == [False, False]
    finally:
        if gc_was:
            gc.enable()


def test_a_menu_made_later_is_tied_too(qapp):
    import pyqtgraph as pg
    from aurora.app import pgcompat
    pgcompat.install()
    vb = pg.ViewBox(enableMenu=False)
    assert vb.menu is None
    vb.setMenuEnabled(True)
    assert vb.menu._aurora_tied
    pgcompat.tie_menu(vb, None)                     # a no-op
    pgcompat.install()                              # idempotent: the classes are wrapped once
    assert pg.ViewBox.__init__._aurora and pg.PlotItem.__init__._aurora
