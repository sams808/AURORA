"""The map's axes never narrow (2026-12-03): with the aspect locked, a y axis that narrowed when its tick labels got
shorter changed the view's range, the new range changed the labels back, and the view jumped back and forth during a
stroke (Linux CI: a rectangle drawn beside sample 1 started over it and joined it)."""
import pytest

pytest.importorskip("pyqtgraph")


@pytest.fixture(scope="module")
def qapp():
    from aurora.app.main import create_app
    return create_app(["aurora-tests"])


def test_the_axes_keep_their_text_space(qapp):
    from aurora.app.mapview import MapView
    m = MapView()
    m.resize(420, 520)
    m.show()
    left = m.plot.getAxis("left")
    m.vb.setRange(xRange=(0, 5), yRange=(-12345.5, -12340.25), padding=0, disableAutoRange=True)
    for _ in range(5):
        qapp.processEvents()
    wide = left.width()
    m.vb.setRange(xRange=(0, 5), yRange=(0, 5), padding=0, disableAutoRange=True)
    for _ in range(5):
        qapp.processEvents()
    assert left.width() == wide                     # the long labels' space is kept for the short ones
    assert left.style["autoReduceTextSpace"] is False and m.plot.getAxis("bottom").style["autoReduceTextSpace"] is False
    m.close()
    m.deleteLater()
