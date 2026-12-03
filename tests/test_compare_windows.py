"""Compare's normalisation windows (request of 2026-12-03): the window boxes apply to the selected rows as they change,
the diagnostics plot shows the pre / post windows as bands that can be dragged (Advanced), and its top axis reads
energy minus E0."""
import numpy as np
import pytest

pytest.importorskip("pyqtgraph")


@pytest.fixture(scope="module")
def qapp():
    from aurora.app.main import create_app
    return create_app(["aurora-tests"])


def pump(app, n=5):
    for _ in range(n):
        app.processEvents()


@pytest.fixture
def cp(qapp, tmp_path):
    from aurora.app import mode
    from aurora.app.main import MainWindow
    mode.set_advanced(True)
    w = MainWindow()
    w.resize(1400, 900)
    w.show()
    E = np.linspace(670, 740, 141)
    for k in range(2):
        y = 0.01 * (E - 670) + 1 / (1 + np.exp(-(E - 696 - k))) + 0.002 * (E - 700) * (E > 700)
        w.library.add_traces(f"s{k}", E, y, None, source="test")
    for r in w.library.requests:
        r.norm = "larch"
    w.library.changed.emit()
    w.show_perspective("compare")
    pump(qapp)
    yield w.compare
    mode.set_advanced(False)
    w.library._timer.stop()
    w.session._save_timer.stop()
    w.close()


def wait_live(qapp, cp):
    cp._range_timer.setInterval(0)
    cp._range_timer.start() if cp._pending_ranges else None
    from PySide6.QtTest import QTest
    QTest.qWait(30)
    pump(qapp)


def test_the_windows_follow_the_boxes_for_the_selected_rows_only(cp, qapp):
    lib = cp.lib
    cp._select([0])
    pump(qapp)
    assert cp.pre_lo.value() == lib.requests[0].pre[0]          # the boxes show the selected row's windows
    cp.pre_lo.setValue(-25.0)
    wait_live(qapp, cp)
    assert lib.requests[0].pre == (-25.0, lib.requests[0].pre[1])
    assert lib.requests[1].pre[0] == -20.0                       # the other row is untouched
    assert lib.requests[0].post == (15.0, 35.0)                  # only what changed is written
    cp.post_hi.setValue(40.0)
    wait_live(qapp, cp)
    assert lib.requests[0].post == (15.0, 40.0)
    cp.post_lo.setValue(45.0)                                    # start above the end: refused, said
    wait_live(qapp, cp)
    assert lib.requests[0].post == (15.0, 40.0) and "below its end" in cp.message.text()


def test_the_bands_show_the_windows_and_a_drag_sets_them(cp, qapp):
    lib = cp.lib
    cp._select([1])
    pump(qapp, 10)
    r = lib.requests[1]
    nr = lib.process_row(r)
    assert cp._pre_band is not None and cp._post_band is not None
    assert np.allclose(cp._pre_band.getRegion(), nr.pre_window) and np.allclose(cp._post_band.getRegion(), nr.post_window)
    assert cp._pre_band.movable
    e0 = nr.e0
    cp._post_band.setRegion((e0 + 10.0, e0 + 30.0))
    cp._post_band.sigRegionChangeFinished.emit(cp._post_band)
    pump(qapp, 10)
    assert r.post == pytest.approx((10.0, 30.0), abs=0.01)
    assert cp.post_lo.value() == pytest.approx(10.0, abs=0.01)  # the boxes follow the drag
    ui = cp.window().session._ui
    assert ui.undo() and lib.requests[1].post == (15.0, 35.0)   # one undo step (undo rebuilds the rows)


def test_the_top_axis_reads_energy_minus_e0(cp, qapp):
    cp._select([0])
    pump(qapp, 10)
    nr = cp.lib.process_row(cp.lib.requests[0])
    ax = cp.e0_axis
    assert cp.diag.getPlotItem().getAxis("top") is ax and ax.isVisible()
    assert ax.e0 == pytest.approx(nr.e0)
    levels = ax.tickValues(nr.e0 - 20, nr.e0 + 30, 600)
    major = levels[0][1]
    assert any(abs(v - nr.e0) < 1e-9 for v in major)            # a tick at E0, labelled 0
    labels = ax.tickStrings(major, 1.0, levels[0][0])
    assert "0" in labels and any(t.startswith("−") for t in labels)
    cp.table.clearSelection()
    pump(qapp)
    assert not ax.isVisible()


def test_easy_mode_shows_the_bands_without_dragging(cp, qapp):
    from aurora.app import mode
    mode.set_advanced(False)
    cp._select([0])
    cp._draw_diagnostics()
    pump(qapp)
    assert cp._pre_band is not None and not cp._pre_band.movable
