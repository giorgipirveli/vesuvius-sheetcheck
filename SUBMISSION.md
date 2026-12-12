# Vesuvius Challenge Progress Prize submission

**SheetCheck • Reducing jumps between papyrus layers during local tracing**

[Source and usage](https://github.com/giorgipirveli/vesuvius-sheetcheck) · [Per-cube results](results/reroute.csv) · [Review benchmark](results/precision.svg)

While unwrapping a scroll, the nearest visible run of papyrus across a gap can belong to another layer. SheetCheck proposes a second route using the incoming direction. It changes a link only if the new path bends less, better follows the local tangent and crosses more foreground. The tracing function can be called directly on binary foreground arrays or used to export local candidate polylines. A second command interrupts selected links in a separate TifXYZ patch for manual review before further growth.

On eight Scroll 1 cubes from EduceLab-Scrolls with harmonized Vesuvius annotations, the method reduced endpoint ID changes by 5.01% relative to nearest-run tracing at spacing 8. Of 227,525 proposed links, 660 changed from different IDs to matching IDs and 141 changed in the opposite direction. No links were discarded. Seven cubes improved and one regressed. The corresponding reductions at spacings 4 and 12 were 0.46% and 11.23%.

The masks come from manual annotations. IDs are checked only after proposals are made. This is development evidence on overlapping local links. There is no claim of improved end-to-end unwrapping or adoption by annotators. A separate compatibility check processed a verified 2026 TifXYZ patch. The tool created a fresh edited copy with 2,448 of 2,456 valid vertices remaining after ten flagged links were interrupted.

The [README](README.md) includes an executable example, limitations and data citations. Run `python cubes.py --ct --patch`, `python benchmark.py`, `python retrace.py`, then `python report.py` to reproduce the tables and open `results/review.html` locally. The interactive review illustrates the original scoring step with correct, false and missed alerts. The next evaluation should use independently predicted masks and held-out scrolls.

The original software is MIT licensed. Source datasets retain their original terms. No scans or annotations are distributed in this repository. AI coding assistants helped implement and test the prototype.
