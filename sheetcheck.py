"""Rank suspect links on a structured papyrus mesh using only local geometry."""
import argparse
import csv
from pathlib import Path

import numpy as np
from PIL import Image


def risk(points):
    """For each P,A,B,Q window return transverse displacement across A->B in input units.

    Both adjacent secants estimate a local tangent. A displacement pointing
    along both tangents has score zero even if the sampling interval varies.
    """
    points = np.asarray(points, dtype=np.float64)
    if points.shape[-2:] != (4, 3):
        raise ValueError("Expected (...,4,3) windows")
    valid = np.isfinite(points).all(axis=(-2,-1)) & ~(points == -1).all(-1).any(-1)
    left, bridge, right = np.moveaxis(np.diff(np.where(valid[...,None,None], points, 0), axis=-2), -2, 0)
    a, b, c = [np.linalg.norm(v, axis=-1) for v in (left, bridge, right)]
    valid &= np.minimum(np.minimum(a, b), c) > 1e-9
    with np.errstate(invalid="ignore", divide="ignore"):
        dl = np.linalg.norm(np.cross(bridge, left), axis=-1) / a
        dr = np.linalg.norm(np.cross(bridge, right), axis=-1) / c
    return np.where(valid, (dl + dr) / 2, np.nan)


def read_grid(folder):
    folder = Path(folder)
    def load(name):
        path = next((folder / (name+s) for s in ('.tif', '.tiff', '.png')
                     if (folder / (name+s)).is_file()), None)
        if path is not None:
            with Image.open(path) as image:
                if image.mode not in ('F','I','I;16','L','1'):
                    raise ValueError(f'Expected one channel in {path}')
                return np.asarray(image, dtype=np.float32)
    coords = [load(k) for k in 'xyz']
    if any(c is None for c in coords):
        raise FileNotFoundError("Provide a folder with x.tif, y.tif and z.tif")
    grid = np.stack(coords, axis=-1)
    mask = load('mask')
    if mask is not None:
        if mask.shape != grid.shape[:2]:
            raise ValueError('Mask dimensions must match the grid')
        grid[mask == 0] = np.nan
    return grid


def rank(grid, top=50):
    """Keep top windows per strip before merging, bounding temporary array size."""
    if grid.ndim != 3 or grid.shape[-1] != 3 or top < 1:
        raise ValueError('Expected H x W x 3 grid and a positive top count')
    best = []
    for vertical, g in enumerate((grid, grid.swapaxes(0,1))):
        if g.shape[1] < 4:
            continue
        rows = max(1, 65536 // g.shape[1])
        for start in range(0,len(g),rows):
            sub = g[start:start + rows]
            win = np.lib.stride_tricks.sliding_window_view(sub,4,axis=1).swapaxes(-1,-2)
            score = risk(win)
            indices = np.flatnonzero(score > 0)
            if not len(indices):
                continue
            shortlist = indices[np.argsort(-score.ravel()[indices], kind='stable')[:top]]
            for i, j in zip(*np.unravel_index(shortlist,score.shape)):
                row, col = (j+1, start+i) if vertical else (start+i, j+1)
                best.append((float(score[i,j]), int(row), int(col), vertical))
            best = sorted(best, key=lambda t:(-t[0], *t[1:]))[:top]
    return best


def save_csv(grid, best, out):
    with Path(out).open('w', newline='', encoding='utf-8') as f:
        csv_out = csv.writer(f)
        csv_out.writerow('risk,row_a,col_a,row_b,col_b,x_a,y_a,z_a,x_b,y_b,z_b'.split(','))
        for score, r, c, vertical in best:
            y, x = r + vertical, c + 1 - vertical
            csv_out.writerow([round(score,6),r,c,y,x,*grid[r,c],*grid[y,x]])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mesh', type=Path, help='Folder with x/y/z.tif and optional mask.tif or mask.png')
    parser.add_argument('--top', type=int, default=50)
    parser.add_argument('--out', type=Path, default=Path('review.csv'))
    args = parser.parse_args()
    mesh = read_grid(args.mesh)
    hits = rank(mesh,args.top)
    save_csv(mesh,hits,args.out)
    print(f'{len(hits)} geometric candidates in {args.out}')
