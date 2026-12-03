# Credits

The text below (aurora/credits.py, CREDITS) is printed in the About dialog and on the cover of every report; the README opens its credits with the first sentence, and every report page carries the short footer.

> AURORA is version 2 of John Bussey's SGM XAS GUI (Washington State University), based on James J. Dynes' SGM_Beamline_Analysis Jupyter notebooks (Canadian Light Source). It adds the beamtime reporting pipeline of Sami Soudani (Washington State University). Edge and emission-line energies from xraydb. Data from the SGM beamline, Canadian Light Source.

## Detail

| Who | What AURORA takes from it | Left in the original |
|---|---|---|
| John Bussey, WSU | Tabs Reduce, Check scans, Compare & plot, LCF, MCR-ALS, ITFA; per-detector ROI pairs; shared bad-point mask; the checks of Check scans with their thresholds; larch-style and legacy normalisation; wide comparison CSV; `_full_reduced.csv` / `_absorption.csv` / `_gui_settings.json` / `_polygon_roi.json` formats; worker-thread + cancel pattern; exceptions shown in a dialog. | |
| James J. Dynes and the SGM staff, CLS | Loader for the bluesky h5 + bin + csv layout; SDD calibration JSON; hypercube dashboard (maps of any window and energy, ROI spectra, elemental maps, RGB composites); external I0 preview (the I0 explorer, mesh vs photodiode); IPFY; PCA / K-Means / cluster merger; PyMca 3D and 4D exports; stitching. | Alignment (roll, trim); masked-triangulation rendering; auto element ROI; RIXS-like map; emission peak tracking; the lmfit layer; the guides. `sf.py` (aXis2000 port, GPL-3) is not reused; xraydb replaces it. |
| Sami Soudani, WSU | Survey pad detection (zone proposals); plate layouts and rotation; fixed ROI bins; per-SDD consistency check; saturation detection; stack status; holder summary and technical reports (the AURORA report); the AURORA application, name, logo and design. | Hole detection; SDD recalibration from the day's sum; email draft. |

AURORA reimplements the features listed above for the SGM_Beamline_Analysis notebooks: it contains none of their code
(that repository carries no licence). John Bussey, author of the SGM XAS GUI, is a copyright holder of AURORA.

## Acknowledgements

AURORA was developed in the Nuclear, Optical, Magnetic, and Electronic Materials Laboratory (NOME), School of Mechanical
and Materials Engineering, Washington State University, with funding from the U.S. Department of Energy.

Edge and emission-line energies come from XrayDB (M. Newville, https://github.com/xraypy/XrayDB), built on the
database of W. T. Elam, B. D. Ravel and J. R. Sieber, Radiation Physics and Chemistry 63 (2002) 121–128,
doi:10.1016/S0969-806X(01)00227-4.

## Citing AURORA

Cite the version you used through its Zenodo DOI (the release page and `CITATION.cff` give it). Authors: Sami Soudani
and John Bussey.

## Data measured at the Canadian Light Source

AURORA does not change what a paper owes the facility. The SGM beamline asks every paper with data obtained there to
acknowledge the beamline staff who assisted and to include this statement
(https://sgm.lightsource.ca/user-guide/acknowledgements/, read 2026-12-03; check the page for the current wording):

> Part or all of the research described in this paper was performed using the SGM beamline at the Canadian Light
> Source, a national research facility of the University of Saskatchewan, which is supported by the Canada Foundation
> for Innovation (CFI), the Natural Sciences and Engineering Research Council (NSERC), the National Research Council
> (NRC), the Canadian Institutes of Health Research (CIHR), the Government of Saskatchewan, and the University of
> Saskatchewan.

Publications based on CLS work are reported to the CLS through the user portal.

## Licences

AURORA: MIT (LICENSE), copyright 2026 John Bussey and Sami Soudani. The licences of the third-party packages bundled
with the installers are in THIRD_PARTY_LICENSES.txt, next to this file in an installation and under Help > Licences;
Qt for Python is used under the LGPL-3.0.
