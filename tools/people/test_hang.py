"""Cut, hang, finish and bind cloth on a plain mannequin, without the local bake."""

import struct
import tempfile
import unittest
import unittest.mock
from dataclasses import replace
from pathlib import Path

import numpy as np
from wardrobe import cote, coverage, cut, hang, motion, sewn, shirt, tangle
from wardrobe.cut import Layout


def capsules(bones, step=8.0):
    """Points and outward directions on the closed union of tapered rods."""
    points, normals = [], []
    for a, b, first, last in bones:
        a, b = np.array(a, float), np.array(b, float)
        size = np.linalg.norm(b - a)
        axis = (b - a) / size
        side = np.cross(axis, [0.0, 1.0, 0.0] if abs(axis[1]) < 0.7 else [1.0, 0.0, 0.0])
        side /= np.linalg.norm(side)
        # Along the lower cap, the rod and the upper cap.
        turn = np.linspace(0.0, np.pi / 2, 9)[:-1]
        t = np.arange(0.0, size, step)
        radius = np.r_[first * np.sin(turn), np.interp(t, [0, size], [first, last]), last * np.cos(turn)]
        along = np.r_[-first * np.cos(turn), t, size + last * np.sin(turn)]
        tilt = np.r_[-np.cos(turn), np.full(len(t), (first - last) / size), np.sin(turn)]
        angle = np.arange(40) / 40 * 2 * np.pi
        ring = np.cos(angle)[:, None] * side + np.sin(angle)[:, None] * np.cross(axis, side)
        level = np.sqrt(1.0 - tilt**2)
        points.append((a + along[:, None, None] * axis + radius[:, None, None] * ring).reshape(-1, 3))
        normals.append((tilt[:, None, None] * axis + level[:, None, None] * ring).reshape(-1, 3))
    points, normals = np.concatenate(points), np.concatenate(normals)
    outside = np.ones(len(points), bool)
    for a, b, first, last in bones:
        a, b = np.array(a, float), np.array(b, float)
        t = np.clip((points - a) @ (b - a) / ((b - a) @ (b - a)), 0.0, 1.0)[:, None]
        off = np.linalg.norm(points - a - t * (b - a), axis=1)
        outside &= off > first + (last - first) * t[:, 0] - 1.0
    return points[outside], normals[outside]


def mannequin():
    """A closed man of rods with hanging arms, in millimetres on the Village axes."""
    rods = [((x, 20, 850), (x, 20, 1330), 105, 105) for x in (-55, 0, 55)]
    rods += [((-190, 19, 1385), (190, 19, 1385), 62, 62), ((0, 20, 1385), (0, 20, 1560), 66, 58)]
    for s in (-1, 1):
        rods.append(((204 * s, 19, 1400), (238 * s, 16, 1111), 54, 44))
        rods.append(((238 * s, 16, 1111), (276 * s, -41, 854), 44, 28))
        rods.append(((276 * s, -41, 854), (286 * s, -46, 720), 28, 36))
    legs = [capsules([((87 * s, -4, 880), (87 * s, -4, 120), 82, 50)])[0] for s in (-1, 1)]
    return hang.Man(*capsules(rods), legs, 0.0, 0.055)


class Cut(unittest.TestCase):
    def test_edges_that_are_joinedtogether_have_the_same_length(self):
        layout = Layout()
        piece = np.concatenate([np.full(layout.grid(n).size, k) for k, n in enumerate(cut.NAMES)])

        def run(flat, edge):
            # A run can continue on another piece, with its own flat place.
            steps = np.linalg.norm(np.diff(flat[edge], axis=0), axis=1)
            return steps[piece[edge[1:]] == piece[edge[:-1]]].sum()

        for shape in (shirt.shape(0.0), shirt.shape(15.0), cote.shape(-35.0, True)):
            flat = np.concatenate([g.reshape(-1, 2) for g in cut.pieces(shape).values()])
            for name, (a, b) in layout.edges().items():
                one, two = run(flat, a), run(flat, b)
                self.assertLess(abs(one - two), 0.035 * one, name)

    def test_a_shirt_has_a_high_small_armhole_and_enough_cloth_under_the_arm(self):
        def runs(shape):
            flat = cut.pieces(shape)
            edges = (flat["front-left"][:, -1], flat["back-right"][:, -1], flat["left"][:, 0])
            front, back, under = (np.linalg.norm(np.diff(e, axis=0), axis=1).sum() for e in edges)
            return front + back, under

        for h in (0.0, 15.0):
            self.assertGreater(shirt.pit(h), cote.pit(h) + 40.0)
            (hole, under), (wide, short) = runs(shirt.shape(h)), runs(cote.shape(h, True))
            self.assertLess(hole, 0.75 * wide)
            self.assertGreater(under, short + 40.0)
            # An arm of 40 cm round the top still goes in.
            self.assertGreater(hole, 480.0)

    def test_steps_across_a_seam_lead_back(self):
        layout = Layout(32, 16, 16, 48)
        near = layout.around()
        group, node = layout.sewn()
        same = np.arange(layout.count())
        same[node] = layout.count() + group
        steps = {(same[a], same[b]) for a, row in enumerate(near) for b in row if a != b}
        self.assertTrue(all((b, a) in steps for a, b in steps))
        # Only the hems, the cuffs and the neck are open.
        self.assertEqual((near[:, 3] == np.arange(len(near))).sum(), 0)

    def test_a_narrow_cuff_still_passes_the_folded_hand(self):
        for shape in (shirt.shape(0.0), cote.shape(0.0, True)):
            self.assertGreater(shape.cuff, 190.0)
            self.assertLess(shape.cuff, 212.0)


class Sheets:
    """Two flat sheets that face each other, as the contact sees a drape."""

    def __init__(self, gap):
        x, y = np.meshgrid(np.arange(0.0, 60.0, 5.0), np.arange(0.0, 60.0, 5.0))
        flat = np.stack((x, y, 0 * x), -1).reshape(-1, 3)
        self.count = len(flat)
        self.x = np.concatenate((flat, flat + [0.0, 0.0, gap])).astype(np.float32)

    def normals(self):
        up = np.tile([0.0, 0.0, 1.0], (self.count, 1))
        return np.concatenate((up, -up))


def coarse(shape, layout, start=None):
    """Every so many nodes of the cut, and of a drape on its grids."""
    flat = cut.pieces(shape)
    step = cut.ROWS // layout.rows
    chart = {name: g[::step, ::step] for name, g in flat.items()}
    if start is None:
        return chart
    sizes = np.cumsum([g[..., 0].size for g in flat.values()])[:-1]
    parts = zip(flat.values(), np.split(start, sizes), strict=True)
    return chart, np.concatenate(
        [p.reshape(*g.shape[:2], 3)[::step, ::step].reshape(-1, 3) for g, p in parts]
    )


class Hang(unittest.TestCase):
    def test_cloth_keeps_to_the_side_on_which_it_met(self):
        sheets = Sheets(6.0)
        start = sheets.x + np.repeat([[0.0, 0.0, 0.0], [900.0, 0.0, 0.0]], sheets.count, 0)
        contact = hang.Layers(start, 5.0, 12.0)
        contact.search(sheets)
        # One hard step carries the upper sheet through the lower.
        sheets.x[sheets.count :, 2] = -2.0
        contact.search(sheets)
        for _ in range(60):
            contact.project(sheets)
        gap = sheets.x[sheets.count :, 2] - sheets.x[: sheets.count, 2]
        self.assertGreater(gap.min(), 3.5)

    def test_loose_cloth_folds_above_a_strap_and_not_behind_it(self):
        man = mannequin()
        belt = hang.Belt(man, 1001.0, 12.0, 14.0, 9)
        layout = Layout(48, 24, 24, 48)
        shape = cote.shape(0.0, True)
        belt.fit(layout, cut.courses(shape)[0], -shape.flare, coarse(shape, layout))
        belt.closed = 1.0

        class Drape:
            x = np.zeros((layout.count(), 3), np.float32)

        Drape.x[:, 2] = 1001.0
        Drape.x[:, 0] = 230.0
        for _ in range(40):
            belt.project(Drape)
        self.assertGreater(Drape.x[belt.over, 2].min(), 1012.0)
        self.assertLess(Drape.x[belt.under, 2].max(), 990.0)
        # The waist of the mannequin is 160 wide on each side of its axis.
        radius = np.hypot(Drape.x[belt.rows, 0], Drape.x[belt.rows, 1] - hang.AXIS)
        self.assertLess(radius.max(), 160.0 + belt.room + 0.5)

    def test_a_belt_lays_all_the_cloth_in_uneven_pleats(self):
        a = np.linspace(0.0, 2 * np.pi, 2049)
        ring = np.column_stack((180.0 * np.cos(a), 150.0 * np.sin(a)))
        waist = np.linalg.norm(np.diff(ring, axis=0), axis=1).sum()
        edge = np.array([0.0, 0.11, 0.3, 0.42, 0.61, 0.8])
        size, lean = np.linspace(0.6, 1.0, 6), np.linspace(-0.5, 0.5, 6)
        line, share, height = hang.folded(ring, 1.25 * waist, edge, size, lean)
        run = np.linalg.norm(np.diff(line, axis=0), axis=1)
        self.assertAlmostEqual(run.sum(), 1.25 * waist, delta=0.01)
        np.testing.assert_allclose(np.r_[0.0, np.cumsum(run)] / run.sum(), share, atol=1e-9)
        # Folds stand outside the waist, none deeper than the belt is told.
        out = np.linalg.norm(line, axis=1) - np.linalg.norm(ring, axis=1)
        self.assertGreater(out.min(), -1.0)
        self.assertLess(out.max(), 1.13 * height)
        with self.assertRaises(ValueError):
            hang.folded(ring, 0.98 * waist, edge, size, lean)

    def test_the_folds_of_a_skirt_lie_in_front_and_behind(self):
        man = mannequin()
        shape = shirt.shape(0.0)
        layout = Layout(48, 24, 24, 48)
        folds = hang.Folds(man, shirt.pit(0.0) - shape.flare, 3.0, 5)
        folds.fit(layout, cut.courses(shape)[0], -shape.flare, coarse(shape, layout))
        target = np.full((layout.count(), 2), np.nan)
        target[folds.skirt] = folds.folds
        front, back = (target[layout.grid(name)][0] for name in ("front", "back"))
        self.assertLess(front[24, 1], -100.0)
        self.assertGreater(back[24, 1], 100.0)
        # The left side of the wearer is at +X. The front starts at his right.
        self.assertLess(max(front[0, 0], back[-1, 0]), -120.0)
        self.assertGreater(min(front[-1, 0], back[0, 0]), 120.0)
        np.testing.assert_allclose(front[-1], back[0], atol=0.1)
        # Each line is as long as the hem.
        flat = cut.pieces(shape)
        for name, line in (("front", front), ("back", back)):
            long = np.linalg.norm(np.diff(line, axis=0), axis=1).sum()
            wide = np.linalg.norm(np.diff(flat[name][0], axis=0), axis=1).sum()
            self.assertLess(abs(long - wide), 0.02 * wide)

    def test_a_felled_seam_resists_a_fold_more_than_plain_cloth(self):
        layout = Layout(24, 12, 12, 24)
        chart = coarse(shirt.shape(0.0), layout)
        # Front and back lie flat in one plane, joined at the left side.
        start = {name: np.dstack((g, 0 * g[..., 0])) for name, g in chart.items()}
        shift = chart["front"][:, -1] - chart["back"][:, 0]
        start["back"][..., :2] += shift[:, None]
        points = np.concatenate([g.reshape(-1, 3) for g in start.values()])
        cloth = replace(hang.LINEN, bend=0.03)
        drape = hang.Drape(layout, chart, cloth, points)
        seam = next(run for name, run in layout.across() if name == "side-left")[4:20]
        rows = np.flatnonzero(np.isin(drape.joint[0], seam[:, 0]) & np.isin(drape.joint[3], seam[:, 3]))
        self.assertEqual(len(rows), 16)
        with unittest.mock.patch.dict(hang.FELLED, side=1.0):
            plain = hang.Drape(layout, chart, cloth, points)
        np.testing.assert_allclose(plain.give[rows] / drape.give[rows], hang.FELLED["side"], rtol=1e-5)
        # A lifted back falls again until the cloth is straight at the seam.
        i, a, b, m = drape.joint[:, rows]
        drape.x[m, 2] += 12.0

        def bent():
            return np.abs(drape.x[i, 2] + drape.x[m, 2] - drape.x[a, 2] - drape.x[b, 2]).max()

        first, load = bent(), np.zeros((drape.joint.shape[1], 3), np.float32)
        for _ in range(30):
            drape.flex(np.float32(240.0**2), load)
        self.assertLess(bent(), 0.6 * first)

    def test_folds_set_by_a_belt_stay_in_the_cloth(self):
        y, x = np.mgrid[0.0:205.0:5.0, 0.0:305.0:5.0]
        chart = np.stack((x, y), -1)
        wave = 9.0 * np.sin(2 * np.pi * x / 100.0)
        bent = np.dstack((chart, wave)).astype(np.float32)
        old, new = (hang.Sheet(bent.copy(), chart, hang.WOOL, np.ones(x.shape)) for _ in range(2))
        old.press(np.ones(x.shape, bool), 8.0)
        for sheet, still in ((old, True), (new, False)):
            sheet.face()
            off = []
            for _, (i, j, m), _, rest, _ in sheet.bends:
                curl = sheet.x[i] - 2 * sheet.x[j] + sheet.x[m]
                off.append(np.abs(np.einsum("...k,...k->...", curl, sheet.normal[j]) - rest).max())
            if still:
                self.assertLess(max(off), 1e-3)
            else:
                self.assertGreater(max(off), 0.2)
        ratio = new.bends[0][2] / old.bends[0][2]
        np.testing.assert_allclose(ratio, 8.0, rtol=1e-5)

    def test_a_coarse_shirt_hangs_from_the_shoulders_without_stretching(self):
        man = mannequin()
        shape = shirt.shape(0.0)
        layout = Layout(24, 12, 12, 24)
        lift = 0.45
        start = hang.wrap(shape, cut.pieces(shape), man, lift, shirt.pit(0.0))
        chart, points = coarse(shape, layout, start)
        drape = hang.Drape(layout, chart, hang.LINEN, points)
        below = hang.skirt(layout, cut.courses(shape)[0], -shape.flare)
        skin = hang.Skin(*man.pose(lift), 3.0, 0.3, man.weight > 0.5, below)
        drape.contacts = [skin]
        plan = [(0.35, (0.0, 0.0, 0.0, 0.0), 1.0, 6.0)]
        hang.run(drape, man, skin, (lift, 0.0, 0.0, 0.0), plan, 1 / 240, 6)
        self.assertTrue(np.isfinite(drape.x).all())
        long = np.concatenate([
            (np.linalg.norm(sheet.x[b] - sheet.x[a], axis=-1) / rest).ravel()
            for sheet in drape.sheets.values()
            for a, b, rest in sheet.threads
        ])
        self.assertLess(np.percentile(long, 99), 1.09)
        self.assertLess(long.max(), 1.25)
        crown = np.concatenate([drape.sheets[n].x.reshape(-1, 3) for n in cut.YOKES])
        self.assertGreater(crown[:, 2].max(), 1440.0)


class Finish(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.man = mannequin()
        shape = shirt.shape(0.0)
        cls.fine = cut.pieces(shape)
        cls.layout = layout = Layout()
        start = hang.wrap(shape, cls.fine, cls.man, 0.0, shirt.pit(0.0))
        cls.grids = {name: start[layout.grid(name)] for name in cut.NAMES}
        # The same with raised arms and an open slit, clear of itself.
        cls.clear = hang.wrap(shape, cls.fine, cls.man, 0.5, shirt.pit(0.0))
        for name, side in (("front-left", 12.0), ("front-right", -12.0)):
            grid = layout.grid(name)
            row, across = (np.linspace(0.0, 1.0, k) for k in grid.shape)
            across = across if side < 0 else across[::-1]
            cls.clear[grid, 0] += side * np.sin(np.pi * row)[:, None] * across
        cls.knot = tangle.Tangle(layout)
        cls.knot.weld(cls.clear)

    def test_a_lining_stays_inside_a_fold_that_is_too_narrow_for_it(self):
        grids = {name: g.copy() for name, g in self.grids.items()}
        front = grids["front"]
        middle = front.shape[1] // 2
        # Pinch a ridge 14 mm high and 3 mm wide down the middle.
        for k, (x, out) in enumerate([(-1.5, 0), (-1.5, 7), (0, 14), (1.5, 7), (1.5, 0)]):
            j = middle - 2 + k
            front[:, j, 0] = x
            front[:, j, 1] = front[:, middle - 3, 1] - out
        surface = sewn.Surface(self.fine, grids)
        height = {name: np.ones(surface.point[name].shape[:2]) for name in cut.NAMES}
        depth = {name: 2.0 * height[name] for name in cut.NAMES}
        shown = {name: np.zeros(h.shape, bool) for name, h in height.items()}
        lining = surface.within(height, depth, shown)
        rows = slice(20, 120)
        wool = (surface.point["front"] + surface.normal["front"])[rows]
        linen = lining.point["front"][rows]
        gap = ((wool - linen) * surface.normal["front"][rows]).sum(-1)
        # Both walls of the ridge keep their linen on their own side.
        walls = gap[:, 2 * middle - 2 : 2 * middle + 3]
        self.assertGreater(walls.min(), 0.4)
        self.assertLess(walls.max(), 2.0)
        ridge = slice(2 * middle - 4, 2 * middle + 5)
        self.assertLess(np.abs(linen[:, ridge, 0]).max(), np.abs(wool[:, ridge, 0]).max())
        self.assertGreater((linen[:, ridge, 1] - wool[:, ridge, 1].min(1)[:, None]).min(), 0.4)
        np.testing.assert_allclose(gap[:, 2 * middle + 30 : 2 * middle + 40], 3.0, atol=0.3)

    def curl(self, nodes):
        """The cloth with these nodes rolled up until they come out through it."""
        start, turn = self.clear, np.linspace(0.0, 2.6 * np.pi, nodes.shape[1])
        curl = start.copy()
        curl[nodes, 0] = start[nodes[:, :1], 0] + 7.0 * np.sin(turn)
        curl[nodes, 1] = start[nodes[:, :1], 1] - 7.0 * (1.0 - np.cos(turn))
        return curl

    def test_a_crossed_place_is_laid_anew_as_the_smoothest_cloth(self):
        knot, front = self.knot, self.layout.grid("front")
        curl = self.curl(front[40:52, 60:69])
        share = knot.spread(knot.find(curl), 9)
        x = knot.patch(curl.copy(), share)
        self.assertEqual(len(knot.find(x)), 0)
        inside = share > 0
        np.testing.assert_array_equal(x[~inside], curl[~inside])
        np.testing.assert_allclose(x[knot.around[inside]].mean(1), x[inside], atol=1e-6)
        # Beside a seam the two pieces stay sewn together.
        share = knot.spread(front[60, -4:], 6)
        x = knot.patch(self.clear.copy(), share)
        self.assertTrue((share[self.layout.grid("back")] > 0).any())
        joined = np.zeros((knot.group.max() + 1, 3))
        joined[knot.group] = x[knot.node]
        np.testing.assert_array_equal(joined[knot.group], x[knot.node])

    def test_cloth_that_passed_through_itself_comes_clear(self):
        knot, front = self.knot, self.layout.grid("front")
        self.assertEqual(len(knot.find(self.clear)), 0)
        nodes = front[40:52, 60:69]
        curl = self.curl(nodes)
        crossed = knot.find(curl)
        self.assertGreater(len(crossed), 20)
        self.assertTrue(np.isin(crossed, front[36:56, 54:76]).all())
        x = curl.astype(np.float32)
        self.assertTrue(knot.free(x))
        self.assertEqual(len(knot.find(x.astype(float))), 0)
        # The rest of the garment keeps its folds.
        moved = np.linalg.norm(x - curl, axis=1) > 0.5
        self.assertTrue(np.isin(np.flatnonzero(moved), front[34:58, 52:80]).all())

        # Something may push it back into the knot. After a while that hears
        # which nodes have to give way, and only then.
        x, told = curl.astype(np.float32), []

        def settle(pressed):
            told.append(pressed)
            if pressed is None:
                x[nodes] = curl[nodes]

        self.assertTrue(knot.free(x, settle))
        self.assertTrue(all(k is None for k in told[: tangle.PATIENCE]))
        pressed = told[tangle.PATIENCE]
        self.assertTrue((pressed[crossed] == 1.0).all())
        self.assertEqual(pressed[front[80:]].max(), 0.0)

    def test_cloth_gives_way_only_where_it_is_pressed(self):
        layout = Layout(24, 12, 12, 24)
        man, count = mannequin(), layout.count()
        below = np.zeros(count, bool)
        skin = hang.Skin(man.points, man.normals, 7.5, 0.0, man.weight > 0.5, below)
        chest = np.flatnonzero((man.weight == 0.0) & (np.abs(man.points[:, 0]) < 60.0))[:count]
        start = np.zeros((count, 3), np.float32)
        start[: len(chest)] = man.points[chest] + man.normals[chest]
        cloth = unittest.mock.Mock(x=start.copy(), old=start)
        skin.search(cloth)
        for pressed, least in ((None, 7.5), (np.zeros(count), 7.5), (np.ones(count), 3.0)):
            cloth.x[:] = start
            skin.project(cloth, pressed)
            k = np.flatnonzero(skin.node < len(chest))
            height = np.einsum("ij,ij->i", cloth.x[skin.node[k]] - skin.at[k], skin.out[k])
            np.testing.assert_allclose(height, least, atol=0.02)

    def test_layers_are_pressed_together_in_a_fold_too_sharp_for_them(self):
        grids = {name: self.clear[self.layout.grid(name)] for name in cut.NAMES}
        front = grids["front"]
        middle = front.shape[1] // 2
        for k, (x, out) in enumerate([(-1.2, 0), (-1.2, 7), (0, 14), (1.2, 7), (1.2, 0)]):
            j = middle - 2 + k
            front[:, j, 0] = x
            front[:, j, 1] = front[:, middle - 3, 1] - out
        surface = sewn.Surface(self.fine, grids)
        before = surface.point["front"].copy()

        def stack(cloth):
            wool, linen = (
                {n: cloth.point[n] + h * cloth.pressed[n][..., None] * cloth.normal[n] for n in cut.NAMES}
                for h in (1.0, -3.0)
            )
            all_over = {n: np.ones(p.shape[:2], bool) for n, p in cloth.point.items()}
            return (wool, linen), (all_over, all_over)

        both = tangle.Tangle(surface.layout, 2)

        def crossed():
            return both.find(np.concatenate([surface.list(p) for p in stack(surface)[0]]))

        self.assertGreater(len(crossed()), 20)
        surface.ease(stack)
        self.assertEqual(len(crossed()), 0)
        self.assertLess(surface.pressed["front"][:, 2 * middle].min(), 0.8)
        # Cloth away from the fold keeps its place and its thickness.
        self.assertEqual(surface.pressed["front"][:, : middle - 10].min(), 1.0)
        np.testing.assert_array_equal(surface.point["front"][:, : middle - 10], before[:, : middle - 10])

    def test_pieces_meet_at_one_height_along_every_seam(self):
        surface = sewn.Surface(self.fine, self.grids)
        rng = np.random.default_rng(7)
        height = {name: rng.uniform(0.0, 1.0, p.shape[:2]) for name, p in surface.point.items()}
        even = surface.even(height)
        flat = np.concatenate([even[name].ravel() for name in cut.NAMES])[surface.node]
        mean = np.bincount(surface.group, flat) / surface.count
        np.testing.assert_allclose(flat, mean[surface.group], atol=1e-9)
        for name in cut.NAMES:
            inner = slice(14, -14), slice(14, -14)
            np.testing.assert_allclose(even[name][inner], height[name][inner], atol=1e-3)

    def test_creases_run_the_way_the_cloth_is_pressed_and_end_before_a_hem(self):
        surface = sewn.Surface(self.fine, self.grids)
        height = sewn.creases(surface, 5, 2.0, lambda cloth, name: (1.0, 0.0, 0.0))
        front = height["front"]
        self.assertGreater(np.abs(front).max(), 1.0)
        self.assertLess(np.percentile(np.abs(front), 98.0), 2.0)
        self.assertLess(np.abs(front).max(), 5.0)
        # Every crease starts across the piece, so the cloth is steeper upwards.
        up, across = (np.abs(slope).mean() for slope in np.gradient(front))
        self.assertGreater(up, 1.3 * across)
        for name in cut.NAMES:
            edge = surface.edge[name]["bottom"] if name not in cut.YOKES else surface.neck[name]
            self.assertEqual(np.abs(height[name][edge < 6.0]).max(initial=0.0), 0.0)
        # Where the cloth is never pressed there are none.
        def above(cloth, name):
            return 1.0 * (cloth.point[name][..., 2] > 1100.0), 0.0, 0.0

        height = sewn.creases(surface, 5, 2.0, above)
        self.assertEqual(np.abs(height["front"][surface.point["front"][..., 2] < 780.0]).max(), 0.0)

    def test_height_over_the_body_is_measured_from_the_skin(self):
        skin, out = self.man.points[::97], self.man.normals[::97]
        for height in (-1.0, 0.0, 2.5):
            np.testing.assert_allclose(self.man.over(skin + height * out), height, atol=0.6)

    def test_skin_beside_the_armhole_carries_the_body_and_the_sleeve(self):
        surface = sewn.Surface(self.fine, self.grids)
        moving = motion.Motion(surface, self.man, motion.looseness(surface, self.man), 4.0)
        body, plain = moving.body, motion.Body(self.man)
        changed = np.flatnonzero(body.limb != plain.limb)
        self.assertGreater(len(changed), 3)
        self.assertTrue((body.limb[changed] == motion.SHOULDER).all())
        hole = np.concatenate([a for name, (a, _) in moving.layout.edges().items() if "armhole" in name])
        away = np.linalg.norm(body.points[changed, None] - moving.points[hole], axis=2).min(1)
        self.assertLess(away.max(), 70.0)
        # The inner side of the arm still belongs to the sleeve alone.
        low = body.points[:, 2] < shirt.pit(0.0) - 30.0
        self.assertTrue((body.limb[low & (plain.limb == motion.ARM)] == motion.ARM).all())

    def test_garment_file_describes_the_cut_and_its_second_layer(self):
        surface = sewn.Surface(self.fine, self.grids)
        moving = motion.Motion(surface, self.man, motion.looseness(surface, self.man), 4.0)
        count = 0
        for name in cut.NAMES:
            chart = np.array([[0.0, 0.0], [3.5, 7.0]])
            moving.attach(name, chart)
            count += 2
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            moving.write(folder / "inner.cloth", count, cloth=hang.LINEN, slit=20.0)
            moving.attach("front", np.zeros((1, 2)))
            moving.write(folder / "outer.cloth", 1, cloth=hang.LINEN, slit=20.0, rides=True)
            raw = (folder / "inner.cloth").read_bytes()
            outer = (folder / "outer.cloth").read_bytes()
            *_, rim = coverage.shell(folder, "inner")
        magic, n, cells, maps = struct.unpack("<4sIII", raw[:16])
        self.assertEqual((magic, n, maps), (b"WVE3", motion.LIVE.count(), count))
        first = 16 + 32 * n + 8 * cells + 12 * maps
        pieces, seams, ties, places = struct.unpack("<4I", raw[first : first + 16])
        end = first + 32 + 4 * pieces + 4 * seams + 8 * ties
        self.assertEqual(len(raw), end + motion.THREAD.itemsize * n + motion.PLACE.itemsize * places)
        self.assertEqual((motion.THREAD.itemsize, motion.PLACE.itemsize), (40, 48))
        threads = np.frombuffer(raw[end:], motion.THREAD, n)
        self.assertTrue((threads["next"] < n).all() and (threads["near"] < places).all())
        body = np.frombuffer(raw[end + threads.nbytes :], motion.PLACE)
        limb = body["limb"].astype(int)
        self.assertFalse((limb[body["near"]] + limb[:, None] == 1).any())
        sleeve = threads["sleeve"] == 1
        self.assertTrue((limb[threads["near"][sleeve]] != motion.TRUNK).all())
        self.assertTrue((limb[threads["near"][~sleeve]] != motion.ARM).all())
        self.assertEqual(outer[:8], struct.pack("<4sI", b"WVE4", n))
        self.assertEqual(len(outer), 16 + 32 * n + 8 * cells + 12)
        # Seams are closed: the only edges are the hem, two cuffs and the neck.
        height = rim[:, 2]
        self.assertTrue(((height < 660.0) | (height > 1360.0) | (abs(rim[:, 0]) > 180.0)).all())


if __name__ == "__main__":
    unittest.main()
