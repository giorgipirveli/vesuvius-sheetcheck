"""Retrieve a fixed small subset of Scroll 1 from the public Vesuvius data server."""
import argparse
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen

BASE = ('https://dl.ash2txt.org/full-scrolls/Scroll1/PHercParis4.volpkg/'
        'volumetric-instance-labels/instance-labels-harmonized/')
CUBES = ('00768_02152_03536', '01744_02000_04048', '02000_02256_02256',
         '07376_03024_04048', '08400_04304_03280', '09168_02512_02768',
         '10192_02768_02512', '10448_04048_03280')
HERE = Path(__file__).resolve().parent
DATA = HERE / 'data'
MANIFEST = HERE / 'sources.json'


PATCH = '0003_fill_sel_20260512_105100_10'
PATCH_BASE = 'https://dl.ash2txt.org/datasets/spiral_datasets/PHercParis4/verified_patches/'


def fetch(include_ct=False, include_patch=False):
    DATA.mkdir(exist_ok=True)
    files = json.loads(MANIFEST.read_text()) if MANIFEST.exists() else {}
    pairs = [(c, 'mask') for c in CUBES]
    if include_ct:
        pairs.append((CUBES[1], 'volume'))
    urls = {f'{c}_{k}.nrrd': f'{BASE}{c}/{c}_{k}.nrrd' for c,k in pairs}
    if include_patch:
        (DATA / 'patch').mkdir(exist_ok=True)
        urls.update({f'patch/{n}': f'{PATCH_BASE}{PATCH}/{n}'
                     for n in ('x.tif','y.tif','z.tif','meta.json')})
    for name,url in urls.items():
        path = DATA / name
        if path.exists():
            blob = path.read_bytes()
        else:
            with urlopen(url, timeout=60) as r:
                blob = r.read(40_000_000)
        if not blob.startswith((b'NRRD',b'II',b'MM',b'{')) or len(blob) >= 40_000_000:
            raise ValueError(f'Unexpected file from {url}')
        digest = hashlib.sha256(blob).hexdigest()
        if name in files and files[name]['sha256'] != digest:
            raise ValueError(f'Unexpected hash for {name}')
        if not path.exists():
            path.write_bytes(blob)
        files[name] = dict(url=url, sha256=digest, bytes=len(blob))
        print(name, len(blob), digest, flush=True)
    MANIFEST.write_text(json.dumps(files, indent=2) + '\n')


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--ct', action='store_true', help='also fetch one CT cube for the illustration')
    p.add_argument('--patch',action='store_true',help='also fetch a verified 2026 TifXYZ patch')
    args = p.parse_args()
    fetch(args.ct,args.patch)
