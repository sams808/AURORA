"""The lists the user orders and prunes (the Check list, the Compare library), their undo, the sample numbers after a
delete, Add to Check in both modes and the wheel that never changes a field (requests of 2026-12-02)."""
import numpy as np
import pytest

pytest.importorskip("pyqtgraph")

from aurora.core import testdata  # noqa: E402
from aurora.core.model import Project  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    from aurora.app.main import create_app
    return create_app(["aurora-tests"])


def pump(app, n=5):
    for _ in range(n):
        app.processEvents()


@pytest.fixture
def win(qapp, tmp_path):
    from aurora.app import mode
    from aurora.app.main import MainWindow
    mode.set_advanced(False)
    w = MainWindow()
    w.resize(1400, 900)
    w.show()
    w.home.set_project(Project.discover(testdata.make_fake_project(tmp_path / "beamtime")))
    pump(qapp)
    yield w
    w.jobs.cancel_all()
    w.jobs.wait_idle(20000)
    mode.set_advanced(False)
    w.session._save_timer.stop()
    w.library._timer.stop()
    w.close()


def four_samples(win, qapp, queue=True):
    """Four zones side by side on the first stack, each sent to Check from Reduce."""
    ses = win.session
    proj = ses.project
    sid = ses.stack_id(proj.find(testdata.STACK))
    ses.set_holder(ses.holder_of_stack(sid))
    sd = ses.stack(sid)
    ses.select_stack(sid)
    x0, x1, y0, y1 = sd.bbox
    w = (x1 - x0) / 4
    zs = []
    for i in range(4):
        z = ses.new_zone()
        with ses.edit(f"draw {i}", merge=False):
            z.rects.append([x0 + i * w, x0 + (i + 1) * w, y0, y1])
        zs.append(z)
    if queue:
        win.show_perspective("reduce")
        pump(qapp)
        for z in zs:
            ses.select_zone(z.id)
            pump(qapp)
            assert win.reduce.add_to_check() == 1
            win.reduce.name_row.hide()
            win.reduce._naming = None
    return sid, zs


def labels_of(ck):
    return [r.zone.label for r in ck._rows]


# ----------------------------------------------------------------------------- pure helpers
def test_numbering_and_move_helpers():
    from aurora.app.session import next_sample_number, renumber_samples
    from aurora.app.widgets import moved_block, step_target
    from aurora.core.io.config import Zone
    zs = [Zone(id=1, label="zone 1"), Zone(id=3, label="NaF"), Zone(id=4, label="zone 4")]
    assert renumber_samples(zs) == 1 and [z.label for z in zs] == ["zone 1", "NaF", "zone 3"]
    assert next_sample_number(zs) == 4
    assert next_sample_number([Zone(id=1, label="zone 2")]) == 3        # an older session with a gap: never a clash
    assert step_target([1, 2], -1, 5) == 0 and step_target([0], -1, 5) is None
    assert step_target([1, 2], 1, 5) == 4 and step_target([4], 1, 5) is None
    assert moved_block([0, 1], 4, 4) == [2, 3] and moved_block([3], 0, 4) == [0]


# ----------------------------------------------------------------------------- Check list
def test_check_list_select_several_remove_move_and_undo(win, qapp):
    ses, ck = win.session, win.check
    four_samples(win, qapp)
    win.show_perspective("check")
    pump(qapp, 20)
    start = labels_of(ck)
    assert start == ["zone 1", "zone 2", "zone 3", "zone 4"]
    assert win.rail_buttons["check"].text() == "Check · 4"
    # several rows: Move up keeps them selected and together
    ck._select_rows([2, 3])
    pump(qapp)
    assert ck.remove_btn.text() == "Remove 2 selected" and ck.up_btn.isEnabled() and not ck.down_btn.isEnabled()
    ck.move_selected(-1)
    pump(qapp)
    assert labels_of(ck) == ["zone 1", "zone 3", "zone 4", "zone 2"] and ck.queue.selected_rows() == [1, 2]
    ses.undo_clock = lambda: 1e9                    # the next edit is a step of its own (no 1.5 s merge)
    # a drag of the first row to the end
    ck._queue_rows_moved([0], 4)
    pump(qapp)
    assert labels_of(ck) == ["zone 3", "zone 4", "zone 2", "zone 1"] and ck.queue.selected_rows() == [3]
    ses.undo_clock = lambda: 2e9
    # Delete on the table removes the selected rows in one step
    ck._select_rows([0, 1])
    ck.queue.setFocus()
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    QTest.keyClick(ck.queue, Qt.Key_Delete)
    pump(qapp)
    assert labels_of(ck) == ["zone 2", "zone 1"] and len(ses.check_queue) == 2
    assert win.rail_buttons["check"].text() == "Check · 2"
    ses.undo(); pump(qapp)
    assert labels_of(ck) == ["zone 3", "zone 4", "zone 2", "zone 1"]
    ses.undo(); pump(qapp)
    assert labels_of(ck) == ["zone 1", "zone 3", "zone 4", "zone 2"]
    ses.undo(); pump(qapp)
    assert labels_of(ck) == start
    ses.redo(); pump(qapp)
    assert labels_of(ck) == ["zone 1", "zone 3", "zone 4", "zone 2"]


def test_an_older_undo_never_puts_back_an_older_queue(win, qapp):
    """Only an edit that changed the queue carries it: undoing an edit that did not touch the list (a rename) leaves
    the list as it is."""
    ses, ck = win.session, win.check
    sid, zs = four_samples(win, qapp)
    win.show_perspective("check")                   # its first verdicts may untick a row (an edit of its own)
    pump(qapp, 20)
    ses.undo_clock = lambda: 1e9
    with ses.edit("rename zone 1"):
        zs[0].label = "alpha"
    pump(qapp)
    q = list(ses.check_queue)
    assert ses.undo_stack.undoText() == "rename zone 1"
    ses.undo(); pump(qapp)                          # the rename: the queue is untouched
    assert ses.check_queue == q and ses.zone(zs[0].id).label != "alpha"      # undo rebuilds the zone objects


def test_add_to_check_in_advanced_says_it_is_in_check_and_undoes(win, qapp):
    from aurora.app import mode
    ses, rd = win.session, win.reduce
    sid, zs = four_samples(win, qapp, queue=False)
    mode.set_advanced(True)
    win.show_perspective("reduce")
    ses.select_zone(zs[0].id)
    pump(qapp)
    assert rd.add_check_btn.isVisible() and rd.add_check_btn.text() == "Add to Check"
    assert rd.add_to_check() == 1
    pump(qapp)
    assert rd.add_check_btn.text() == "✓ In Check" and not rd.add_check_btn.isEnabled()
    assert rd.next_link.isVisible() and "1 spectrum waiting" in rd.next_link.toolTip()
    assert win.rail_buttons["check"].text() == "Check · 1"
    ses.undo(); pump(qapp)                          # Ctrl+Z takes it off the list again
    assert ses.check_queue == [] and rd.add_check_btn.text() == "Add to Check"
    assert win.rail_buttons["check"].text() == "Check"


# ----------------------------------------------------------------------------- sample numbers
def test_delete_renumbers_the_default_names_and_takes_its_rows_off_the_list(win, qapp):
    ses, rd = win.session, win.reduce
    sid, zs = four_samples(win, qapp)
    zs[2].label = "NaF"
    ses.delete_zone(zs[1].id)
    pump(qapp)
    hz = ses.holder_zones()
    assert [(z.id, z.label) for z in hz.zones] == [(1, "zone 1"), (3, "NaF"), (4, "zone 3")]
    assert [rd.zone_list.item(i).text().split("  ")[:2] for i in range(rd.zone_list.count())] == \
        [["1", "sample 1"], ["2", "NaF"], ["3", "sample 3"]]
    assert all(it.zone_id != zs[1].id for it in ses.check_queue) and len(ses.check_queue) == 3
    assert ses.new_zone().label == "zone 4"
    ses.undo(); ses.undo(); pump(qapp)
    assert [(z.id, z.label) for z in ses.holder_zones().zones] == [(1, "zone 1"), (2, "zone 2"), (3, "NaF"),
                                                                    (4, "zone 4")]
    assert len(ses.check_queue) == 4


# ----------------------------------------------------------------------------- Compare
def add_rows(lib, n=4):
    E = np.linspace(680, 720, 81)
    for k in range(n):
        lib.add_traces(f"s{k}", E, 1 / (1 + np.exp(-(E - 695 - k))), None, source="test")


def test_compare_move_remove_highlight_and_ctrl_z(win, qapp):
    lib, cp, ui = win.library, win.compare, win.session._ui
    add_rows(lib)
    win.show_perspective("compare")
    pump(qapp)
    labs = lambda: [r.label for r in lib.requests]          # noqa: E731
    before = labs()
    cp._select([2, 3])
    pump(qapp)
    assert cp.op_buttons["Remove"].text() == "Remove 2 selected"
    cp.move_selected(-1)
    assert labs() == ["s0", "s2", "s3", "s1"] and cp.selected_rows() == [1, 2]
    cp._rows_moved([0], len(lib.requests))
    assert labs() == ["s2", "s3", "s1", "s0"] and cp.selected_rows() == [3]
    widths = {i: it.opts["pen"].widthF() for i, (it, _c, _s) in cp._curves.items()}
    assert widths[3] > widths[0]                    # the selected row's curve stands out
    cp._select([0, 1])
    cp._remove_rows()
    assert labs() == ["s1", "s0"] and "removed" in cp.message.text()
    assert ui.undo_action.isEnabled() and "Compare" in ui.undo_action.text()
    assert ui.undo() and labs() == ["s2", "s3", "s1", "s0"]           # the removal
    assert ui.undo() and labs() == ["s0", "s2", "s3", "s1"]           # the drag
    assert ui.undo() and labs() == before                             # Move up
    assert ui.redo() and labs() == ["s0", "s2", "s3", "s1"]
    # on another page Ctrl+Z is the session's again: the library stays as it is
    win.show_perspective("check")
    pump(qapp)
    now = labs()
    ui.undo()
    assert labs() == now


def test_compare_rename_undo_restores_the_label_of_the_spectrum(win, qapp):
    lib, ui = win.library, win.session._ui
    add_rows(lib, 2)
    win.show_perspective("compare")
    pump(qapp)
    assert lib.rename("s0", "alpha")
    assert lib.spectrum_of(lib.requests[0]) is not None
    ui.undo()
    assert [r.label for r in lib.requests] == ["s0", "s1"]
    assert lib.spectrum_of(lib.requests[0]) is not None and lib.spectrum_of(lib.requests[0]).label == "s0"


# ----------------------------------------------------------------------------- the wheel
def test_the_wheel_never_changes_a_field(win, qapp):
    from PySide6.QtCore import QPoint, QPointF, Qt
    from PySide6.QtGui import QWheelEvent
    from PySide6.QtWidgets import QApplication
    from aurora.app import mode
    mode.set_advanced(True)
    win.show_perspective("compare")
    pump(qapp)
    for field, start in ((win.compare.default_shift, 0.0), (win.compare.spacing, win.compare.spacing.value())):
        field.setValue(start)
        for dy in (120, -120):
            ev = QWheelEvent(QPointF(4, 4), QPointF(field.mapToGlobal(QPoint(4, 4))), QPoint(0, 0), QPoint(0, dy),
                             Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False)
            QApplication.sendEvent(field, ev)
        assert field.value() == start
    win.show_perspective("reduce")
    pump(qapp)
    cb = win.reduce.map_mode
    i0 = cb.currentIndex()
    ev = QWheelEvent(QPointF(4, 4), QPointF(cb.mapToGlobal(QPoint(4, 4))), QPoint(0, 0), QPoint(0, -120),
                     Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False)
    QApplication.sendEvent(cb, ev)
    assert cb.currentIndex() == i0
