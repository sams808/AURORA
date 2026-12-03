"""Report contents (request of 2026-12-03): the general report (every spectrum ticked Looks OK) or a finalized report,
only the spectra in Compare that come from a sample (sent from Reduce, or saved from Check)."""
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
    w.home.set_project(Project.discover(testdata.make_fake_project(tmp_path / "beamtime", spans_edge=True)))
    pump(qapp)
    yield w
    w.jobs.cancel_all()
    w.jobs.wait_idle(20000)
    w.session._save_timer.stop()
    w.library._timer.stop()
    w.close()


def two_samples(win, qapp):
    ses = win.session
    sid = ses.stack_id(ses.project.find(testdata.STACK))
    ses.set_holder(ses.holder_of_stack(sid))
    ses.select_stack(sid)
    sd = ses.stack(sid)
    x0, x1, y0, y1 = sd.bbox
    zs = []
    for i in range(2):
        z = ses.new_zone()
        with ses.edit(f"draw {i}", merge=False):
            z.rects.append([x0 + i * (x1 - x0) / 2, x0 + (i + 1) * (x1 - x0) / 2, y0, y1])
            z.label = f"sample{i}"
        zs.append(z)
    pump(qapp)
    return sid, zs


def test_the_core_keeps_only_the_given_spectra(win, qapp, tmp_path):
    from aurora.core.report import ReportBuilder, plan
    ses = win.session
    sid, zs = two_samples(win, qapp)
    hk = ses.current_holder
    general = ReportBuilder(ses.project, ses.zones, tmp_path / "r", stacks=dict(ses._stacks))
    assert sorted(e.zone.id for e in general.collect()) == [zs[0].id, zs[1].id]
    fin = ReportBuilder(ses.project, ses.zones, tmp_path / "r", stacks=dict(ses._stacks), only={(hk, zs[1].id, sid)})
    entries = fin.collect()
    assert [e.zone.id for e in entries] == [zs[1].id] and fin.not_included == []
    assert fin.scope_slug().endswith("_finalized") and "finalized: only the 1 spectrum in Compare" in fin.scope_text()
    p = plan(ses.project, ses.zones, holders=None, stacks=dict(ses._stacks), only={(zs[1].id, sid)})
    assert [pz.zone_id for pz in p.zones] == [zs[1].id]
    assert not [f for f in p.findings if f.kind in ("uncovered_stack", "no_settings", "sheet_row_no_zone")]


def test_the_report_page_offers_both_and_reads_compare(win, qapp):
    ses, rd, rp = win.session, win.reduce, win.report
    sid, zs = two_samples(win, qapp)
    win.show_perspective("reduce")
    ses.select_zone(zs[0].id)
    pump(qapp, 10)
    assert rd.send_to_compare() >= 1                # sample0 only goes to Compare
    win.show_perspective("report")
    pump(qapp, 10)
    assert [rp.contents_choice.itemText(i) for i in range(rp.contents_choice.count())] == \
        ["General: every spectrum ticked Looks OK", "Finalized: only the spectra in Compare"]
    assert rp.scope()["only"] is None
    rp.contents_choice.setCurrentIndex(1)
    pump(qapp)
    keys, other = rp.finalized_keys()
    assert {(z, s) for _h, z, s in keys} == {(zs[0].id, sid)} and other == []
    assert rp.scope()["only"] == keys
    assert "Finalized report: only the 1 spectrum in Compare" in rp.scope_line.text()


def test_files_saved_from_check_are_recognised(win, qapp, tmp_path):
    from aurora.core import export
    ses = win.session
    sid, zs = two_samples(win, qapp)
    hk = ses.current_holder
    sd = ses.stack(sid)
    z = zs[1]
    st = z.settings[sid]
    out = tmp_path / "processed" / "reduced" / "sample1"
    files = export.write_john(zone=z, sid=sid, stack=sd, settings=st, out_dir=out, label="sample1",
                              project=ses.project, scan=ses.scan_of(sid), survey_h5=None, overwrite=True,
                              good_curve=None, holder=hk)
    win.library.add_folder(out)
    pump(qapp)
    keys, other = win.library.finalized_keys()
    assert (hk, z.id, sid) in keys and other == [], (keys, other, [p.name for p in files])
    win.library.add_traces("CaF2 reference", sd.E, sd.E * 0 + 1.0, None, source="refs/CaF2.csv")
    keys2, other2 = win.library.finalized_keys()
    assert keys2 == keys and other2 == ["CaF2 reference"]
