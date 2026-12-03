"""The XRF window per holder (plate) or for every holder (request of 2026-12-03): 'apply to' this sample, every sample
on this holder, or every holder; the wider scopes rewrite the existing samples of the edge in one undo step and keep a
rule for the samples drawn later, so each holder can keep its own window or all share one."""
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
    mode.set_advanced(True)
    w = MainWindow()
    w.resize(1400, 900)
    w.show()
    w.home.set_project(Project.discover(testdata.make_fake_project(tmp_path / "beamtime", n_holders=2,
                                                                   spans_edge=True)))
    pump(qapp)
    yield w
    w.jobs.cancel_all()
    w.jobs.wait_idle(20000)
    mode.set_advanced(False)
    w.session._save_timer.stop()
    w.library._timer.stop()
    w.close()


def zone_on(win, qapp, stack_name):
    """A zone over the whole stack, drawn on its holder; returns (holder key, zone, sid)."""
    ses = win.session
    sid = ses.stack_id(ses.project.find(stack_name))
    ses.set_holder(ses.holder_of_stack(sid))
    ses.select_stack(sid)
    sd = ses.stack(sid)
    x0, x1, y0, y1 = sd.bbox
    z = ses.new_zone()
    with ses.edit("draw", merge=False):
        z.rects.append([x0, x1, y0, y1])
    pump(qapp)
    return ses.current_holder, z, sid


def roi_of(win, holder, zone_id, sid):
    hz = win.session.zones.holders[holder]
    z = next(z for z in hz.zones if z.id == zone_id)
    return z.settings[sid].roi


def test_every_sample_on_this_holder_then_every_holder(win, qapp):
    ses, rd = win.session, win.reduce
    ses.undo_clock = lambda: 1e9
    hb, zb, sidb = zone_on(win, qapp, testdata.STACK2)
    ha, za, sida = zone_on(win, qapp, testdata.STACK)
    assert ha != hb
    za2 = ses.new_zone()
    with ses.edit("draw 2", merge=False):
        za2.rects.append(list(za.rects[0]))
    pump(qapp)
    win.show_perspective("reduce")
    ses.select_zone(za.id)
    pump(qapp)
    edge = rd._edge_key(ses.stack(sida))
    w1 = {"sdd1": [61, 75], "sdd2": [62, 76], "sdd3": [60, 74], "sdd4": [63, 77]}
    before_b = roi_of(win, hb, zb.id, sidb)
    ses.undo_clock = lambda: 2e9
    rd._window_committed({"line": "F Kα", "roi": w1, "scope": "holder"})
    pump(qapp)
    assert roi_of(win, ha, za.id, sida) == w1 and roi_of(win, ha, za2.id, sida) == w1      # every sample of A
    assert roi_of(win, hb, zb.id, sidb) == before_b                                       # B keeps its own
    names = [r["name"] for r in ses.zones.rules]
    assert f"XRF window for {edge} on {ha}" in names and "every sample on" in rd.status_label.text()
    # every holder: B too, and the holder rules of the edge give way to one beamtime rule
    w2 = {"sdd1": [58, 80], "sdd2": [58, 80], "sdd3": [58, 80], "sdd4": [58, 80]}
    ses.undo_clock = lambda: 3e9
    rd._window_committed({"line": "F Kα", "roi": w2, "scope": "project"})
    pump(qapp)
    assert roi_of(win, hb, zb.id, sidb) == w2 and roi_of(win, ha, za.id, sida) == w2
    assert [r["name"] for r in ses.zones.rules if r["name"].startswith("XRF window")] == [f"XRF window for {edge}"]
    # a holder can still have its own window after that: its rule comes after the beamtime one
    ses.select_zone(za.id)
    ses.undo_clock = lambda: 4e9
    rd._window_committed({"line": "F Kα", "roi": w1, "scope": "holder"})
    pump(qapp)
    assert roi_of(win, ha, za.id, sida) == w1 and roi_of(win, hb, zb.id, sidb) == w2
    # a sample drawn later on B takes the beamtime window, on A the holder's
    nb = None
    ses.set_holder(hb)
    ses.select_stack(sidb)
    pump(qapp)
    hb2, nb, _ = zone_on(win, qapp, testdata.STACK2)
    assert roi_of(win, hb2, nb.id, sidb) == w2
    # one undo step each: the last holder choice comes off, the beamtime window is back on A
    while ses.undo_stack.undoText() != f"set the XRF window of {edge} on every sample on {ha}":
        assert ses.undo()
    ses.undo()
    pump(qapp)
    assert roi_of(win, ha, za.id, sida) == w2


def test_the_scope_box_applies_the_shown_window(win, qapp):
    ses, rd = win.session, win.reduce
    ses.undo_clock = lambda: 1e9
    hb, zb, sidb = zone_on(win, qapp, testdata.STACK2)
    ha, za, sida = zone_on(win, qapp, testdata.STACK)
    win.show_perspective("reduce")
    ses.select_zone(za.id)
    pump(qapp, 10)
    card = rd.window_card
    assert [card.scope.itemText(i) for i in range(card.scope.count())] == \
        ["this sample", "every sample on this holder", "every holder"]
    shown = card.choice()
    ses.undo_clock = lambda: 2e9
    card.scope.setCurrentIndex(2)                   # every holder: the window shown goes everywhere now
    pump(qapp, 10)
    want = shown["roi"]
    assert roi_of(win, hb, zb.id, sidb) == want and roi_of(win, ha, za.id, sida) == want
    card.scope.setCurrentIndex(0)                   # back to this sample: nothing written
    pump(qapp)
    assert ses.undo_stack.undoText().endswith("every holder")
