"""Checks of the furniture, the rooms and the paint, without the village."""

import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

import annex
import carve
import furniture
import gaol
import inn
import kit
import mural
import roof
import tackle
import wares


def rng(seed=3):
    return np.random.default_rng(seed)


def turned_away(mesh):
    """The share of a mesh whose faces look the other way than their corners."""
    v, f = mesh.arrays()
    p, n = v[:, :3][f].astype(float), v[:, 3:6][f].sum(1)
    flat = np.cross(p[:, 1]-p[:, 0], p[:, 2]-p[:, 0])
    size = np.linalg.norm(flat, axis=1)
    return size[(flat*n).sum(1) < 0.].sum()/size.sum()


class Pieces(unittest.TestCase):
    def test_no_two_pieces_of_a_kind_are_the_same(self):
        chance = rng()
        for make in (furniture.table, furniture.form, furniture.stool, furniture.chest, wares.cloak, wares.cup, wares.boots,
                     tackle.yoke, tackle.straw_bed, tackle.truss, tackle.distaff):
            with self.subTest(make=make.__name__):
                a, b = (make(chance).arrays()[0] for _ in range(2))
                n = min(len(a), len(b))
                self.assertGreater(np.abs(a[:n, :3]-b[:n, :3]).max(), .002)

    def test_every_face_looks_the_way_of_its_corners(self):
        chance = rng()
        for make in (furniture.table, furniture.settle, furniture.chair, furniture.aumbry, wares.cloak, wares.hat, carve.mary,
                     tackle.yoke, tackle.straw_bed, tackle.sickle, tackle.spade, tackle.larder):
            with self.subTest(make=make.__name__):
                self.assertLess(turned_away(wares.righted(make(chance))), .002)

    def test_a_carved_figure_has_the_height_that_was_asked_for(self):
        v, _ = carve.john(rng(), .8).arrays()
        self.assertAlmostEqual(float(np.ptp(v[:, 2])), .8, delta=.09)
        self.assertLess(len(v), 20_000)


class Cloth(unittest.TestCase):
    def test_folds_lie_all_over_a_blanket_and_not_in_one_knot(self):
        x, y = np.meshgrid(np.linspace(0., 1.9, 180), np.linspace(0., 1.3, 130), indexing='ij')
        for seed in range(6):
            high = wares.folds(x, y, rng(seed), .15, 1.25)
            self.assertTrue(0. <= high.min() and .7 < high.max() <= 1.)
            thirds = [part for row in np.array_split(high, 3) for part in np.array_split(row, 2, 1)]
            self.assertGreaterEqual(sum(part.max() > .5 for part in thirds), 4)

    def test_no_fold_is_as_steep_as_a_step(self):
        x, y = np.meshgrid(np.linspace(0., 1.2, 401), np.linspace(0., 1.2, 401), indexing='ij')
        for seed in range(6):
            high = .017*wares.folds(x, y, rng(seed), .16, 1.25)
            self.assertLess(np.hypot(*np.gradient(high, .003)).max(), 1.)


class Inn(unittest.TestCase):
    def test_there_is_floor_before_every_seat_and_no_two_have_one_name(self):
        h = inn.Inn(13.829, rng(), roof.Look(1))
        h.fit_out()
        names = [s['id'] for s in h.seats]
        self.assertEqual(len(names), len(set(names)))
        self.assertGreaterEqual(sum('bed' in s for s in h.seats), 3)
        low, high = (np.array([q[k] for q in h.shut], float) for k in (0, 1))
        for s in h.seats:
            far = np.hypot(*np.maximum(np.maximum(low-s['feet'], s['feet']-high), 0.).T).min()
            self.assertGreater(far, .24, s['id'])


class Kidcote(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.it = gaol.Gaol(rng())

    def test_nobody_gets_out_and_everybody_has_floor_to_stand_on(self):
        v, f = self.it.mesh.arrays()
        self.assertLess(turned_away(self.it.mesh), .004)
        self.assertLess(len(f), 400_000)
        names = [name for name, *_ in self.it.stands()]
        self.assertEqual(names[0], 'cell')
        self.assertEqual(len(set(names)), 4)
        low, high = (np.array([q[k] for q in self.it.shut()], float) for k in (0, 1))
        for name, p, way in self.it.stands():
            p = np.array(p)
            far = np.hypot(*np.maximum(np.maximum(low-p, p-high), 0.).T).min()
            self.assertGreater(far, .24, name)
            self.assertTrue((p > .27).all() and p[0] < gaol.WIDE-.27 and p[1] < gaol.DEEP-.27, name)
            # and nobody has his head in the vault
            self.assertGreater(float(min(gaol.vault(p[1]-.2), gaol.vault(p[1]+.2))), 1.72, name)

    def test_light_comes_in_only_by_the_window(self):
        v, f = self.it.mesh.arrays()
        p = v[:, :3].astype(float)
        o, e = p[f[:, 0]], (p[f[:, 1]]-p[f[:, 0]], p[f[:, 2]]-p[f[:, 0]])
        eye = np.array([3., 2., 1.2])

        def out(way):
            h = np.cross(way, e[1])
            det = (e[0]*h).sum(1)
            ok = abs(det) > 1e-12
            inv = np.where(ok, 1./np.where(ok, det, 1.), 0.)
            s = eye-o
            a = (s*h).sum(1)*inv
            q = np.cross(s, e[0])
            b, t = q@way*inv, (q*e[1]).sum(1)*inv
            return not (ok & (a >= 0.) & (b >= 0.) & (a+b <= 1.) & (t > 1e-6)).any()
        chance = rng(5)
        ways = kit.unit(chance.normal(0., 1., (260, 3)))
        for way in ways:
            if out(way):
                at = eye+way*(gaol.WIDE+.4-eye[0])/way[0]
                self.assertGreater(way[0], 0.)
                self.assertLess(abs(at[1]-gaol.WINDOW.at), gaol.WINDOW.half)
        o1 = gaol.WINDOW
        clear = kit.unit(np.array([gaol.WIDE+.4, o1.at+.07, .5*(o1.sill+o1.spring)+.10])-eye)
        self.assertTrue(out(clear))


class Paint(unittest.TestCase):
    def setUp(self):
        # a wall 2 m by 2 m with a window from .8 to 1.2
        x, z = np.meshgrid(np.linspace(0., 2., 21), np.linspace(0., 2., 21), indexing='ij')
        self.corners = np.stack([x, 0*x, z], -1).reshape(-1, 3)
        f = furniture.grid(21, 21)
        middle = self.corners[f].mean(1)
        self.faces = f[(np.abs(middle[:, [0, 2]]-1.) > .2).any(1)]
        self.wall = mural.Wall(self.corners, self.faces, (0., 0., 0.), (1., 0., 0.), (0., -1., 0.), (2., 2.))

    def test_paint_lies_before_the_wall_and_not_in_its_window(self):
        mesh = kit.Mesh()
        brush = mural.Mural(mesh, self.wall, rng(), age=0.)
        brush.fill(np.array([[.2, .2], [1.8, .2], [1.8, 1.8], [.2, 1.8]]), mural.RED)
        brush.line([(.1, 1.), (1.9, 1.)], wide=.02, soft=False)
        v, f = mesh.arrays()
        self.assertGreater(len(f), 200)
        self.assertTrue(((v[:, 1] < -.001) & (v[:, 1] > -.004)).all())
        middle = v[:, :3][f].mean(1)
        self.assertFalse((np.abs(middle[:, [0, 2]]-1.) < .17).all(1).any())

    def test_old_paint_is_partly_gone(self):
        left = []
        for age in (0., .8):
            mesh = kit.Mesh()
            mural.Mural(mesh, self.wall, rng(), age).fill(np.array([[.1, .1], [.7, .1], [.7, 1.9], [.1, 1.9]]), mural.RED)
            v, f = mesh.arrays()
            p = v[:, :3][f].astype(float)
            left.append(.5*np.linalg.norm(np.cross(p[:, 1]-p[:, 0], p[:, 2]-p[:, 0]), axis=1).sum())
        self.assertLess(left[1], .9*left[0])

    def test_an_outline_has_the_area_of_what_it_goes_round(self):
        x, y = np.meshgrid(np.arange(61), np.arange(61), indexing='ij')
        t = mural.outline(np.clip(20.5-np.hypot(x-30, y-30), 0., 1.))
        a, b = t[:, 1]-t[:, 0], t[:, 2]-t[:, 0]
        area = .5*np.abs(a[:, 0]*b[:, 1]-a[:, 1]*b[:, 0]).sum()
        self.assertAlmostEqual(area/(np.pi*400.), 1., delta=.01)


class Village:
    maps = {'timber': dict(sha256='ab'), 'endgrain': dict(sha256='cd')}

    def surface(self, name):
        return np.array([.2, .2, .2]), .8, (2., 1.)


class Annex(unittest.TestCase):
    def test_what_is_written_has_the_counts_that_its_header_names(self):
        it = annex.Annex(Village())
        it.part('Stool', furniture.stool(rng(), .4, 'round'))
        it.block([(0., 0.), (1., 1.), (.8, 1.2), (-.2, .2)])
        it.seats.append(dict(id='stool', at=np.array([1., 2., .4]), sword=[np.array([0., 1.])]))
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder)/'rooms.json'
            it.write(file)
            head = json.loads(file.read_text(encoding="utf8"))
            size = file.with_suffix('.bin').stat().st_size
        self.assertEqual(size, 64*head['vertices']+12*head['triangles'])
        self.assertEqual(head['triangles'], sum(p['triangles'] for p in head['parts']))
        self.assertEqual(head['seats'], [dict(id='stool', at=[1., 2., .4], sword=[[0., 1.]])])
        # upright boxes that keep to a turned piece of the floor
        for x0, y0, x1, y1 in head['barriers']:
            self.assertTrue(x0 < x1 and y0 < y1)
            self.assertLess(abs(.5*(x0+x1)-.5*(y0+y1)), .5)

    def test_more_than_was_agreed_is_refused(self):
        it = annex.Annex(Village(), limit=100)
        it.part('Stool', furniture.stool(rng(), .4, 'round'))
        with self.assertRaises(ValueError), tempfile.TemporaryDirectory() as folder:
            it.write(Path(folder)/'rooms.json')


if __name__ == '__main__':
    unittest.main()
