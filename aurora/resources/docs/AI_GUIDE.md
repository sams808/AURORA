# AURORA guide for AI assistants

This file is written for an AI system that reads the AURORA repository, answers questions about AURORA, helps a person
use it, or drives it (GUI, command line or Python). It states what AURORA does, every parameter with its default,
what it does not do, and what has to be checked to obtain accurate spectra. People are better served by the User
guide, the Manual and the Tutorials (Help menu).

- Describes: AURORA 0.4.7. The Python package is `aurora` (distribution `aurora-sgm`).
- Get this file: `aurora ai-guide` prints it, `aurora ai-guide --path` prints where it is. In the repository it is
  `aurora/resources/docs/AI_GUIDE.md`; `llms.txt` at the repository root points here.
- Order of authority when sources disagree: the code, then this guide, then MANUAL.md. Section 17 lists the known
  places where MANUAL.md and the code differ.
- Units: energies in eV, stage positions in mm (PSF widths in µm), SDD channels as integer indices 0–255. A channel
  window is written `[lo, hi)`: `hi` is excluded. The GUI shows the same window as "from lo to hi − 1".
- Placeholders are written in backticks, for example `<day>_<scan>`.

## 1. What AURORA is, and what it is not

AURORA analyses the soft X-ray spectromicroscopy data of the SGM beamline (11ID-1, ambxas endstation) at the
Canadian Light Source (CLS). An SGM measurement is a set of maps:

- a survey: one map of the sample holder at one energy, with an XRF spectrum (256 channels) per pixel on each of four
  silicon drift detectors (SDD1–SDD4), plus I0 and TEY per pixel;
- a stack: the same kind of map repeated at every energy of an edge scan.

From these, AURORA:

1. finds the days, holders, surveys and stacks of a beamtime folder (Home);
2. shows the survey as a map and lets the user draw zones (sample areas) on it (Survey);
3. turns each zone into XANES spectra per stack: partial fluorescence yield (PFY) per SDD and their sum, inverse
   partial fluorescence yield (IPFY), total electron yield (TEY), all divided by I0 and normalised (Reduce);
4. checks those spectra: detector saturation, high count rate, I0 validity, four-detector agreement, spikes (Check);
5. compares, normalises, aligns by hand and fits them: LCF, PCA, MCR-ALS, ITFA, peak decomposition (Compare, Fit);
6. builds XRF and elemental maps, RGB composites, pixel clustering and PyMca exports (Maps, Advanced mode only);
7. writes reports: a PDF organised by sample group, figures (PNG + SVG) and one CSV per zone and scan (Report).

AURORA is not: an EXAFS program (no k-space, no background spline, no Fourier transform); a self-absorption
correction program; a dead-time correction program; an energy-calibration program for the monochromator; a general
reader of other beamlines' formats. Section 15 lists every limitation found in the code.

Lineage: AURORA is version 2 of John Bussey's SGM XAS GUI (Washington State University), based on James J. Dynes'
SGM_Beamline_Analysis Jupyter notebooks (Canadian Light Source), and adds the beamtime reporting pipeline
(sgm_report) of Sami Soudani (Washington State University). Its CSV and settings files stay readable by the SGM XAS
GUI. No notebook code is included in AURORA.

## 2. The data model

```
beamtime folder (project)
└─ day (raw/YYYY-MM-DD/)
   └─ holder            one survey + the stacks measured after it (a holder can continue on a later day)
      ├─ survey          1 energy, n points, 4 SDDs x 256 channels + I0 + TEY per point
      └─ stack           nE energies, n_pix pixels, the same per energy
zone (belongs to a holder; drawn in mm, so it covers every stack of that holder)
└─ zone x scan settings  one ScanSettings per (zone, stack): detectors, line, normalisation, de-spike, I0 source...
   └─ spectrum           sums over the zone's pixels -> de-spike -> / I0 -> normalisation
```

- Scan id (`sid`): `<day>_<scan folder>`. Settings and pixel memberships are keyed by it.
- Holder key: the holder name, or `<name>_<day>` when the name occurs more than once in the beamtime. Two holders
  with the same name on the same day get the same key, and one hides the other in reports: give such surveys
  distinct names.
- A zone is geometry (rectangles, painted squares, polygons, and their erase forms, all in mm). Its pixels are
  recomputed for every complete stack of the holder from each stack's own coordinates. Because zones are shared by
  position, AURORA assumes the sample did not move between the stacks of a holder; nothing checks this.

## 3. Input: what a beamtime folder must contain

### 3.1 What can be opened

`Project.discover(path)` (also File > Open, and `aurora <path>`) accepts:

| Path given | Result |
|---|---|
| a folder with `raw/` | the beamtime; day folders are the `YYYY-MM-DD` children of `raw/`, then other children that hold scan folders |
| a folder named `raw` | its parent is the beamtime |
| a `YYYY-MM-DD` folder, or a scan folder, or a scan's `.h5` | that day only (the other days are listed as left out); a scan folder inside a loose folder opens the whole loose folder |
| a loose folder whose children are scan folders (SGM XAS GUI style) | its own root; each scan is dated from its `.h5` (`file_creation_timestamp_iso`, else a date in the file name, else the folder name), so it can hold several days; `.aurora/` is written inside it |
| a folder whose `YYYY-MM-DD` children hold scans, without `raw/` | its own raw root |

Refused: archives (`.zip .7z .rar .tar .gz .tgz .bz2 .xz`: extract first), a single `.bin` or `.csv` of a scan, any
other folder ("not a project folder").

### 3.2 Raw layout (the bluesky layout of SGM; read only)

- Scan folder kind: name ends `_survey` → survey, `_stack` → stack; otherwise the `plan_name` attribute of the `.h5`
  decides; anything else is listed as "other" and never reduced.
- Stack: one sub-folder per energy, named `..._<integer>_<decimals>eV` (`685_25eV` = 685.25 eV). The energy comes from
  that folder name, not from the `.h5`.
- Each energy folder (and a survey folder itself) holds `mcc_flyer_0.csv` (comma-separated, 8 columns) and
  `sdd1_0.bin` … `sdd4_0.bin` (uint32, little-endian, 256 channels = 1024 bytes per pixel).
- `mcc_flyer_0.csv` columns (0-based): 0 = I0 (Au mesh upstream of the KB mirrors), 1 = photodiode, 2 = aux,
  3 = TEY (sample current), 4–7 unused. I0 = column 0 and TEY = column 3 are fixed in the code: no setting chooses
  another channel, and the photodiode is used only by the I0 explorer.
- `.h5`: `hexapod_waves/x`, `hexapod_waves/y` (mm, the pixel positions); attributes `stack_metadata/energies`,
  `scan_name`, `plan_name`, `scan_metadata/energy` (survey), root `file_creation_timestamp_iso`.
- Pixel count of an energy = the minimum over the mcc file and the four SDD files; a shorter file marks the map
  incomplete.

### 3.3 Grouping and status

- Scans are ordered by (day, folder name; folder names start with HHMMSS). A survey starts a holder; a survey of the
  same holder name re-taken the same day before any stack replaces the earlier one; a stack joins the last holder,
  even one from an earlier day.
  Stacks before any survey go to holder "unknown".
- Stack status: `empty` (no energy folder); `test` (a test name, or an energy span under 5 eV); fewer energy folders
  than planned → `in_progress` if the newest of the last three changed less than 25 min ago, else `aborted`;
  otherwise `complete`. Only `complete` stacks give spectra.
- Test names: anywhere in the name `photodiode`, `i0_test`/`i0test`, `beam_test`/`beamtest`; or a label that is
  exactly `dark`, `diode` or `i0` (optionally followed by `_N`). A bare "test" in a name does not make a test scan.
- Home's right-click can force a scan to `sample` or `test` (saved in the session as `kind_override`).
- Holder name: the survey's `scan_name` (else folder name) without the time, `_survey` and a `plate` prefix/suffix.
- Edge of a stack: read from the name (element name or symbol + shell; glued K forms for C N O F Na Mg Al Si) and
  kept when its xraydb energy lies within the scan range ± 30 eV; otherwise the edge most stacks of the beamtime name
  in that range; otherwise the edge whose energy lies in the range (K for Z 3–20, then L, M, N families). An inferred
  edge carries a note.

### 3.4 Configuration files (all optional; problems are listed, never fatal)

| File | Where | Content | When missing |
|---|---|---|---|
| `sdd_calibration.json` | `config/`, else `../SGM_Beamline_Analysis-main/sdd_calibration.json` next to the beamtime | `{"sddN": {"gain": eV per channel, "offset": eV}}`, linear `E = gain·ch + offset` | nominal 10 eV/channel, offset 0 |
| `roi_bins.json` | `config/` | fixed emission windows `{line: {"sdd1": [lo, hi), …}}`, optional `line_ev`, `_meta.n_sigma` | no fixed lines: windows are computed (section 6.3) |
| `plate_layout.json` | `config/` | holders, plate positions, sample names, groups of the grid of zones | grid labels from the sample sheet or numbers |
| `naming.json` | `config/` | `{"label_suffix_words": [...]}`: extra words stripped from the end of scan names | only the built-in plan words |
| sample sheet | a `*.csv` directly in the beamtime folder: the one chosen with File > Choose sample sheet…, else one with sample and holder columns (a name containing "sample" preferred), else the first with a sample column | columns found by name (below) | labels typed by hand |
| `processed/<day>/summary.json` | sgm_report output | per-scan mode, saturated SDDs, bad I0, dropped scans | no sgm_report flags |
| `zones_all.json` | anywhere; File > Import | zones of the browser zone tool (v1) or of AURORA | — |

Sample sheet: UTF-16 (BOM), UTF-8, cp1252 or latin-1; delimiter `,` unless `;` or tab is more frequent; the header is
the first of the first five lines with a sample column. Column names (case, spaces and punctuation ignored): sample =
`sample id, sample, sample name, name, label, id`; holder = `holder, plate, final plate#, plate #, mount`; group =
`group, sample group, series`; composition = `composition, formula`; notes = first header starting `note` or
`comment`; every header containing `edge` is an edge column (a yes-mark under it means that edge).

All JSON is read as UTF-8 with or without BOM.

## 4. What AURORA writes, and what it never writes

- Raw data are never written. `aurora.core.io.safety.assert_writable` refuses any path under a `raw` folder that holds
  day folders or scan folders (a `*_survey` / `*_stack` folder, or a folder holding an `.h5`), directly or one level
  down, and any path under the folders listed in `AURORA_PROTECT_DIRS` (separated by `os.pathsep`). Every cache,
  session, export and lock write goes through it.
- A beamtime that must stay untouched can be given a working folder (File > Choose a working folder…): AURORA then
  writes there (`<chosen>/<beamtime name>/`) and reads the beamtime, with one exception: Reduce > Save as fixed line
  writes the beamtime's own `config/roi_bins.json` (refused when the beamtime is protected). The command line ignores
  working folders.
- `.aurora/` (in the working folder, else the beamtime folder):
  - `session.json`: zones, settings, rules, good-I0 list, Check queue, UI state (schema 2); autosaved 800 ms after
    the last change, atomically; `session.json.bak`; `backups/session-YYYYmmdd-HHMMSS.json` (at most one per 10 min,
    the last 30 kept).
  - `session.lock`: one writer per beamtime. Refreshed every 120 s, stale after 600 s or when its process is dead on
    the same computer. A second AURORA opens the session read-only and names the holder of the lock.
  - `qc.json`: Check verdicts per scan. `library.json` + `library_spectra.npz`: the Compare list.
  - `cache/<day>/<scan>/`: `_reduced_cache.npz` (per-pixel window sums), `_emission_cache.npz` (summed XRF
    spectra), `_xrf_windows/`, `_count_rate.json`, `_mcc_curves.json`, `hypercube-<hash>/` (Maps).
- Other outputs: `processed/reduced/<sample>/` (Check → Save ticked), `reports/aurora/<YYYY-mm-dd_HHMM>_<scope>/`,
  `config/roi_bins.json` (Save as fixed line; the previous file is kept as `roi_bins.backup-<time>.json`).
- Caches are rebuilt when the windows, energy count, pixel count or the newest energy-folder time changes. An
  sgm_report cache (`processed/<day>/<scan>/_reduced_cache.npz`) made with other windows is still used, with a note;
  File > Re-reduce replaces it with AURORA's own reduction.
- Session, `qc.json`, library, locks, manifests and exports are written atomically (temporary file, fsync, replace);
  caches and reports are built in a temporary file or folder and renamed; the small `_count_rate.json` and
  `_mcc_curves.json` caches are written directly.

## 5. Interfaces

### 5.1 GUI perspectives and modes

Home (beamtime, days, holders, scans, status, flags) · Survey (maps, zones) · Reduce (per-zone spectra and per-scan
settings) · Check (verdicts, the list of spectra to check, saving) · Compare (normalisation, plots, export) · Fit (LCF,
PCA, MCR-ALS, ITFA, peaks) · Maps (Advanced only) · Report.

AURORA starts in Easy mode; View > Advanced (Ctrl+Shift+A, ⌘⇧A on macOS) shows every control. Switching mode never
changes a value. Easy fixes these defaults:

| Area | Easy defaults |
|---|---|
| zone × scan | all four SDDs except saturated ones; line = the holder's main line; despike on, coherent, k = Settings value (6); TEY on; fluo and TEY normalisation = Settings (i0jump); I0 own, or the good-I0 mean when I0 is flagged invalid; pre/post automatic |
| Compare | larch normalisation, pre (−20, −5) eV and post (15, 35) eV from E0, flatten on, E0 = derivative maximum, spacing 0.6 |
| Fit | LCF, sum to 1, no negative weights, bootstrap 200 |
| Report | final preset: 600 dpi, Appendix A and B |

Undo: Ctrl+Z / Ctrl+Y act on the session (zones, settings, the Check list). While Compare is shown they act on the
Compare list instead (its own history, 100 steps).

### 5.2 Command line

`aurora` (Windows console twin: `aurora-cli.exe`). Exit code 0 on success, 1 on a command error (a user error prints
one line and the log path), 2 on a command-line usage error, 130 on Ctrl+C; `--selftest` returns the number of failed
checks. `-v`/`--verbose` prints log messages.

| Command | Does |
|---|---|
| `aurora` / `aurora gui [path]` / `aurora <folder or .h5>` | opens the window |
| `aurora project <path>` | lists calibration, fixed ROI bins, sample sheet, configuration problems, then per day the holders and scans (time, kind, status, edge, energy range, pixels, name, flags) |
| `aurora scan <scan folder or .h5>` | kind, status, edge, energies, points, the `stack_metadata` (stack) or `scan_metadata` (survey) attributes cut at 120 characters, the shapes of the first energy's files |
| `aurora report <project>` | builds the report headless (section 13) |
| `aurora demo <folder>` | writes the synthetic demo beamtime (new or empty folder only) |
| `aurora ai-guide [--path]` | prints this guide, or its path |
| `aurora --selftest [--out FILE] [--platform offscreen or native] [--keep] [--no-gui]` | deep self-test in a temporary folder; exit code = number of failed checks (at most 255) |
| `aurora --distcheck` | short smoke test of an installation |
| `aurora --version` | the version |

`aurora report` options: `--zones FILE` (default `<project>/.aurora/session.json`), `--out DIR` (default
`<project>/reports/aurora`), `--title`, `--groups ...`, `--holders ...`, `--days YYYY-MM-DD ...`,
`--preset final|draft`, `--author` (`''` = none), `--no-appendix`, `--no-maps`, `--dpi N`. Put `--out` after
`report`: written before it, it is taken as the self-test option and lost.

### 5.3 Settings (Settings dialog; stored by Qt, or in `<dir>/aurora.ini` when `AURORA_SETTINGS_DIR` is set)

| Key | Default | Effect |
|---|---|---|
| `appearance` | system | system, light or dark |
| `text_size` | normal | normal 13 px, large 15 px, larger 17 px |
| `report_author` | empty | empty = the system account's full name at build time |
| `open_last_project` | true | reopen the last beamtime |
| `advanced_mode` | false | start in Easy mode |
| `update_check` | false | opt-in check of GitHub releases, at most once per 24 h |
| `show_guide` | true | the Easy getting-started strip |
| `despike_k` | 6.0 | default de-spike threshold k (1–50), Advanced |
| `fluo_norm`, `tey_norm` | i0jump | default normalisations of new zone settings, Advanced |
| `map_colormap` | viridis | viridis, magma, inferno, plasma or cividis, Advanced |
| `reference_dir` | empty | folder behind Compare > References…, Advanced |

Environment variables: `AURORA_SETTINGS_DIR` (settings file folder; use it in tests and scripts so the user's real
settings are not touched), `AURORA_LOG_DIR` (logs; default the platform log folder; `aurora.log` rotates 2 MB × 3,
plus `faults.log`), `AURORA_CACHE_DIR` (hypercube cache when the beamtime is read-only), `AURORA_PROTECT_DIRS`
(extra read-only folders), `AURORA_UPDATE_URL`. AURORA sets `HDF5_USE_FILE_LOCKING=FALSE` (if unset), so a file
still being written by the beamline can be read.

### 5.4 Python (headless, no Qt)

`aurora.core` does not import Qt. This example was run on the demo beamtime (`aurora demo <folder>`) and gives the
result printed below it; use it as the pattern for scripted analysis.

```python
import sys
from pathlib import Path
import numpy as np
from aurora.core.model import Project
from aurora.core.stack import StackData
from aurora.core.io.config import Zone, ScanSettings
from aurora.core.zones import members, zone_traces
from aurora.core.lines import main_line, edge_energy
from aurora.core.compare import Spectrum, TraceRequest, load_spectra, process
from aurora.core.fit import lcf

root = Path(sys.argv[1])                          # a folder written by: aurora demo <folder>
proj = Project.discover(root)
holder = proj.days[0].holders[0]                  # days -> holders (a survey and the stacks measured after it)
scan = holder.stacks[0]                           # complete stacks only
sd = StackData.load(proj, scan)                   # a matching cache (sgm_report's, then AURORA's), else from raw
x0, x1, y0, y1 = sd.bbox                          # mm
zone = Zone(id=1, label="left half", rects=[[x0, (x0 + x1) / 2, y0, y1]])
pix = np.flatnonzero(members(zone, sd.x, sd.y, sd.pitch))
st = ScanSettings(line=main_line(sd.labels, sd.edge), fluo_norm="i0", despike_mode="coherent")
tr = zone_traces(sd, pix, st)                     # tr.sum = sum of the ticked SDDs / I0, de-spiked
print(scan.name, sd.edge, len(pix), "pixels;", st.line, ";", "; ".join(tr.notes))

edge_ev = edge_energy(*sd.edge)
req = TraceRequest(label="", signal="")           # larch: pre (-20, -5), post (15, 35) eV from E0, flatten, E0 = deriv
target = process(Spectrum("left half", "fluo", tr.E, tr.sum), req, edge_ev)
refs = [s for p in sorted((root / "references").glob("*.csv")) for s in load_spectra(p)[:1]]
comps = [(s.E, process(s, req, edge_ev).y) for s in refs]
res = lcf((tr.E, target.y), comps, fit_range=(edge_ev - 15, edge_ev + 35), sum_to_one=True, bootstrap=200)
print(f"E0 {target.e0:.2f} eV; {res.method}, sigma from {res.sigma_source}")
for s, c, u in zip(refs, res.coefficients, res.uncertainties):
    print(f"  {s.label}: {c:.3f} +/- {u:.3f}")
print(f"R-factor {res.r_factor:.2e}, reduced chi2 {res.redchi:.2f}, flags {res.flags}")
```

Output on the demo (0.4.5): 5 pixels, line F Kα, E0 695.71 eV, CaF2 0.447 ± 0.012, LiF 0.301 ± 0.012,
NaF 0.252 ± 0.011, R-factor 6.07e-04, reduced χ² 2.23, no flags. `tests/test_ai_guide.py` runs this code block.

Notes for scripts: `ScanSettings()` has `despike_mode="classic"` as its dataclass default while the app creates
`coherent`; set it explicitly. `zone_traces` returns None for a zone without pixels. Settings saved by the app are in
`.aurora/session.json` (`aurora.core.io.config.ZonesFile` reads it).

## 6. From pixels to a spectrum (Reduce)

### 6.1 Maps and pixels

- Gridding of scattered points: y rounded to 1 µm; rows are y plateaus holding at least max(3, 25 % of the largest
  count) points; a point belongs to a row within 0.3 row spacing (turnaround points are dropped); column pitch = the
  median step within rows (steps ≤ 1 µm ignored); at most 4000 columns; a cell holds the mean of its points, NaN if
  empty. Pixel pitch fallback 0.1 mm.
- Survey map: one line's ROI counts, the total (all 256 channels), TEY or I0; one SDD or the sum; / I0 only when
  more than 95 % of points have I0 > 0 and the median I0 > 0.2 (otherwise raw, with a note); log10(max(v, 0) + 1);
  percentile clip (default 0.5–99.5 %); invert. App defaults: / I0 on, log on, clip 0.5 %.
- Stack map modes: `above` (mean over energies at and above the tabulated edge; default), `all`, `jump` (mean above −
  mean below), `at` (one energy). Per-pixel / I0; energies whose map I0 sum is below 0.2 × the median are left out.

### 6.2 Zone membership

- Rectangle: a pixel centre inside the rectangle widened by 0.45 pitch on each side.
- Painted square: |Δx| ≤ 0.51 pitch and |Δy| ≤ 0.51 pitch.
- Polygon (lasso, polygon tool, SGM XAS GUI polygons): matplotlib `Path.contains_points` on pixel centres.
- Zone = union of the drawn shapes minus the erase shapes (same rules). Drawing over an erased area turns the erase
  items it covers into erase squares outside the new stroke (the newest stroke wins).
- Brush: n × n squares snapped to the nearest pixel; a fast drag is filled every 0.5 pitch; nothing is painted when
  the nearest pixel is farther than n/2 + 0.5 pitch.
- Propose zones: with an sgm_report summary, one square per zone it names (side √pixels × pitch); otherwise survey
  pads: log10(XRF/I0 + 1) of the first line, Otsu threshold (128-bin histogram), connected regions of at least 6
  cells, bounding boxes in reading order. A proposed zone whose corner (x0, y0), rounded to 0.01 mm, equals the corner
  of any rectangle of an existing zone is dropped.
- Grid of zones (Advanced): rows × cols cells over a dragged box, each zone = its cell shrunk to 70 % (10–100 %),
  rotation 0/90/180/270°, labels from `plate_layout.json`, the sample sheet or numbers; "Snap to pads" (off by
  default) keeps cells holding a pad (centre inside or ≥ 30 % covered) and fits the rectangle to it.
- Stitch (Advanced): stacks of one holder joined into `Stitched_<first>_to_<last>`; "Halve the overlaps" (default)
  splits every overlap in half; energies common to all tiles (to 0.01 eV) and lines common to all are kept. The
  stitched data are kept in memory only: after reopening the beamtime, stitch again (its zone settings are kept).
  "No trim" keeps duplicated pixels in the overlaps.

### 6.3 Emission-line windows (which XRF channels make the fluorescence signal)

Per stack, the windows reduced into the cache are every complete line of `roi_bins.json` plus `total XRF` = channels
5–199 on all SDDs. The line used for a zone × scan (`line`) defaults to: the sgm_report summary's line, else the
resonant line of the stack's edge (Kα, Lα or Mα) when it is a fixed line, else the first non-total line, else total.

When no fixed window exists for the resonant line, the default custom window (`roi`) is, in order:

1. from the SDD calibration, when all four detectors are calibrated: line energy = xraydb intensity-weighted mean of the line family; centre
   c = (E − offset)/gain; window [floor(c − n·σ), ceil(c + n·σ)] with n = 1.5 (`_meta.n_sigma` overrides) and σ = the
   line's `sigma_ch` in `roi_bins.json`, else the median of the other lines', else 3.5 channels;
2. else channels 60–82 on every SDD (the SGM XAS GUI default) when the line lies in 600–830 eV at 10 eV/channel
   (F Kα: yes; O Kα: no);
3. else the calculation of (1) with each detector's own calibration where valid and the nominal 10 eV/channel for the
   others, marked "nominal calibration, check the peak".

Where a chosen window goes (XRF window card, **apply to**): `this sample` (the selected zone's scans of that edge);
`this holder` (every zone of the holder with a scan of the edge, hand-set windows included, plus a
saved rule named `XRF window for <edge> on <holder>`, scope holders); `every holder` (every zone of the beamtime, one
project rule `XRF window for <edge>`, the holder rules of that edge removed). Holder rules come after the project rule,
so a holder can keep its own windows. Each choice is one undo step.

A custom window re-reads the raw `.bin` files for that line (cached in `_xrf_windows/`). The SDD calibration places
windows and labels axes in eV; it never rescales counts. No check warns when a window overlaps another element's
emission line.

### 6.4 Signals

- PFY: counts in the line window. Sum = sum of the ticked SDDs.
- IPFY (`signal = ipfy`): the inverse of the fluorescence of a non-resonant line (for example O Kα across the F K
  edge), free of self-absorption distortion. Modes `ipfy_mode`: `ratio` (default) I0/S (NaN where S ≤ 0); `cls`
  N = S/|I0| then −N + |min(−N)| + 500 (CLS notebook form); `neg` −S/I0. IPFY on the resonant line is 1/PFY and is
  flagged. IPFY is the default signal when the summary mode says IPFY or the line's element differs from the edge's.
- TEY: sample current (column 3), surface sensitive (a few nm), insensitive to fluorescence saturation and
  self-absorption.
- I0: Au mesh (column 0).

### 6.5 Per zone × scan settings (`ScanSettings`; the scan card in Reduce)

| Field (file key) | Default | Meaning |
|---|---|---|
| `include` (`inc`) | true | "Looks OK": the spectrum enters Compare saves and the report |
| `sdd` | [true × 4] minus SDDs flagged saturated | detectors in the sum |
| `line` | main line (6.3) | emission line |
| `roi` | none (the line's fixed bins) | per-SDD custom window `{sddN: [lo, hi)}` |
| `signal` (`sig`) | pfy, or ipfy (6.4) | fluorescence signal |
| `ipfy_mode` (`ipm`) | ratio | IPFY definition |
| `fluo_norm` (`fn`) | i0jump (Settings) | fluorescence normalisation (6.7) |
| `tey` | true | compute TEY |
| `tey_norm` (`tn`) | i0jump (Settings) | TEY normalisation |
| `despike` (`ds`) | true | de-spike |
| `k` | 6.0 (Settings) | de-spike threshold |
| `despike_mode` (`dsm`) | coherent (app); classic in files without `dsm` | 6.6 |
| `i0_source` (`i0src`) | own; good when I0 is flagged invalid | 6.8 |
| `pre`, `post` | automatic | normalisation windows, absolute eV |
| `pinned` (`pin`) | [] | fields set by hand: rules and new flags leave them alone |

New settings start from these values, then the saved Rules are applied in order, then the line and window last chosen
in this session for the same holder and edge. When new Check flags arrive, fields that are not pinned and still hold
the old default follow the new default (saturated SDDs unticked, good-I0 for invalid I0), in one undo step.

Rules… (Advanced) set fields in bulk: scope (project, holders, groups, zones); filters `edge`, `plan` (regex on the
folder, plan and scan names), `span` (energy range), `flags`; fields `inc sdd line fn tey tn ds k i0src pre post roi
sig` (the dialog), plus `ipm` and `dsm` in a rule written into the session file; `pre`/`post` as `680-684` or `E0-15..E0-5` (E0 = tabulated edge). Rules run in order, the later wins,
pinned fields are skipped unless "override". Copy settings copies sdd, line + roi, fn, tey + tn, ds + k, i0src,
pre + post (signal optional) and pins them; line and roi are never copied to a scan of another edge.

### 6.6 De-spiking

- Classic: residual r = y − running median over 5 points; MAD = median |r| over the scan; a point is a spike when
  |r| > k × 1.4826 × MAD (k robust standard deviations; k = 6 by default), tested on each SDD, TEY and I0 separately;
  the sum is the sum of the cleaned SDDs. Spikes are replaced by linear interpolation between the nearest good
  neighbours (an end point copies its neighbour).
- Coherent (default in the app): each SDD is tested as a ratio to the median of the other SDDs (scaled to its level)
  with a 5-point Hampel test whose MAD is floored at the scan-wide MAD and at the noise estimate; an outlier is kept
  as real when at least 3 SDDs show the same local extremum (≥ 1/k of the excess). Sum and TEY outliers are spikes only
  when fewer than 3 SDDs show an extremum there. An I0 outlier is a spike only when a signal/I0 ratio is an outlier of
  opposite sign there.
- A spike within 3 energy steps of the measured edge adds "check the preview". Classic de-spiking can remove a
  one-point white line on a coarse scan: use coherent, or raise k, or check the preview.
- The live preview of a large scan drops the de-spike while a drawing is being dragged; the final traces do not.

### 6.7 I0 division and normalisation in Reduce

- Zone I0, TEY and counts are sums over the zone's pixels. An energy skipped in any pixel is NaN.
- Low-I0 mask: energies where I0 < 0.2 × its median are NaN in every trace divided by I0 (listed as masked).
- I0 ≤ 0 → NaN.

| `fluo_norm` / `tey_norm` | Result |
|---|---|
| `raw` | counts |
| `i0` | y / I0 |
| `i0pre` | y / I0 minus a straight line fitted on the pre window (one point: a constant) |
| `i0jump` | i0pre divided by its mean over the post window (no post-edge line, no flattening) |
| `area` | y / I0 divided by its trapezoid integral |
| `max` | y / I0 divided by its maximum |

- Automatic windows: post = the last 20 % of the energy range; pre = the first 15 %, ending at least 5 eV below E0
  (E0 = the largest maximum of the 1.5 eV Savitzky–Golay derivative within ±20 eV of the tabulated edge); if no point
  lies that far below E0, the first energy alone (a note says the window was shortened). One automatic window per
  zone, taken from the sum's trace, is used for every trace of that zone.
- Per-SDD traces use i0pre whenever the sum uses something other than raw or i0, scaled by (sum scale / number of
  ticked SDDs) so they sit on the sum's scale.
- TEY / I0 is a ratio of zone sums (sgm_report averaged per-pixel ratios, which can differ slightly).
- A negative step or area is divided by its absolute value, with a note.
- Bad energies = spikes of the ticked SDDs, the sum, TEY (when on) and I0, plus masked energies.
- Scans are never averaged: each zone × scan is its own spectrum.

### 6.8 I0 source

- `own`: the zone's own I0.
- `good`: the good-I0 mean × number of pixels. The good-I0 mean = the mean of the per-pixel-mean I0 curves of every
  stack ticked "good I0" anywhere in the beamtime (any holder, day or edge), interpolated linearly; curves that do not
  overlap the target energies are left out. Choose good-I0 stacks of the same energy region and similar beam
  conditions.

### 6.9 Sending on

- Add to Check: queues (holder, zone, scan); creates Easy settings when the zone has none for that scan; asks for a
  name when the label is the default `zone N`. In both modes; the button then reads "✓ In Check".
- Send the zone's traces to Compare: one row per included, loaded scan: the normalised fluorescence sum and TEY (when
  on), already normalised (Compare norm `none`). Individual SDDs, I0 and raw counts are not sent.
- Deleting a zone renumbers default labels `zone N` by position; zone ids never change.

## 7. Quality control (Check)

### 7.1 Per-scan checks ("Run the checks on this holder / on every holder")

Count-rate probe: 7 energies evenly spread over the stack; per SDD, the total counts per pixel over all 256 channels;
`top` = 99th-percentile pixel; rate = top / dwell time (kcps); I0 level = median of the probed mean I0. Reference =
the medians over the holder's other probed scans whose range overlaps this one ± 150 eV. Cached in
`_count_rate.json` (an sgm_report one with the same key is reused). Results go to `.aurora/qc.json`; changed scans are
re-probed when the beamtime opens.

| Verdict | Rule (constants in `aurora/core/constants.py`) | What to do |
|---|---|---|
| SDD saturated | top CV < 2 % over the probed energies while I0 varied > 5 %, slope of top vs I0 < 0.5, and rate ≥ 2 × reference (or no reference) | keep that SDD out of the sum (default); its fluorescence is not usable, TEY is |
| High rate | rate ≥ 2 × reference, I0 varied > 5 %, slope < 0.5, without the flat signature | dead time or pile-up likely: compare the fluorescence shape with TEY; no default changes |
| I0 invalid | I0 level ≤ 0, or < 0.1 × the reference level | use the good-I0 mean (default) or raw counts; the scan should be repeated |

No saturation or high-rate verdict is possible with fewer than 4 probed energies or any probed I0 ≤ 0 (the I0
check still runs), and saturation is invisible when I0 varied 5 % or less during the scan. I0 validity is relative: if every reference scan is bad, only I0 ≤ 0 is caught.

Also in Check, Advanced mode only (display only, not stored, no flag):

- Four-detector agreement: PFY/I0 per SDD (energies with I0 > 0.2 × median, at least 10), pre-edge
  subtracted, each scaled 1–99 %, compared with the mean of the other three; flagged when the 9-point median residual
  exceeds 0.25 of the edge step, or spikes exceed 8 MAD and 0.3, or the SDD is flat.
- Good-I0 candidates: per loaded stack, `looks good` = no I0 ≤ 0, level ≥ 0.5 × the holder's median, largest step
  < 15 %, roughness (RMS against a 7-point running median) < 3 %. Applied only when the user ticks stacks or presses
  Auto-select good I0.
- I0 explorer: mesh (col 0), photodiode (col 1), aux, TEY per energy for any stack; a mesh/diode ratio span > 5 %
  means the mesh has its own spectral response (no photodiode I0 option exists: use a good-I0 mean).

### 7.2 Per zone × scan verdicts (the list of spectra to check)

Levels: ok (✓), check (!), bad (✗). Headline = the first bad message, else the first warning.

- bad: no pixel in the outline; no per-detector data for the line; a ticked SDD with no finite value.
- check: fewer than 3 pixels; a ticked SDD all ≤ 0; no SDD ticked; missing energies; I0 ≤ 0 or NaN at some energies;
  I0 max/min > 3; more than 10 % bad energies; a saturated SDD still in the sum; high rate; I0 invalid while using
  the own I0; a spike near the edge; IPFY on the resonant line; negative fluorescence step or area; no TEY value.
- A row whose first verdict is bad is unticked once, automatically (undoable).
- "Save ticked → Compare" writes ticked, not-bad rows to `processed/reduced/<sample>/` in the SGM XAS GUI formats
  (section 9) and adds them to Compare. Bad rows are never saved; the report includes whatever is ticked.

## 8. Report

`ReportBuilder` (GUI Report page, `aurora report`): presets `final` (600 dpi, Appendix A and B) and `draft` (110 dpi,
no A or B; in the GUI also limited to the current holder). Output folder `<out>/<YYYY-mm-dd_HHMM>_<scope>/`, built in
a temporary folder then renamed; `latest.json` lists the last 5 builds; older builds are kept.

- PDF (A4 portrait): cover (scope, provenance, changes since the previous build, how to read, credits); optional
  Compare page; per sample group × edge, waterfall figures, 8 traces per page, fluorescence on top and TEY below,
  captions with pixels, detectors, normalisation, I0 source, spikes, flags; Appendix A (four SDDs per zone, 6 per
  page); Appendix B (survey maps with zones, 2 holders per page); Appendix C (always: every included spectrum, scans
  without settings, preflight findings, excluded scans, skipped items).
- Contents: general (every spectrum ticked Looks OK; `ReportBuilder(only=None)`) or finalized (only the spectra in
  Compare that come from a sample: `ReportBuilder(only={(zone id, scan id), ...})`, from
  `Library.finalized_keys()`, which reads a zone trace's `ZoneRef` or the `aurora` block of a saved file's
  `_gui_settings.json`). A finalized build folder ends `_finalized`; its preflight skips uncovered_stack, no_settings
  and sheet_row_no_zone. `aurora report` builds the general report only.
- Group order: the sample sheet's group order, then groups the sheet does not list, alphabetically, then
  `Ungrouped` (zones without a group).
- `figures/<group>_<edge>_pN.png` + `.svg`, `pages/page_NNN.png`, `csv/<group>/<holder>_z<id>_<label>_<scan>.csv` + a
  JSON sidecar of member pixels, `report_manifest.json` (verifiable: the CSVs are rebuilt and compared by SHA-256).
- Preflight findings: ungrouped, no_included, no_pixels, scan_missing, label_not_in_sheet, duplicate_label,
  uncovered_stack, no_settings, good_i0_empty, saturated_ticked, sheet_row_no_zone, line_not_defined. The report does
  not use the Check verdicts beyond saturated_ticked and good_i0_empty: an included spectrum with invalid own I0 or
  high rate gives no finding.

## 9. Files AURORA writes per spectrum

Report CSV (`csv/…/*.csv`): `#` header lines `AURORA x.y.z (version 2 of John Bussey's SGM XAS GUI)` then `key: value`
(zone, label, id, holder, day, group, comment, scan, sid, edge, line, signal, ipfy_mode, data source, ROI channels,
detectors in the sum, normalisations, pre/post windows, I0 source, good-I0 contributors, de-spike, spike energies,
skipped and masked energies, notes, zone geometry, members, flags, calibration, settings, columns). Columns:
`energy_eV, I0_zone_sum, I0_used, TEY_raw, TEY_norm, fluo_sum_raw, fluo_sum_norm, sdd1_raw, sdd1_norm, … sdd4_norm`,
`%.15g`. For an IPFY zone the columns keep these names; the `signal` header says ipfy.

SGM XAS GUI formats (Check → Save ticked, `processed/reduced/<sample>/`):

- `<sample>_full_reduced.csv`: `energy, sdd1, sdd1_roi_lo, sdd1_roi_hi, … sdd4_roi_hi, I0, TEY, sdd_total, sdd_mean,
  bad_point`. Values are per-pixel means over the zone (not sums), de-spiked by interpolation, not divided by I0,
  not normalised. Empty cell = NaN. `sdd_total`/`sdd_mean` cover the ticked SDDs.
- `<sample>_absorption.csv`: `energy, sdd_total, TEY, I0, bad_point`.
- `<sample>_gui_settings.json`: ROIs, channels, paths, and an `aurora` block (version, sid, holder, zone, settings,
  pixels, de-spike mode and k, spike energies, masked and incomplete energies, detectors, data source, polygon).
- `<sample>_polygon_roi.json` (a single polygon or rectangle) or `<sample>_zone.json` (any other zone geometry).

## 10. Compare

Readers (`aurora.core.compare.load_spectra`): comma, semicolon or tab separated text; `#` lines are header lines; the
energy column is the first named `energy_ev, energy, e, energy (ev), incident_energy` (else the first column).
Layouts: AURORA zone/report CSV (`fluo_sum_norm`, `fluo_sum_raw`, `TEY_norm`, `TEY_raw`, `sddN_norm`); sgm_report `_xanes.csv`
(`PFY_*_over_I0`, `TEY_over_I0`); SGM XAS GUI `_full_reduced.csv` / `_absorption.csv` (built at load: `sdd-scaled` =
Σ min–max-scaled SDDs / I0, `sdd_total` / I0, `TEY` / I0; NaN where I0 ≤ 0); any other numeric table. Space-separated
files (typical Athena `.nor`, `.xmu`) are not readable: convert them to comma- or tab-separated first. No error column is read.

Per-row parameters (`TraceRequest`), defaults: norm `larch`, pre (−20, −5) and post (15, 35) eV relative to E0,
flatten on, E0 mode `deriv`, E0 smoothing 1.5 eV, shift 0 eV, scale 1 (plot only).

| Normalisation | Definition |
|---|---|
| `larch` | linear pre-edge line fitted on [E0+pre0, E0+pre1], linear post-edge line on [E0+post0, E0+post1]; step = post(E0) − pre(E0) at the grid point nearest E0; norm = (y − pre)/abs(step); flatten: above E0 subtract (post − pre)/abs(step) and add back its value at E0. Always a linear post line (Larch's own `pre_edge` may choose a constant for short post ranges) |
| `legacy` | (y − mean over an absolute pre range)/abs(mean post − mean pre); default ranges the first 15 % and last 20 % of the scan; no flattening |
| `tey_line` | subtract the pre line; divide by the mean of (y − pre) over the post window |
| `none` | unchanged |

E0 modes: `deriv` (largest maximum of the Savitzky–Golay derivative on a uniform grid, within ±20 eV of the tabulated
edge, parabola-refined); `half` (first upward crossing of 0.5 of the normalised spectrum); `table` (xraydb edge);
`fixed` (typed value); `row:<label [signal]>` (another row's E0, so a series shares one E0). A note appears when E0
lies farther from the tabulated edge than the pre-window width. The pre and post windows move with E0, so a wrong E0
moves both: check E0 before trusting a normalisation.

Also: offsets between rows (common spacing 0.6 or per row), first derivative (running mean over N = 3 points, then
gradient), difference of two rows (on the first row's grid), peak list (`scipy.signal.find_peaks`, prominence 0.05,
distance 5 points; maxima only, no assignment), wide CSV export (`<label>-energy (eV)`, `<label>-<signal>`; shift
applied, no offset or scale), References… (`.csv .txt .dat .nor .xmu` in `reference_dir` and one level below, edge
guessed from the name; no alignment to the samples). Energy alignment exists only as a manual per-row shift.

Windows in the GUI: the boxes under the table show the first selected row's windows and apply a change to the selected
rows at once (Apply sets every row when none is selected). The diagnostics plot shades the windows actually used
(`NormResult.pre_window` / `post_window`, absolute eV); in Advanced mode dragging a band sets that row's window (eV from
E0, rounded to 0.01 eV; absolute for a legacy row). Its top axis is energy − E0 of the selected row.

## 11. Fit

Inputs: the rows ticked Fit, with shift and normalisation applied, scale not applied, interpolated linearly onto the
target's energies inside the fit range and the overlap of all curves (at least 3 points).

LCF (`aurora.core.fit.lcf`):

- Weighted least squares, weights 1/σ²; σ = the target's noise estimated from second differences
  (1.4826 × MAD / √6, constant), unless the target carries an error array. References are treated as exact.
- Defaults: sum to 1 on, negative weights off, bootstrap 200 (moving blocks; `iid` optional), seed 0 (reproducible).
  Fit range: typed, else the Compare x range, else the whole overlap.
- Solver: up to 8 non-negative components, every support set is solved exactly and the best feasible one kept; more
  than 8 uses NNLS, or SLSQP with sum to 1; negatives allowed uses a direct (constrained) least-squares solve.
- Reported: coefficients, ± (standard deviation over bootstrap refits on resampled residuals; the covariance ± is
  also exported), χ², reduced χ², R-factor = Σ residual² / Σ target², RMSE, residual correlation length τ, per
  component F-test (Hamilton; "improves" when p < 0.05), flags (component at the 0 bound; without sum to 1, a sum
  outside 1 ± 3σ), "undetermined" when σ > abs(coefficient).
- The ± is statistical only: it does not include the choice of references, normalisation windows or energy
  alignment. No energy-shift parameter, no automatic search over reference subsets.

PCA: SVD of the mean-centred sample × energy matrix, no scaling; explained variance and scree; it does not choose the
number of components.

MCR-ALS: D = C·Sᵀ, alternating NNLS; initial spectra by a SIMPLISMA-like farthest-point pick; components 2 (1–10),
200 iterations (1–5000), tolerance 1e-6 relative change of RMSE; optional clipping of negative data. No closure and no
spectral normalisation: the reported percentages (100·C/ΣC) depend on each component's arbitrary scale and are not
fractions of species.

ITFA: MCR-ALS restarted from the last MCR result with some concentration rows fixed to typed percentages (≥ 0, sum
≤ 100; the remainder is spread over components left at 0 in proportion to their MCR values). Refused when the data
changed since that MCR run.

Peak decomposition: background (linear or constant) + arctan step (height, centre, 25–75 % width) + 1–8 peaks
(Gaussian, Lorentzian or pseudo-Voigt with η in [0, 1]), each parameterised by height, centre and FWHM; defaults 2
Gaussian peaks, step on, linear background, initial FWHM 3.5 eV; bounded `curve_fit` (TRF), unweighted, at most 20000
evaluations; errors from a numerical Jacobian; areas with propagated errors. Parameters with σ > abs(value) are flagged
undetermined; a centre at a bound asks to widen the range.

Signs of an untrustworthy fit, all reported by AURORA: coefficients at the bound, undetermined coefficients,
F-test p ≥ 0.05 for a component, reduced χ² far above 1, structured residuals (τ > 1.5), a sum far from 1 when it
is free, E0 notes on the rows.

## 12. Maps (Advanced)

- Hypercube per stack and SDD (energies × pixels × 256 channels, uint16 or uint32), cached in
  `.aurora/cache/<day>/<scan>/hypercube-<hash>/` (or `AURORA_CACHE_DIR`); free disk space is checked first; built
  energy by energy into a temporary folder and renamed.
- Window maps (any channel or eV window, per SDD; calibration applied at query time), / I0 per pixel, one energy or the
  average over energies (Σ over valid energies / their number, divided by the mean I0).
- ROI XANES: Σ counts / Σ I0 over the ROI pixels (whole map, current zone, or a drawn rectangle); energies with low I0
  (< 0.2 × median) are excluded from the / I0 XANES, the pixel matrix and the exports.
- Elemental maps (one per fixed line) and RGB (three fixed lines, 1–99 % percentile stretch, always raw counts: the
  / I0 tick does not apply to RGB).
- PCA + k-means of pixel XANES: z-scored per energy, PCA 5 components (1–20), k = 4 (2–20), `kmeans2` with seed 0;
  pixels with NaN or all-zero spectra get label −1; cluster spectra are means of the unscaled data; clusters can be
  merged, turned into zones or sent to Compare.
- PyMca exports: `_PCA-CA.h5` (NXdata, (y, x, E) per SDD, sum, average) and `_Elemental_PyMca.h5` (XRF, XANES and
  full 4-D datasets). In exports divided by I0, a pixel with I0 ≤ 0 is 0, not NaN.
- Deconvolution (Richardson–Lucy, 20 iterations, or Wiener with a fixed noise-to-signal ratio of 0.01; Gaussian PSF,
  FWHM 100 µm by default) changes the displayed map only; every other map, spectrum and export uses measured data.

## 13. Recipe for accurate spectra (in this order)

1. Open the beamtime; read Home: unexpected `aborted`, `test` or `in_progress` stacks, configuration problems, edge
   notes. Fix a wrong test/sample call with right-click.
2. Check the SDD calibration (first lines of `aurora project <beamtime>`, or Home's overview): without a calibration
   AURORA assumes 10 eV per channel and the windows are guesses ("nominal"). Provide `config/sdd_calibration.json` or
   fixed `roi_bins.json` lines from the beamline when possible.
3. Run the checks on every holder before drawing zones, so new settings start with saturated SDDs off and the
   good-I0 mean where I0 is invalid.
4. Choose good-I0 stacks (Check, Advanced mode): same energy region, no I0 ≤ 0, smooth; Auto-select only suggests. The good-I0 pool
   is beamtime-wide, so pick by edge yourself on mixed beamtimes.
5. Draw zones on the sample only (no holder, tape or pad edge); prefer at least 3 pixels (warnings below that), more
   for dilute samples. Zones are shared by position across a holder's stacks: check on each stack's map that the zone
   still sits on the sample.
6. For every zone × scan, look at the preview: the window must cover the emission peak (use the XRF spectrum panel;
   save a good window as a fixed line); untick SDDs that disagree; read every Check message.
7. Choose the signal: PFY for dilute samples; IPFY on a non-resonant line, or TEY, when self-absorption flattens the
   white line of a concentrated sample; TEY for surfaces and when fluorescence is saturated.
8. Set `pre`/`post` by hand when the scan starts close to the edge (a note says the pre window was shortened) or the
   post-edge is short.
9. Save ticked rows (Check) or send zones to Compare. In Compare, use the same normalisation, windows, flatten and
   signal type for samples and references; align references to the samples with Shift (no automatic alignment); give
   a series one E0 with `row:`.
10. Fit only over the range where the references differ; read the flags, F-tests, residuals and reduced χ² (section
   11); report the ± as statistical only.
11. Build the report and read Appendix C (preflight findings, excluded scans, skipped items) before using any number.

## 14. Constants

Most are in `aurora/core/constants.py`; the windows are in `aurora/core/stack.py` (`TOTAL_BOUNDS`) and
`aurora/core/xrf_windows.py` (`JOHN_DEFAULT`, `SIGMA_CH_TYPICAL`), the edge tolerance in `aurora/core/names.py`
(`EDGE_TOLERANCE_EV`), the E0 search in `aurora/core/compare.py` (`E0_SEARCH_EV`, `E0_SMOOTH_EV`).

| Name | Value | Use |
|---|---|---|
| SDDs, channels | 4, 256 | detectors |
| nominal gain | 10.0 eV/channel | no calibration |
| total XRF window | channels 5–199 | `total XRF` |
| SGM XAS GUI default window | channels 60–82 | F Kα-type lines at 10 eV/channel |
| typical line σ | 3.5 channels | window width |
| `N_SIGMA` | 1.5 | window half-width in σ |
| `MIN_SPAN_EV` | 5 | shorter scans are tests |
| `IN_PROGRESS_MIN` | 25 min | in progress vs aborted |
| `SAT_TOP_CV`, `SAT_I0_VAR`, `SAT_RATE_RATIO` | 0.02, 0.05, 2.0 | saturation / high rate |
| `I0_BAD_FRAC`, `I0_REF_WINDOW_EV`, `I0_LOW_FRAC` | 0.1, 150 eV, 0.2 | I0 validity, reference window, low-I0 mask |
| `DESPIKE_K`, `COHERENT_MIN_SDDS`, `EDGE_SPIKE_STEPS` | 6.0, 3, 3 | de-spiking |
| `FEW_POINTS`, `I0_VARIES_FACTOR`, `BAD_POINT_FRACTION` | 3, 3.0, 0.1 | zone checks |
| `COUNT_RATE_PROBE_N` | 7 | count-rate probe energies |
| edge tolerance | 30 eV | name edge vs scan range |
| E0 search | ±20 eV, smoothing 1.5 eV | derivative E0 |
| SDD geometry labels | old up to 2026-08-12, new from 2026-08-13 (and for an unknown date) | labels only |

## 15. Limitations (confirmed in the code)

- Only the SGM bluesky layout (`.h5` + per-energy `mcc_flyer_0.csv` + `sddN_0.bin`). No other beamline or format.
- No self-absorption correction (use IPFY on a non-resonant line, TEY, or dilute samples).
- No dead-time, pile-up or ICR/OCR correction: saturation and high rate are flagged, never corrected.
- No monochromator energy calibration or drift correction; energies are the folder set-points. Energy shifts exist
  only as manual per-row shifts in Compare.
- No dark-current or offset subtraction on I0 or TEY; I0 and TEY channels are fixed; no photodiode-normalised I0.
- No averaging or merging of repeated scans; no rebinning in reduction.
- No uncertainties from counting statistics: spectra carry no error array; the LCF σ is estimated from the target's
  scatter.
- No EXAFS; no automatic energy alignment; no LCF shift parameter; no combinatorial LCF; no MCR closure.
- Readers: no space-separated files, no error columns.
- No check that a zone stays on the sample across stacks, that windows avoid other emission lines, or for beam damage
  across repeats, harmonics or energy drift.
- Saturation detection needs I0 to vary more than 5 % during the scan and at least 4 readable probe energies.
- Stitched stacks are not saved; deconvolution is display only; RGB ignores / I0.
- Builds: Windows (x64; ARM via emulation tested) and macOS 15 or later (Apple silicon and Intel); no Linux installer
  (source install works; Linux is tested in CI). Python 3.11 or newer for a source install; PySide6 6.12.1 is
  excluded, and 6.12.0 on Linux with Python 3.11.

## 16. Rules for an AI driving AURORA

- Never write into a beamtime's `raw/` folder, and never move, rename or delete raw files. Prefer a working folder
  when the beamtime is shared or archived.
- Set `AURORA_SETTINGS_DIR` (and `AURORA_LOG_DIR`) to a scratch folder for scripted or test runs, so the person's
  settings and logs are not changed.
- One AURORA per beamtime writes the session: if the session opens read-only, another instance holds the lock; do not
  delete `session.lock` while that instance may be alive.
- Do not invent values: a calibration, a window, a good-I0 choice or a reference that the data or the person did not
  give is stated as an assumption.
- Report what was left out: masked energies, spikes, unticked SDDs, excluded scans, preflight findings.
- Say "not verified" for any result not checked against the preview, the Check verdicts or an independent number.
- Use `aurora demo <folder>` for experiments, and `aurora --selftest` to check an installation.

## 17. Where MANUAL.md and the code differ (the code is right)

- High-rate rule: the code also requires I0 to vary > 5 % and a slope < 0.5; saturation can fire with no reference.
- De-spike threshold: "k MADs" in the manual means k × 1.4826 × MAD.
- Test scans: a bare "test" in a name does not make a test scan (section 3.3).
- IPFY CSV columns keep the names `fluo_sum_norm` / `sddN_norm`; the `signal` header tells IPFY.
- A stitched stack is not saved with the session (its zone settings are).
- The I0 explorer's note suggests "the diode", but no photodiode I0 option exists: use a good-I0 mean.
- `aurora report` ignores the GUI's working folder, writes to `<project>/reports/aurora` by default, and prints the PDF
  path.
- Compare: References lists `.nor`/`.xmu` but space-separated files cannot be read; the Diag column only stores
  the choice (the diagnostics panel shows the first selected row); RGB ignores / I0.

## 18. Credits, licence, citation

- Authors: Sami Soudani (ORCID 0009-0001-9301-2566, NOME laboratory, Washington State University) and John Bussey
  (ORCID 0000-0002-3760-5914, Washington State University). Developed in the NOME laboratory with funding from the
  U.S. Department of Energy.
- Licence: MIT, copyright 2026 John Bussey and Sami Soudani. Bundled third-party licences: Help > Licences
  (`THIRD_PARTY_LICENSES.txt`); Qt for Python under the LGPL-3.0.
- Cite the Zenodo DOI of the version used (`CITATION.cff`). Edge and line energies: XrayDB (M. Newville), on the
  database of Elam, Ravel and Sieber, Radiation Physics and Chemistry 63 (2002) 121–128.
- Papers with data from the SGM beamline carry the CLS acknowledgement (text in CREDITS.md) and acknowledge the
  beamline staff who assisted; publications are reported to the CLS.
