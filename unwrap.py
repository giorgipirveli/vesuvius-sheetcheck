"""Write a separate TifXYZ working copy with risky links interrupted."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image

from sheetcheck import rank, read_grid


def cut(grid, candidates):
    """Keep the upstream endpoint. Preserve every original coordinate outside cuts."""
    edited = grid.copy()
    bad = ~np.isfinite(grid).all(-1) | (grid == -1).all(-1)
    removed = np.zeros(bad.shape,dtype=bool)
    for _,r,c,v in candidates:
        if not removed[r,c]:
            removed[r+v,c+1-v] = True
    edited[bad|removed] = -1
    return edited, int(removed.sum())


def write_patch(grid, folder, source):
    folder = Path(folder)
    valid = (grid != -1).any(-1) & np.isfinite(grid).all(-1)
    if not valid.any():
        raise ValueError("No remaining vertices")
    points = grid[valid]
    meta = dict(format='tifxyz',type='seg',uuid=folder.name,
                bbox=[points.min(0).tolist(),points.max(0).tolist()])
    original = Path(source)/'meta.json'
    if original.exists():
        src = json.loads(original.read_text())
        for key in ('scale','volume','volume_id'):
            if key in src:
                meta[key] = src[key]
    folder.mkdir(exist_ok=False)
    for i,axis in enumerate('xyz'):
        Image.fromarray(np.ascontiguousarray(grid[:,:,i],dtype=np.float32)).save(folder/(axis+'.tif'))
    (folder/'meta.json').write_text(json.dumps(meta, indent=2)+'\n')


def interrupt(source,destination,count):
    grid = read_grid(source)
    hits = rank(grid,count)
    edited, n = cut(grid,hits)
    write_patch(edited,destination,source)
    return len(hits),n


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mesh',type=Path)
    parser.add_argument('destination',type=Path)
    parser.add_argument('--edges',type=int,required=True,help='Positive review budget')
    args = parser.parse_args()
    flags,n = interrupt(args.mesh,args.destination,args.edges)
    print(f'{flags} flagged edges, {n} omitted vertices. Inspect the new patch before further growth.')
