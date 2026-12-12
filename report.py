"""Build a self-contained review sheet. No external assets or scripts."""
from base64 import b64encode
from io import BytesIO
import json
import numpy as np
from PIL import Image

from benchmark import CUBES, RESULTS, read


def png(matrix):
    b = BytesIO()
    Image.fromarray(matrix).save(b, format="PNG")
    return 'data:image/png;base64,' + b64encode(b.getvalue()).decode('ascii')


def card(title, i, scores, points, ids, ct, labels):
    p = points[i]
    x, y, k = p[1]
    x0, y0 = np.clip((p[1,:2]+p[2,:2])//2 - 40, 0, 176)
    raw = ct[k,y0:y0+80,x0:x0+80]
    m = labels[k,y0:y0+80,x0:x0+80]
    overlay = np.zeros((*m.shape,4),dtype=np.uint8)
    overlay[m==ids[i,1]] = [20,217,213,140]
    if ids[i,1] != ids[i,2]:
        overlay[m==ids[i,2]] = [248,149,49,155]
    xy = p[:,:2]-[x0,y0]+0.5
    line = " ".join(f'{xx},{yy}' for xx,yy in xy)
    dots = "".join(f'<circle cx="{xx}" cy="{yy}" r="0.95" fill="white" stroke="#081728" stroke-width=".35"/>'
                   for xx,yy in xy)
    a,b = xy[1],xy[2]
    return f"""<article><h3>{title}</h3><svg viewBox="0 0 80 80" role="img" aria-label="CT cross-section with the proposed link">
      <image href="{png(raw)}" width="80" height="80"/>
      <image class="mask" href="{png(overlay)}" width="80" height="80"/>
      <g class="path"><polyline points="{line}" stroke="#171819" stroke-width="1.15" fill="none"/>
      <polyline points="{line}" stroke="white" stroke-width=".5" fill="none"/>
      <line x1="{a[0]}" x2="{b[0]}" y1="{a[1]}" y2="{b[1]}" stroke="#f63773" stroke-width=".78"/>{dots}</g></svg>
      <p><b>Sheet {ids[i,1]} &rarr; {ids[i,2]}</b> &nbsp; Score {scores[i]:.2f}<br>
      Slice {k}, center link ({x}, {y}) &rarr; ({p[2,0]}, {p[2,1]})</p></article>"""


def main():
    records = json.loads((RESULTS/'summary.json').read_text())
    cube = CUBES[1]
    ct, labels = read(cube,'volume'), read(cube)
    with np.load(RESULTS/'example.npz', allow_pickle=False) as data:
        p, ids, s = data['points'], data['ids'], data['score']
    rank = np.argsort(-s,kind='stable')
    diff = ids[rank,1] != ids[rank,2]
    # Top true and false alerts, then the median-ranked overlooked switch.
    missed = rank[diff & (np.arange(len(rank))>=int(.05*len(rank)))]
    cases = [('Flagged switch',rank[diff][0]),('False alarm',rank[~diff][0]),
             ('Missed switch',missed[len(missed)//2])]
    examples = ''.join(card(name,i,s,p,ids,ct,labels) for name,i in cases)
    rows = ''
    for step in (4,8,12):
        sub = [r for r in records if r['step']==step]
        td = ''.join(f'<td>{q["precision"]:.2%}</td>' for q in sub)
        rows += f'<tr><th>{step} voxels</th><td>{sub[0]["windows"]:,}</td>{td}<td>{sub[-1]["recall"]:.2%}</td></tr>'
    page = f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SheetCheck • Scroll 1 review</title>
<style>
body{{background:#f6f5f1;color:#152c3b;font:16px/1.55 system-ui,sans-serif;max-width:1120px;margin:4vw auto;padding:0 4vw}}
h1{{font-size:clamp(32px,5vw,54px);line-height:1.08;letter-spacing:-.038em;margin:12px 0}}
p{{max-width:84ch}} h2{{margin:30px 0 0}} h3{{margin:0 0 12px}}
small{{letter-spacing:.11em;font-weight:700;color:#15605a}}
section{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,260px),1fr));gap:18px;margin-top:18px}}
article{{padding:15px;background:white;border-radius:10px}}article p{{font-size:14px;margin:8px 0 0}}
svg{{width:100%}}image{{image-rendering:pixelated}}label{{margin-right:20px}}
#labels:not(:checked)~section .mask,#paths:not(:checked)~section .path{{display:none}}
table{{width:100%;border-collapse:collapse;text-align:right;white-space:nowrap}}td,th{{border-bottom:1px solid #c7c6c0;padding:9px}}
td:nth-child(6){{color:#075e53;font-weight:bold;background:#deeee6}}
th:first-child{{text-align:left}}a{{color:#115d59}}footer{{margin:32px 0 0;border-top:1px solid #cacaca;padding-top:14px;font-size:14px}}
</style>
<small>SCROLL 1 &nbsp; / &nbsp; PHercParis4 &nbsp; / &nbsp; GEOMETRY REVIEW</small>
<h1>Where did the trace change sheets?</h1>
<p>SheetCheck ranks bends where a proposed link runs across the local sheet direction.
At 8-voxel spacing, about <b>30 of 100 reviewed links</b> crossed between annotated instances.
Sorting by edge length found about 22, and sorting by turning angle found about 27.</p>
<h2>Examine the evidence</h2>
<p>Toggle the overlays to inspect the raw CT. Pink marks the tested link, white shows its neighbors.
Teal marks the starting instance and orange marks a different destination. Coordinates use local NRRD
columns and rows in cube {cube}. Each view spans 80 × 80 voxels.</p>
<input id="paths" type="checkbox" checked><label for="paths">Show trace</label>
<input id="labels" type="checkbox" checked><label for="labels">Show sheet labels</label>
<section>{examples}</section>
<h2>Precision at a 5% review budget</h2>
<p>Eight cubes, 16 cross-sections per cube and both scan directions. The final column gives the share of
all instance changes that SheetCheck caught. Scores include ties in proportion to the available slots.</p>
<div style="overflow:auto"><table><thead><tr><th>Spacing</th><th>Links</th><th>Random</th><th>Length</th>
<th>Angle</th><th>SheetCheck</th><th>Recall</th></tr></thead><tbody>{rows}</tbody></table></div>
<p>These are links proposed by a simple nearest-run tracer on the union of manual masks. The scorer sees four
3D coordinates only. The test measures instance-ID changes on those links. Samples overlap, real production
meshes can differ, and about 70% of reviewed links at spacing 8 retained their ID. Geometry alone cannot
confirm an error. Review in context before changing any mesh.</p>
<footer>Local research preview. CT from EduceLab-Scrolls, © EduceLab / The University of Kentucky.
<a href="https://doi.org/10.48550/arXiv.2304.02084">Parsons et al. (2023)</a>.
Harmonized annotations from the <a href="https://scrollprize.org/data_datasets">Vesuvius Challenge</a>.
Cropped cross-sections and overlays under <a href="https://creativecommons.org/licenses/by-nc/4.0/">CC BY-NC 4.0</a>.
<a href="per_cube.csv">Per-cube data</a>.</footer></html>"""
    (RESULTS/'review.html').write_text(page, encoding='utf-8')


if __name__=='__main__':
    main()
