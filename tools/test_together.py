"""python tools/test_together.py: additions lie over a village as the game lays them."""
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

import together

SQUARE = np.array([[0, 1, 2], [0, 2, 3]], '<u4')


def corners(x0, y0, x1, y1, z, address):
    v = np.zeros((4, 16), '<f4')
    v[:, :3] = [[x0, y0, z], [x1, y0, z], [x1, y1, z], [x0, y1, z]]
    v[:, 14] = address
    return v


def write(path, head, *meshes):
    v = np.concatenate([m for _, m in meshes])
    f = np.concatenate([SQUARE+4*k for k in range(len(meshes))]).astype('<u4')
    head |= dict(vertices=len(v), triangles=len(f), parts=[dict(name=name, triangles=2, role='surface') for name, _ in meshes])
    path.write_text(json.dumps(head), encoding='utf8')
    path.with_suffix('.bin').write_bytes(v.tobytes()+f.tobytes())
    return path


class Together(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        at = Path(self.folder.name)
        maps = dict(maps=dict(ground=dict(address=16, metres=[1., 1.]), chalk=dict(address=48, metres=[1., 1.])))
        (at/'village.surfaces.json').write_text(json.dumps(maps), encoding='utf8')
        site = dict(lower=[0., 0.], pitch=1., shape=[5, 4], height_mm=[0]*20, barriers=[[.9, .9, 1.1, 1.1], [3., 0., 4., 1.]],
                    plants=[dict(species='sloe', root=[1., 1., 0.]), dict(species='sloe', root=[3., 2., 0.])],
                    patches=dict(Herb=[[.5, .5, 0, 0, 1, 0, 0], [3., 1., 0, 0, 1, 0, 0]]))
        write(at/'village.json', dict(version=1, site=site), ('Ground | village', corners(0, 0, 4, 3, 0., 16)), ('Herb', corners(0, 0, .1, .1, .2, 48)))
        yard = [[-.5, -.5], [2., -.5], [2., 2.], [-.5, 2.]]
        write(at/'yard.json', dict(version=1, maps=[['chalk', '']], ground=dict(lower=[1., 1.], shape=[2, 2], height_mm=[-300, -300, 200, 200]),
                                   fields=[dict(lower=[4., 0.], shape=[4, 1], height_mm=[700]*4)], barriers=[[1., 1., 2., 2.]], interiors=[],
                                   patches=dict(Herb=[[2.5, 2.5, 0, 0, 1, 0, 0]], Post=[[1., 1., 0, 0, 1, 0, 0]]), bare=[yard],
                                   sunk=[[[.5, .5], [1.5, .5], [1.5, 1.5], [.5, 1.5]]], smokes=[[1., 1., 3., .5]]),
              ('Ground | yard', corners(1, 1, 2, 2, -.3, 0)), ('Post', corners(0, 0, .1, .1, 1., 0)))
        self.out = together.joined(at/'village.json', at/'all'/'village.json', [at/'yard.json'])
        self.head = json.loads(self.out.read_text(encoding='utf8'))

    def tearDown(self):
        self.folder.cleanup()

    def test_what_grew_there_is_gone_and_the_rest_is_there(self):
        site = self.head['site']
        self.assertEqual([r[:2] for r in site['patches']['Herb']], [[3., 1.], [2.5, 2.5]])
        self.assertEqual([p['root'][0] for p in site['plants']], [3.])
        self.assertEqual(site['barriers'], [[3., 0., 4., 1.], [1., 1., 2., 2.]])
        self.assertEqual(site['smokes'], [[1., 1., 3., .5]])

    def test_the_ground_is_the_higher_one_but_where_the_old_one_sinks(self):
        site = self.head['site']
        self.assertEqual((site['shape'], site['lower']), ([8, 4], [0., 0.]))
        z = np.array(site['height_mm']).reshape(4, 8)
        self.assertEqual(z[1, 1:3].tolist(), [-300, 0])
        self.assertEqual(z[2, 1:3].tolist(), [200, 200])
        self.assertEqual(z[0].tolist(), [0, 0, 0, 0, 700, 700, 700, 700])

    def test_a_hole_leaves_the_rest_of_each_box(self):
        boxes = together.opened([[0., 0., 10., 4.], [20., 0., 21., 1.]], [[2., 1., 5., 3.]])
        area = lambda all_: float(((all_[:, 2]-all_[:, 0])*(all_[:, 3]-all_[:, 1])).sum())
        self.assertEqual((len(boxes), area(boxes)), (5, 35.))

    def test_a_field_that_says_nothing_of_a_place_leaves_it(self):
        site = dict(lower=[0., 0.], pitch=1., shape=[3, 1], height_mm=np.array([[10, 20, 30]]))
        field = dict(lower=[0., 0.], shape=[3, 1], height_mm=[-400_000, -5, 40])
        together.raised(site, field, together.Outlines([[[-1., -1.], [1.5, -1.], [1.5, 1.], [-1., 1.]]]))
        self.assertEqual(site['height_mm'].tolist(), [[10, -5, 40]])

    def test_corners_have_the_maps_of_the_village(self):
        n, m = self.head['vertices'], self.head['triangles']
        self.assertEqual((n, m, len(self.head['parts'])), (16, 8, 4))
        raw = self.out.with_suffix('.bin').read_bytes()
        v = np.frombuffer(raw, '<f4', 16*n).reshape(n, 16)
        f = np.frombuffer(raw, '<u4', 3*m, 64*n).reshape(m, 3)
        self.assertEqual(v[:, 14].tolist(), [16.]*4+[48.]*12)
        self.assertEqual(f.min(1).tolist(), [0, 0, 4, 4, 8, 8, 12, 12])
        self.assertTrue(self.out.with_suffix('.surfaces.json').exists())


if __name__ == '__main__':
    unittest.main()
