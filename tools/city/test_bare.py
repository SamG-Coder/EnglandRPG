"""python tools/city/test_bare.py: empty ground is found, however wide the country around it is."""
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

import bare


def flat(x0, y0, x1, y1, z=0.):
    v = np.zeros((4, 16), '<f4')
    v[:, :2] = [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]
    v[:, 2], v[:, 6], v[:, 8:11] = z, 1., (.2, .3, .1)
    return v, np.array([[0, 1, 2], [0, 2, 3]], '<u4')


class Bare(unittest.TestCase):
    def test_a_lake_of_fifty_kilometres_lies_on_a_small_sheet(self):
        # ground in squares of a metre, a lake from x = 20 on and one stone
        grid = [flat(x, y, x+1, y+1) for x in range(40) for y in range(40)]
        parts = [('Ground | field', grid), ('Loch', [flat(20., -25000., 50000., 25000.)]), ('Stone', [flat(-.1, -.1, .1, .1)])]
        corners, faces, listed, n = [], [], [], 0
        for name, meshes in parts:
            for v, f in meshes:
                corners.append(v)
                faces.append(f+n)
                n += len(v)
            listed.append(dict(name=name, role='surface', triangles=2*len(meshes)))
        site = dict(lower=[0., 0.], pitch=1., shape=[41, 41], plants=[],
                    patches={'Loch': [[0., 0., 0., 0., 1., 0., 0.]], 'Stone': [[5., 5., 0., 0., 1., 0., 0.]]})
        most, spread = [], bare.spread

        def counted(*args):
            out = spread(*args)
            most.append(len(out))
            return out
        bare.spread = counted
        try:
            with tempfile.TemporaryDirectory() as folder:
                scene = Path(folder)/'field.json'
                with open(scene.with_suffix('.bin'), 'wb') as file:
                    file.write(np.concatenate(corners).tobytes()+np.concatenate(faces).tobytes())
                scene.write_text(json.dumps(dict(vertices=n, triangles=sum(p['triangles'] for p in listed), parts=listed, site=site)), encoding='utf8')
                scan = bare.Scan(scene)
                far = scan.bare()
                del scan.corners, scan.parts
        finally:
            bare.spread = spread
        self.assertLess(sum(most), 2_000_000)
        cell = lambda x, y: far[int(x/bare.STEP), int(y/bare.STEP)]
        self.assertLess(cell(5., 5.), .6)
        self.assertGreater(cell(8., 30.), 10.)
        self.assertLess(cell(30., 30.), .6, 'the lake is something to look at')
        # The flat stone breaks up no lawn, and a lake is none.
        lawn = scan.lawn()
        self.assertGreater(lawn[int(5./bare.STEP), int(5./bare.STEP)], 10.)
        self.assertLess(lawn[int(30./bare.STEP), int(30./bare.STEP)], .6)


if __name__ == '__main__':
    unittest.main()
