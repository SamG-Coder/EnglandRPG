"""Small finished scenes for scan.py. Run with python tools/test_scan.py."""
import json
from pathlib import Path
import tempfile
import unittest

import scan
import numpy as np


def mesh(points, faces, uv=None, material=-1):
    v = np.zeros((len(points), 16), '<f4')
    v[:, :3], v[:, 6], v[:, 14] = points, 1., material
    if uv is not None:
        v[:, 12:14] = uv
    return v, np.array(faces, '<u4')


def square(x, y, size=1., uv=None, material=-1):
    return mesh([[x, y, 0], [x+size, y, 0], [x+size, y+size, 0], [x, y+size, 0]],
                [[0, 1, 2], [0, 2, 3]], uv, material)


def join(pieces):
    v, f, n = [], [], 0
    for a, b in pieces:
        v.append(a)
        f.append(b+n)
        n += len(a)
    return np.concatenate(v), np.concatenate(f)


def row(x, y, angle=0.):
    return [x, y, 0., angle, 1., 0., 0.]


class Scan(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)/'small.json'

    def make(self, parts, patches=None, barriers=(), near=None, height_file=False):
        v, f = join(parts.values())
        site = dict(lower=[-8., -8.], pitch=.25, shape=[65, 65], barriers=list(barriers),
                    patches=patches or {})
        if height_file:
            np.zeros((65, 65), '<i2').tofile(self.path.with_suffix('.heights'))
        else:
            site['height_mm'] = [0]*65**2
        data = dict(site=site, vertices=len(v), triangles=len(f),
                    parts=[dict(name=k, triangles=len(a[1]), role='surface') for k, a in parts.items()])
        self.path.write_text(json.dumps(data), encoding="utf8")
        with self.path.with_suffix('.bin').open('wb') as out:
            v.tofile(out)
            f.tofile(out)
        return scan.Scan(self.path, near)

    def test_fold_and_clearance(self):
        bent = mesh([[0, -1, 0], [0, 1, 0], [-1, 0, .4], [1, 0, .4]], [[0, 1, 2], [1, 0, 3]])
        one = self.make({'Bent': bent}, height_file=True)
        self.assertEqual([h.what for h in one.hits], ['Coarse'])
        self.assertIn('0.50 m', one.hits[0].detail)
        far = self.make({'Bent': bent}, barriers=[[-2, -2, 2, 2]])
        self.assertLess(far.hits[0].score, one.hits[0].score*.25)
        self.assertFalse(self.make({'Bent': bent}, near=(6, 6, 1)).hits)

    def test_split_hard_edge_is_flat(self):
        a = mesh([[0, 0, 0], [1, 0, 0], [0, 1, 0]], [[0, 1, 2]])
        b = mesh([[1, 0, 0], [0, 0, 0], [0, 0, 1]], [[0, 1, 2]])
        b[0][:, 4:7] = [0, 1, 0]
        self.assertFalse(self.make({'Boards': join([a, b]), 'Glass': square(2, 3, material=-2)}).hits)

    def test_chart_cut_keeps_the_fold(self):
        a = mesh([[0, -1, 0], [0, 1, 0], [-1, 0, .4]], [[0, 1, 2]])
        b = mesh([[0, 1, 0], [0, -1, 0], [1, 0, .4]], [[0, 1, 2]])
        b[0][:, 12] = 8
        hit, = self.make({'Split': join([a, b])}).hits
        self.assertIn('smooth fold', hit.detail)

    def test_open_rim(self):
        angle = np.arange(8)*np.pi/4
        p = [[np.cos(a), np.sin(a), 0] for a in angle]+[[0, 0, 0]]
        pond = mesh(p, [[8, j, (j+1) % 8] for j in range(8)])
        hit, = self.make({'Pool': pond}).hits
        self.assertIn('open rim', hit.detail)

    def test_steps_across_variants(self):
        cells = [(i, j) for i in range(5) for j in range(5-i)]
        parts = {f'Stone {k}': square(0, 0, .4) for k in range(len(cells))}
        rows = {k: [row(x*.5, y*.5)] for k, (x, y) in zip(parts, cells)}
        hit, = self.make(parts, rows).hits
        self.assertEqual(hit.what, 'Squares')
        self.assertIn('0.5 m', hit.detail)
        self.assertIn('10/20', hit.detail)
        straight = {k: [row(i % 5, i//5)] for i, k in enumerate(parts)}
        self.assertFalse(self.make(parts, straight).hits)
        for i, k in enumerate(parts):
            rows[k][0][3] = i*.12
        self.assertFalse(self.make(parts, rows).hits)

    def test_ground_seams(self):
        pieces = []
        for x in range(5):
            for y in range(5):
                a, b = square(x, y)
                a[:, 8:11] = .6 if x+y < 5 else .25
                pieces.append((a, b))
        hit, = self.make({'Ground | lane': join(pieces)}).hits
        self.assertIn('ground seams', hit.detail)
        for v, _ in pieces:
            v[:, 8:11] = .5
        self.assertFalse(self.make({'Ground': join(pieces)}).hits)
        for k, (v, _) in enumerate(pieces):
            v[:, 14] = int(k//5+k % 5 < 5)
        self.assertEqual(self.make({'Ground': join(pieces)}).hits[0].what, 'Squares')

    def test_same_turn_and_order(self):
        part = {'Tuft 1': square(0, 0, .2)}
        hit, = self.make(part, {'Tuft 1': [row(0, 0), row(1, 0, np.pi*2)]}).hits
        self.assertIn('1 variants in 2', hit.detail)
        hit, = self.make(part, {'Tuft 1': [row(0, 0), row(1, 0, 1.), row(2, 0, 2.)]}).hits
        self.assertIn('regular triple', hit.detail)
        self.assertFalse(self.make(part, {'Tuft 1': [row(0, 0), row(1, 0, 1.)]}).hits)

    def test_repeated_chart(self):
        hit, = self.make({'Roof': square(0, 0, 2, [[0, 0], [3, 0], [3, 3], [0, 3]], 4)}).hits
        self.assertIn('3.0 tiles', hit.detail)

    def test_disconnected_swatch(self):
        uv = np.array([[0, 0], [.5, 0], [.5, .5], [0, .5]])
        hit, = self.make({'Flags': join([square(0, 0, 1, uv, 2), square(2, 0, 1, uv+1, 2)])}).hits
        self.assertIn('swatch', hit.detail)

    def test_stretch_and_rectangular_map(self):
        slab = mesh([[0, 0, 0], [1, 0, 0], [0, 1, 0]], [[0, 1, 2]], [[0, 0], [.25, 0], [0, 1]], 7)
        hit, = self.make({'Stone': slab}).hits
        self.assertEqual(hit.what, 'Stretch')
        self.assertIn('4.00x', hit.detail)
        self.path.with_suffix('.surfaces.json').write_text(json.dumps(dict(maps=dict(
            stone=dict(address=7, metres=[4., 1.])))), encoding="utf8")
        self.assertFalse(self.make({'Stone': slab}).hits)

    def test_placement(self):
        q = scan.placed(np.array([2., 1., .2]), np.array([[1., 3., 5., np.pi/2, 2., .1, .2]]))
        np.testing.assert_allclose(q, [[-1., 7., 6.]])

    def test_exactly_three_is_allowed(self):
        s = mesh([[0, 0, 0], [3, 0, 0], [0, 1, 0]], [[0, 1, 2]], [[0, 0], [1, 0], [0, 1]], 2)
        self.assertFalse(self.make({'Stone': s}).hits)
        s[0][1, 0] = 3.1
        self.assertEqual(self.make({'Stone': s}).hits[0].what, 'Stretch')

    def test_local_view_contains_only_the_copy_in_range(self):
        s = mesh([[0, 0, 0], [1, 0, 0], [0, 1, 0]], [[0, 1, 2]], [[0, 0], [.2, 0], [0, 1]], 2)
        scene = self.make({'Stone': s}, {'Stone': [row(-4, 0), row(4, 0)]}, near=(-4, 0, 1))
        hit, = scene.hits
        self.assertEqual(hit.what, 'Stretch')
        np.testing.assert_allclose(hit.point, [-4+1/3, 1/3, 0])
        scene.picture(self.path.with_suffix('.png'))
        self.assertTrue(self.path.with_suffix('.png').read_bytes().startswith(b'\x89PNG'))
        self.assertIn('Total 1', list(scene.report())[-1])


if __name__ == '__main__':
    unittest.main()
