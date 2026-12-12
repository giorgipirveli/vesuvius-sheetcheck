"""Local tests, including a complete TifXYZ load and CSV round trip."""
import csv
from pathlib import Path
import tempfile
import unittest

import numpy as np
from PIL import Image

from benchmark import budget_metrics, links
from sheetcheck import rank, read_grid, risk, save_csv
from unwrap import interrupt
from retrace import redirect, export_obj


class SheetTests(unittest.TestCase):
    def setUp(self):
        self.p = np.array([[0,0,0],[1,0,0],[2,5,0],[3,5,0]], float)

    def test_sideways_step(self):
        self.assertAlmostEqual(risk(self.p).item(),5)
        np.testing.assert_allclose(risk(self.p[::-1,::-1]+20),5)
        np.testing.assert_allclose(risk(3*self.p),15)

    def test_irregular_flat(self):
        p = self.p.copy()
        p[:,1] = 0
        p[2:,0] += 6
        self.assertEqual(risk(p).item(),0)

    def test_invalid(self):
        for invalid in (-1, np.nan, np.inf, 1.0):
            p = self.p.copy()
            p[0] = invalid if invalid != 1 else p[1]
            self.assertTrue(np.isnan(risk(p)))

    def test_mesh(self):
        # Keep test files inside the project, never touch downloaded inputs.
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as d:
            path = Path(d)
            arr = np.stack((self.p,self.p+10),axis=0).astype(np.float32)
            for k,axis in enumerate('xyz'):
                Image.fromarray(arr[:,:,k]).save(path/(axis+'.tif'))
            mask = np.full((2,4),255,dtype=np.uint8)
            mask[1,0] = 0
            Image.fromarray(mask).save(path/'mask.png')
            mesh = read_grid(path)
            best = rank(mesh)
            self.assertEqual(best, [(5.,0,1,0)])
            self.assertEqual(rank(mesh.swapaxes(0,1)),[(5.,1,0,1)])
            save_csv(mesh,best,path/'out.csv')
            with (path/'out.csv').open(newline='') as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows),1)
            self.assertEqual([int(rows[0][k]) for k in ('row_a','col_a','row_b','col_b')],[0,1,0,2])

    def test_tracer(self):
        mask = np.zeros((16,12),dtype=bool)
        mask[:8,2:5] = True
        mask[8:,5:8] = True
        windows = links(mask,4)
        self.assertEqual(windows.shape,(4,4,3))
        np.testing.assert_allclose(risk(windows),3)
        self.assertEqual(links(mask & False,4).shape,(0,4,3))

    def test_patch_safety(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as d:
            source = Path(d)
            dest = source/'edited'
            for i,axis in enumerate('xyz'):
                Image.fromarray(self.p[None,:,i].astype(np.float32)).save(source/(axis+'.tif'))
            self.assertEqual(interrupt(source,dest,1),(1,1))
            np.testing.assert_equal(read_grid(source)[0],self.p)
            self.assertEqual((read_grid(dest)[0,2]==-1).all(),True)
            with self.assertRaises(FileExistsError):
                interrupt(source,dest,1)

    def test_redirect_only_with_support(self):
        old = np.array([[[1,0,0],[4,4,0],[3,8,0],[6,12,0]]])
        guess = np.array([[[1,0,0],[4,4,0],[7,8,0],[10,12,0]]])
        m = np.ones((14,14),bool)
        np.testing.assert_equal(redirect(old,guess,m),old)
        m[5:8,:5] = False
        np.testing.assert_equal(redirect(old,guess,m),guess)
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as d:
            out = Path(d)/'links.obj'
            export_obj(out,guess,0)
            self.assertTrue(out.read_text().endswith('l 1 2 3 4\n'))
            with self.assertRaises(FileExistsError):
                export_obj(out,guess,0)

    def test_average_tied_scores(self):
        m = budget_metrics(np.array([1,0,0,1],bool),np.array([3.,2.,2.,2.]),0.5)
        self.assertAlmostEqual(m['expected_hits'],4/3)
        self.assertAlmostEqual(m['precision'],2/3)
        self.assertAlmostEqual(m['recall'],2/3)


if __name__ == '__main__':
    unittest.main()
