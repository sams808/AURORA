"""The guide for AI assistants (aurora/resources/docs/AI_GUIDE.md) stays true: its Python example runs on the demo
beamtime and prints what the guide says it prints, the numbers it quotes are the code's, `aurora ai-guide` prints it
and the Help menu lists it."""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
GUIDE = ROOT / "aurora" / "resources" / "docs" / "AI_GUIDE.md"


def guide() -> str:
    return GUIDE.read_text(encoding="utf-8")


def example() -> str:
    blocks = re.findall(r"```python\n(.*?)```", guide(), flags=re.S)
    assert len(blocks) == 1, "the guide has one Python example"
    return blocks[0]


def test_the_python_example_runs_on_the_demo_and_prints_what_the_guide_says(tmp_path):
    from aurora.core import testdata
    root = tmp_path / "beamtime"
    testdata.write_demo(root)
    script = tmp_path / "example.py"
    script.write_text(example(), encoding="utf-8")
    env = {**__import__("os").environ, "PYTHONIOENCODING": "utf-8", "AURORA_SETTINGS_DIR": str(tmp_path / "settings"),
           "AURORA_LOG_DIR": str(tmp_path / "logs")}
    out = subprocess.run([sys.executable, str(script), str(root)], capture_output=True, text=True, encoding="utf-8",
                         env=env, cwd=ROOT, timeout=600)
    assert out.returncode == 0, out.stderr
    text = out.stdout
    said = re.search(r"Output on the demo \(([\d.]+)\):(.*?)`tests/test_ai_guide.py`", guide(), flags=re.S)
    assert said, "the guide states the example's output"
    claim = re.sub(r"\s+", " ", said.group(2))
    assert "5 pixels" in claim and "5 pixels" in text
    for name in ("CaF2", "LiF", "NaF"):
        c, u = re.search(rf"{name} ([\d.]+) ± ([\d.]+)", claim).groups()
        assert re.search(rf"{name}_F_K_ref: {c} \+/- {u}", text), (name, text)
    e0 = re.search(r"E0 ([\d.]+) eV", claim).group(1)
    assert f"E0 {e0} eV" in text
    assert "flags []" in text and "no flags" in claim


def test_the_quoted_constants_are_the_codes():
    from aurora.core import constants as k
    text = re.sub(r"\s+", " ", guide())
    row =lambda names: re.search(rf"\| `{names}` \| ([^|]+) \|", text).group(1)      # noqa: E731
    assert row("SAT_TOP_CV`, `SAT_I0_VAR`, `SAT_RATE_RATIO").strip() == f"{k.SAT_TOP_CV:g}, {k.SAT_I0_VAR:g}, " \
                                                                        f"{k.SAT_RATE_RATIO:.1f}"
    assert row("DESPIKE_K`, `COHERENT_MIN_SDDS`, `EDGE_SPIKE_STEPS").strip() == \
        f"{k.DESPIKE_K:.1f}, {k.COHERENT_MIN_SDDS}, {k.EDGE_SPIKE_STEPS}"
    assert row("FEW_POINTS`, `I0_VARIES_FACTOR`, `BAD_POINT_FRACTION").strip() == \
        f"{k.FEW_POINTS}, {k.I0_VARIES_FACTOR:.1f}, {k.BAD_POINT_FRACTION:g}"
    assert row("I0_BAD_FRAC`, `I0_REF_WINDOW_EV`, `I0_LOW_FRAC").strip() == \
        f"{k.I0_BAD_FRAC:g}, {k.I0_REF_WINDOW_EV:g} eV, {k.I0_LOW_FRAC:g}"
    assert row("COUNT_RATE_PROBE_N").strip() == str(k.COUNT_RATE_PROBE_N)
    assert row("MIN_SPAN_EV").strip() == f"{k.MIN_SPAN_EV:g}"
    assert row("IN_PROGRESS_MIN").strip() == f"{k.IN_PROGRESS_MIN:g} min"
    assert row("N_SIGMA").strip() == f"{k.N_SIGMA:g}"


def test_the_quoted_defaults_are_the_codes():
    from aurora.core.compare import DEFAULT_POST, DEFAULT_PRE, TraceRequest
    from aurora.core.io.config import ScanSettings
    text = re.sub(r"\s+", " ", guide())
    r = TraceRequest(label="", signal="")
    assert r.norm == "larch" and r.flatten and r.e0_mode == "deriv" and r.e0_smooth == 1.5
    assert f"pre ({DEFAULT_PRE[0]:g}, {DEFAULT_PRE[1]:g}) and post ({DEFAULT_POST[0]:g}, {DEFAULT_POST[1]:g}) eV" \
        .replace("-", "−") in text
    s = ScanSettings()
    assert s.fluo_norm == s.tey_norm == "i0jump" and s.k == 6.0 and s.i0_source == "own" and s.ipfy_mode == "ratio"
    assert s.despike_mode == "classic" and '`despike_mode="classic"` as its dataclass default' in text


def test_the_version_is_the_packages():
    import aurora
    assert f"Describes: AURORA {aurora.__version__}." in guide()


def test_aurora_ai_guide_prints_it(capsys):
    from aurora.cli import main
    assert main(["ai-guide"]) == 0
    assert capsys.readouterr().out.startswith("# AURORA guide for AI assistants")
    assert main(["ai-guide", "--path"]) == 0
    assert Path(capsys.readouterr().out.strip()) == GUIDE


def test_it_is_in_the_help_menu_and_llms_txt():
    from aurora.app.help import DOCS
    assert "AI_GUIDE.md" in [d[0] for d in DOCS]
    llms = (ROOT / "llms.txt").read_text(encoding="utf-8")
    assert "aurora/resources/docs/AI_GUIDE.md" in llms


@pytest.mark.parametrize("name", ["CITATION.cff", ".zenodo.json"])
def test_the_citation_metadata_names_this_version_and_the_authors(name):
    import json
    import aurora
    text = (ROOT / name).read_text(encoding="utf-8")
    assert "0009-0001-9301-2566" in text and "0000-0002-3760-5914" in text
    if name == ".zenodo.json":
        meta = json.loads(text)
        assert [c["name"] for c in meta["creators"]] == ["Soudani, Sami", "Bussey, John", "McCloy, John S."]
        assert meta["license"] == "MIT"
    else:
        assert re.search(rf"^version: {re.escape(aurora.__version__)}$", text, flags=re.M)
        assert re.search(r"family-names: McCloy\s+given-names: John S\.", text)
