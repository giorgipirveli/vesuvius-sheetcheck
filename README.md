# SheetCheck for Vesuvius

SheetCheck helps a surface tracer stay on the same papyrus layer. It proposes an alternative route through foreground pixels, exports local polylines, and can interrupt suspect links in a **new** TifXYZ patch. It leaves the input files untouched.

At eight-voxel spacing the rerouter reduced annotated sheet-ID changes from 10,366 to 9,847 across 227,525 proposed links, with no links discarded. The gain was uneven. It improved seven of eight cubes and made one worse. These are exploratory tests of local continuations on binary masks, before integration into a production tracer.

On a [Scroll 1 proxy benchmark](#what-the-test-measures), 30.23% of links selected by SheetCheck changed annotated sheet ID at eight-voxel spacing. The same review budget found 26.58% with turning angle and 22.50% with length. **About seven in ten flags retained the same ID.** Check the CT before taking action.

![Precision for three sample spacings and four review methods](results/precision.svg)

## Try the tracer and mesh tools

Tested with Python 3.12, NumPy 2.4.4 and Pillow 12.3.0 on Windows. No GPU or service account is needed. Run from this directory. Use an isolated Python environment if desired.

```sh
python -m pip install -r requirements.txt
python -m unittest -v
python cubes.py --patch
python retrace.py --obj proposals.obj
python sheetcheck.py data/patch --top 10 --out review.csv
python unwrap.py data/patch edited-patch --edges 10
```

The download includes eight public masks and a small [verified PHercParis4 patch](https://dl.ash2txt.org/datasets/spiral_datasets/PHercParis4/verified_patches/0003_fill_sel_20260512_105100_10/), about 6.1 MB combined. On this 63 × 39 patch the top edge runs from row 50, column 16 to row 51, column 16 with score 17.935293. This checks compatibility. A reviewed surface can bend sharply and there is no independently confirmed error here.

**Local tracing.** `python retrace.py --mask my_foreground.png --step 8 --obj candidates.obj` accepts a single-channel PNG or TIFF with nonzero foreground. It writes independent four-point Wavefront polylines for one slice. Without a mask it uses local slice 8 in the second cube. Coordinates are column, row, slice index, with slice index zero for a user image. Import the OBJ as line geometry or call `links(binary,step,True)` followed by `redirect(old,guess,binary)` in a tracing pipeline. Advance using the middle link only. The two outer links provide context. Adjacent proposals can overlap or conflict. These are local candidates, not a stitched surface.

**Interrupt before further growth.** `unwrap.py` walks the ranked list, marking each selected link's downstream endpoint missing unless its starting point was already removed. The new TifXYZ folder uses (-1,-1,-1) for holes. It includes fresh bounds and ID, inherits scale and volume identifiers when present, and omits review tags. On the sample patch, interrupting ten links kept 2,448 of 2,456 vertices (99.67%). This deliberately coarse intervention may remove good geometry and neighboring connections. Inspect boundaries before continuing. No improvement is inferred from this compatibility test. Both commands refuse to overwrite their target.

For your own patch, run `python sheetcheck.py path/to/patch --top 25 --out review.csv`. Supply aligned single-channel `x.tif`, `y.tif` and `z.tif` coordinates in the same units. An optional `mask.tif` or `mask.png` uses zero for missing locations. The reader also skips nonfinite coordinates, (-1,-1,-1) and repeated neighboring vertices. Load only trusted files that fit in memory. The tool loads the full grid and scores it in strips.

The CSV gives zero-based row and column positions, then xyz endpoint coordinates in the source units. Sort descending by risk, already the default. Locate each midpoint in the **same scan and resolution** as the patch. Inspect neighboring slices for continuous fibers and a jump between layers. Adjacent flags may describe one bend. The score has distance units. It is neither a probability nor a threshold that transfers between resolutions.

## Reproduce the measurements

```sh
python cubes.py --ct --patch
python benchmark.py
python retrace.py
python report.py
```

The full download is 21.46 MB. [sources.json](sources.json) lists URLs and SHA-256 digests. Files are cached locally. Open `results/review.html` after running the commands. Toggle the trace and the annotations over real CT slices to compare a correct alert, a false alarm and a missed switch. The report is self-contained. Its example cube was chosen for CT download before scoring. The examples show the top true and false alerts and the median-ranked missed switch in that cube. These examples use local NRRD axes, independent of the 2026 patch.

## Redirecting candidate links

For each nearest-run proposal P–A–B–Q, extrapolate P–A one step forward. Find the run midpoint closest to the prediction, then the nearest continuation one more row interval ahead. Accept the replacement only if it reduces the sum of the two second-difference norms, lowers the tangent score described below, and increases foreground support along the central link. Support counts 15 equally spaced interior points rounded to the nearest pixels. Ties keep the original. Only the **binary** mask reaches the rerouter.

| Spacing | Original links retained or redirected | ID changes before | After | Corrected | Introduced | Relative reduction |
|---:|---:|---:|---:|---:|---:|---:|
| 4 | 224,830 | 3,243 | 3,228 | 23 | 8 | 0.46% |
| 8 | 227,525 | 10,366 | 9,847 | 660 | 141 | 5.01% |
| 12 | 228,437 | 22,434 | 19,914 | 2,796 | 276 | 11.23% |

[Per-cube rerouting counts](results/reroute.csv) include every attempted replacement that was accepted. At spacing 8, 2,229 links changed destination. In cube 01744_02000_04048 the count of switches rose from 1,658 to 1,673. A geometry-only pilot without the foreground check corrected 1,005 while introducing 810. We added the foreground check after viewing these results. All eight cubes were used for development. Independent validation remains open.

## What the test measures

[The Vesuvius team describes sheet switches](https://scrollprize.org/2026_open_problems) as a tracing failure where a mesh moves to a neighboring layer. We use an inexpensive proxy with known endpoint identities.

1. For eight fixed cubes at distinct depths, take every 16th slice of the slowest NRRD axis from index 8 through 248. Scan both rows and columns. Collapse the manual annotations to a binary foreground mask.
2. Use integer midpoints of interior foreground runs at least three voxels wide. For each midpoint A, propose the nearest midpoint B on a scanline one stride ahead. Find P one stride before A and Q one stride after B in the same way. Discard missing matches and lateral jumps greater than two strides. Ties favor the lower coordinate. No switches are inserted.
3. Score the middle link AB using only the four coordinates. For each neighboring segment PA and BQ, take the magnitude of the cross product of AB with the neighbor's unit direction. Average those two distances. A straight line sampled at irregular intervals scores zero. A lateral offset of five between parallel tangents scores five.
4. After scoring, count an instance change when the original harmonized IDs at A and B differ. Compare the top 5% in each cube with uniform random selection, longest AB and largest mean unsigned turning angle at A and B. Round the review budget down per cube and average over ties at the cutoff. Pool expected hits and counts across cubes before dividing.

| Stride | Links | ID changes | Reviewed | Random precision | Length | Angle | SheetCheck | SheetCheck recall |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 4 | 224,830 | 3,243 | 11,239 | 1.44% | 8.18% | 9.69% | 10.74% | 37.24% |
| 8 | 227,525 | 10,366 | 11,373 | 4.56% | 22.50% | 26.58% | 30.23% | 33.16% |
| 12 | 228,437 | 22,434 | 11,417 | 9.82% | 37.03% | 46.02% | 51.44% | 26.18% |

See [individual cubes](results/per_cube.csv) and [pooled results](results/summary.json). At stride 8, SheetCheck improved precision over length in seven of eight cubes and over turn angle in six. The effect varies across the sample. For cube 01744_02000_04048, length edged out SheetCheck by about 0.32 percentage points.

**Limits.** The candidate generator uses the union of manual masks. It has better foreground information than a raw CT pipeline. Only the ranking step is geometry-only. The links overlap, so these counts do not represent independent observations or unique defects. Label boundaries can arise from fragmentation. Gentle switches can escape detection. Severe folds and distorted parameterizations can trigger false alarms. The test does not establish accuracy on production meshes, time saved or successful repair of a production mesh. A useful next test would compare blinded reviewer judgments on matched budgets from unverified meshes and hold out entire scrolls.

## Sources and rights

The original code, documentation and aggregate results in this repository are provided under the [MIT license](LICENSE). No CT, masks, meshes or sample coordinates are bundled. Downloaded assets and images derived from them retain their source terms. See [Vesuvius data licensing and attribution](https://scrollprize.org/data#licenses), [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) unless otherwise stated for an asset.

- Data used for the benchmark were obtained from EduceLab-Scrolls, © EduceLab / The University of Kentucky. Parsons, S., Parker, C. S., Chapman, C., Hayashida, M. & Seales, W. B. (2023). [EduceLab-Scrolls: Verifiable Recovery of Text from Herculaneum Papyri using X-ray CT](https://doi.org/10.48550/arXiv.2304.02084).
- [Harmonized instance annotations](https://dl.ash2txt.org/full-scrolls/Scroll1/PHercParis4.volpkg/volumetric-instance-labels/README.txt) from the [Vesuvius Challenge curated datasets](https://scrollprize.org/data_datasets). The local report crops CT and adds trace and label overlays.
- The [2026 spiral-input patch](https://scrollprize.org/data/datasets/spiral-input-PHercParis4-README.md) uses a different scan and coordinate system. Giorgio Angelotti et al., *Vesuvius Challenge - CT Scans of Herculaneum Papyri*, Vesuvius Challenge. The patch is used only for the CLI demonstration.
