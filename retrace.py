"""Redirect candidate tracing steps on binary foreground. Only metrics read IDs."""
import argparse
import csv
from pathlib import Path

import numpy as np
from PIL import Image

from benchmark import CUBES, RESULTS, STEPS, links, read, risk


def redirect(proposed, alternative, binary):
    """Require improved foreground support, local bending cost and tangent risk."""
    def cost(path):
        d = np.diff(path,axis=1)
        return np.linalg.norm(np.diff(d,axis=1),axis=2).sum(axis=1)
    accept = (cost(alternative)<cost(proposed)) & (risk(alternative)<risk(proposed))
    # Reject geometrically smooth shortcuts through air. Compare inner samples
    # at the interpolated centerline. A tie keeps the current link.
    def support(t):
        frac = np.arange(1,16)/16
        xy = np.rint(t[:,1,None,:2]*(1-frac[:,None]) +
                     t[:,2,None,:2]*frac[:,None]).astype(int)
        return binary[xy[:,:,1],xy[:,:,0]].sum(axis=1)
    accept &= support(alternative)>support(proposed)
    return np.where(accept[:,None,None],alternative,proposed)


def export_obj(path, traces, k):
    """Independent local polylines in slice coordinates. Never connect unrelated windows."""
    with Path(path).open('x', encoding='ascii') as f:
        f.write('# Four-point tracing proposals in local NRRD column row slice coordinates\n')
        for i,t in enumerate(traces):
            for x,y,_ in t:
                f.write(f'v {x} {y} {k}\n')
            base = i*4+1
            f.write(f'l {base} {base+1} {base+2} {base+3}\n')


def stats(mask,step):
    totals = np.zeros(6,dtype=np.int64)
    for k in range(8,256,16):
        for m in (mask[k],mask[k].T):
            old, predicted = links(m>0,step,True)
            new = redirect(old,predicted,m>0)
            def switched(t):
                ids = m[t[:,:,1],t[:,:,0]]
                assert (ids>0).all()
                return ids[:,1]!=ids[:,2]
            a,b = switched(old),switched(new)
            totals += [len(a), a.sum(), b.sum(), (a & ~b).sum(), (~a & b).sum(),
                       (old[:,2,0]!=new[:,2,0]).sum()]
    return totals


def experiment():
    RESULTS.mkdir(exist_ok=True)
    table = []
    for cube in CUBES:
        mask = read(cube)
        for step in STEPS:
            table.append([cube,step,*stats(mask,step)])
    with (RESULTS/'reroute.csv').open('w',newline='') as f:
        out = csv.writer(f)
        out.writerow(['cube','spacing','links','before','after','corrected','introduced','rerouted'])
        out.writerows(table)
    for step in STEPS:
        print(step, np.sum([t[2:] for t in table if t[1]==step],axis=0))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--obj',type=Path,help='Write local polylines to a new Wavefront OBJ file')
    parser.add_argument('--mask',type=Path,help='Single-channel binary PNG/TIFF for local OBJ proposals')
    parser.add_argument('--step',type=int,default=8)
    args = parser.parse_args()
    if args.step<1 or (args.mask and not args.obj):
        parser.error('Use a positive --step and specify --obj with --mask')
    if args.obj:
        if args.mask:
            with Image.open(args.mask) as im:
                binary = np.asarray(im)>0
            if binary.ndim!=2:
                parser.error('Expected a single-channel mask')
            k = 0
        else:
            k = 8
            binary = read(CUBES[1])[k]>0
        path, guess = links(binary,args.step,True)
        export_obj(args.obj,redirect(path,guess,binary),k)
    else:
        experiment()
