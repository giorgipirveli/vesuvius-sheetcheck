"""Measure triage on real labelled CT cross-sections with a deliberately simple tracer."""
import csv
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np
from cubes import CUBES, DATA, HERE, MANIFEST
from sheetcheck import risk

RESULTS = HERE / "results"
STEPS = (4, 8, 12)
METHODS = ('random','length','angle','tangent')
BUDGET = 0.05


def read(cube, kind='mask'):
    name = f'{cube}_{kind}.nrrd'
    blob = (DATA / name).read_bytes()
    expected = json.loads(MANIFEST.read_text())[name]
    if hashlib.sha256(blob).hexdigest() != expected['sha256']:
        raise ValueError(f'Checksum mismatch for {name}')
    header, body = blob.split(b'\n\n', 1)
    h = dict(line.split(': ',1) for line in header.decode('ascii').splitlines() if ': ' in line)
    if h['sizes'] != '256 256 256' or h['encoding'] != 'gzip':
        raise ValueError('Only 256^3 gzip cubes supported')
    dtype = {'uint16':'<u2','unsigned char':'u1'}[h['type']]
    if h.get('endian','little') != 'little':
        raise ValueError('Unsupported byte order')
    return np.frombuffer(gzip.decompress(body), dtype=dtype).reshape(256,256,256)


def centers(binary):
    """Contiguous non-background spans. Return rounded midpoints without instance IDs."""
    diff = np.diff(np.pad(binary.astype(np.int8), ((0,0),(1,1))),axis=1)
    rows, start = np.nonzero(diff == 1)
    _, end = np.nonzero(diff == -1)
    ok = (start > 0) & (end < binary.shape[1]) & (end-start >= 3)
    return rows[ok], ((start+end-1)//2)[ok]


def links(binary, step, retrace=False):
    """Propose A->B from nearest foreground runs. No ID or intensity enters this function."""
    r, x = centers(binary)
    # Flatten row and run coordinates into disjoint sorted intervals.
    width = binary.shape[1] * 3
    key = width*r+x
    if not key.size:
        empty = np.empty((0,4,3),int)
        return (empty,empty.copy()) if retrace else empty
    def nearest(rows, xx):
        target = width*rows + xx
        ix = np.searchsorted(key, target)
        lo, hi = np.maximum(0,ix-1), np.minimum(ix,len(key)-1)
        idx = np.where(abs(key[lo]-target) <= abs(key[hi]-target), lo, hi)
        return x[idx], (r[idx] == rows) & (abs(x[idx]-xx) <= 2*step)
    xb, ok_b = nearest(r+step, x)
    xp, ok_p = nearest(r-step, x)
    xq, ok_q = nearest(r+2*step, xb)
    v = ok_b & ok_p & ok_q
    xx = np.column_stack((xp,x,xb,xq))[v]
    yy = r[v,None] + step*np.array([-1,0,1,2])
    proposals = np.stack((xx, yy, np.zeros_like(xx)),axis=2)
    if not retrace:
        return proposals
    # Local predictor follows the incoming PA direction rather than the row normal.
    xa, ok_a = nearest(r+step, 2*x-xp)
    xafter, ok_after = nearest(r+2*step,xa)
    use = ok_a & ok_after & (abs(xa-x)<=2*step) & (xa!=xb)
    new = np.column_stack((xp,x,xa,xafter))
    revised = proposals.copy()
    revised[use[v],:,0] = new[use & v]
    return proposals,revised


def sample(mask, step):
    batches = []
    for k in range(8,256,16):
        for transpose in (False,True):
            img = mask[k].T if transpose else mask[k]
            p = links(img > 0, step)
            if transpose:
                p[:,:,[0,1]] = p[:,:,[1,0]]
            p[:,:,2] = k
            batches.append(p)
    return np.concatenate(batches)


def evaluate(mask, step):
    p = sample(mask,step)
    delta = p[:,2] - p[:,1]
    length = np.linalg.norm(delta,axis=1)
    score = risk(p)
    # Labels are consulted for scoring only after geometry is fixed.
    ids = mask[p[:,:,2],p[:,:,1],p[:,:,0]]
    assert np.all(ids>0) and np.isfinite(score).all()
    truth = ids[:,1] != ids[:,2]
    return p, ids, truth, length, score


def budget_metrics(truth, score, budget=BUDGET):
    """Average over all permutations of ties at a fixed reviewer budget."""
    n = len(truth)
    if n == 0:
        raise ValueError('No valid windows')
    k = max(1,int(n*budget))
    cutoff = np.partition(score, -k)[-k]
    higher, tied = score > cutoff, score == cutoff
    found = float(truth[higher].sum() + (k-higher.sum())*truth[tied].mean())
    return {'review':k, 'expected_hits':found, 'precision':found/k,
            'recall':found/int(truth.sum()) if truth.any() else 0.}


def chart(summary):
    """Stand-alone chart containing only aggregate measurements."""
    lines = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 324" role="img">',
             '<title>Precision at a five percent review budget by sampling interval</title>',
             '<rect width="900" height="324" fill="#f4f6f3" rx="14"/>',
             '<g fill="#142f39" font-family="Arial, sans-serif" font-size="16">',
             '<text x="26" y="38" font-size="22" font-weight="bold">How often did a reviewed link change sheet ID?</text>',
             '<text x="26" y="65">Top 5% per cube  /  Eight Scroll 1 cubes  /  Nearest-run proxy traces</text>']
    for j, step in enumerate(STEPS):
        x = 26 + 293*j
        lines.append(f'<text x="{x}" y="108" font-weight="bold">Spacing {step} voxels</text>')
        sub = [row for row in summary if row['step']==step]
        for k, (row,name) in enumerate(zip(sub,('Random','Length','Angle','SheetCheck'))):
            y = 144 + k*38
            bar = row['precision'] * 190
            color = '#12776e' if k == 3 else '#879da9'
            lines.extend([f'<text x="{x}" y="{y}">{name}</text>',
                          f'<rect x="{x+100}" y="{y-15}" width="{bar:.2f}" height="18" rx="3" fill="{color}"/>',
                          f'<text x="{x+207}" y="{y}">{row["precision"]:.2%}</text>'])
    lines.append('<text x="26" y="301" font-size="14">EduceLab-Scrolls  /  Vesuvius Challenge harmonized labels  /  Ties averaged at the review cutoff</text>')
    lines.append('</g></svg>')
    (RESULTS/'precision.svg').write_text('\n'.join(lines),encoding='utf-8')


def run():
    RESULTS.mkdir(exist_ok=True)
    rows = []
    for cube in CUBES:
        mask = read(cube)
        for step in STEPS:
            p, ids, truth, length, score = evaluate(mask,step)
            d = np.diff(p.astype(float),axis=1)
            d /= np.linalg.norm(d,axis=-1,keepdims=True)
            angle = np.arccos(np.clip((d[:,1,None,:]*d[:,::2,:]).sum(-1),-1,1)).mean(axis=1)
            for method, stat in zip(METHODS, (np.zeros_like(score), length, angle, score)):
                rows.append(dict(cube=cube,step=step,method=method,
                                 windows=len(truth),switches=int(truth.sum()),
                                 **budget_metrics(truth,stat)))
            if step==8 and cube==CUBES[1]:
                np.savez_compressed(RESULTS/'example.npz',points=p,ids=ids,length=length,score=score)
    with (RESULTS/'per_cube.csv').open('w', newline='') as f:
        out = csv.DictWriter(f,fieldnames=rows[0].keys())
        out.writeheader()
        out.writerows(rows)
    summary = []
    for step in STEPS:
        for method in METHODS:
            sub = [r for r in rows if r['step']==step and r['method']==method]
            t = {key:sum(s[key] for s in sub) for key in ('windows','switches','review','expected_hits')}
            a = dict(step=step,method=method,**t,
                     precision=t['expected_hits']/t['review'],recall=t['expected_hits']/t['switches'])
            summary.append(a)
            print(step,method,t['windows'],t['switches'],t['review'],
                  f"{t['expected_hits']:.2f} {a['precision']:.2%} {a['recall']:.2%}")
    chart(summary)
    (RESULTS/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')


if __name__=='__main__':
    run()
