"""The ends of the rows, without the city or its maps."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build
import check_scene
import house
import kit


def frame(seed, fine):
    """Collect the rings of each end timber, including the tie below the truss.
    Read the points only after the whole house has settled."""
    rings, bearing = [], set()
    beam = house.Face.beam

    def note(face, *args, **kwargs):
        m = face.h.mesh
        row, first = len(m.parts), m.count
        beam(face, *args, **kwargs)
        if face.n[0] and m.count > first:
            count = np.size(args[0])
            if count == 1 and args[0] == 0. and args[2] == face.length:
                bearing.add(len(rings))
            rings.extend(np.arange(first, first+len(m.parts[row])).reshape(count, -1, 9))

    # Exercise each truss on both hands across the range of pitches and depths.
    def ends(i):
        return house.TRUSSES[i], house.UPPER[i], house.LOWER[i % len(house.LOWER)]
    with patch.object(house.Ends, 'draw', return_value=[ends(seed), ends(9-seed)]), patch.object(house.Face, 'beam', note):
        h = house.House(6.2, np.random.default_rng(seed), courses=47+3*(seed % 6), fine=fine,
                        sides=(True, True), louvre=True)
    v, _ = h.mesh.arrays()
    return h, [v[q[:, :8], :3].astype(float) for q in rings], bearing


def unsupported(rings, bearing):
    """Test the actual cut ends against the other timbers. A rail may run
    past the last post by half its width at the corner of the house."""
    spans = np.concatenate([np.stack([r[:-1], r[1:]], 1) for r in rings])
    owner = np.repeat(np.arange(len(rings)), [len(r)-1 for r in rings])
    centre = spans.mean(2)
    a, b = centre[:, 0], centre[:, 1]
    along = kit.unit(b-a)
    across = kit.unit(np.cross(along, house.X))
    axes = np.stack([along, across, np.broadcast_to(house.X, along.shape)], 2)
    mid = .5*(a+b)
    half = np.abs((spans.reshape(len(a), -1, 3)-mid[:, None])@axes).max(1)
    for i, r in enumerate(rings):
        for end, other in ((r[0], r[1]), (r[-1], r[-2])):
            # The sill and plate run through to the outer edge of a post.
            if i in bearing:
                end = end+.11*(other-end)/np.linalg.norm((other-end).mean(0))
            points = np.vstack([end, end.mean(0)])
            d = np.abs((points-mid[:, None])@axes)-half[:, None]
            if (d[owner != i].max(2) < .004).any():
                continue
            yield i, end.mean(0).round(3)


class Houses(unittest.TestCase):
    def test_facing_rows_and_neighbours_differ_even_read_backwards(self):
        # The names count bays, lights, rails and struts, never which hand
        # they are on. Mirror images therefore have the same key.
        ends = house.Ends()
        seen = set()
        for i in range(175):
            rng = np.random.default_rng(1368+i)
            for x in (-4., 4.):
                # Some ends belong to stock, so have no single position.
                here = np.array([x, 6.*i]) if i < 100 else None
                a, b = ends.draw(rng, 2, False, here)
                self.assertNotIn(a, seen)
                self.assertNotIn(b, seen)
                self.assertNotEqual(a, b)
                seen.update((a, b))
        self.assertGreaterEqual(len({p[0] for p in seen}), 8)

    def test_facing_ends_have_different_joinery(self):
        # Compare the cut list in both directions before any bends, colour
        # or settlement can disguise a repetition. Use identical spans.
        def drawing(side):
            lines = []
            def record(face, s0, z0, s1, z1, *args, **kwargs):
                if face.n[0] == side:
                    for a, b, c, d in zip(*[q.ravel() for q in np.broadcast_arrays(s0, z0, s1, z1)]):
                        y, z = face.at(a, b)[1:]
                        v, w = face.at(c, d)[1:]
                        lines.append((y, z, v, w))

            with patch.object(house.Face, 'beam', record):
                house.House(6., np.random.default_rng(1368), sides=(True, True),
                            ends_book=ends, here=np.array([side*4., 0.]))
            def key(sign):
                origin = min(sign*s for row in lines for s in row[::2])
                def point(y, z):
                    return round(sign*y-origin, 2), round(z, 2)
                return sorted(sorted([point(a, b), point(c, d)]) for a, b, c, d in lines)
            return min(key(1), key(-1))

        ends = house.Ends()
        self.assertNotEqual(drawing(-1), drawing(1))

    def test_no_end_timber_floats_after_settling(self):
        for i in range(10):
            with self.subTest(seed=i):
                h, rings, bearing = frame(i, i < 5)
                self.assertGreater(len(rings), 20)
                self.assertEqual(list(unsupported(rings, bearing)), [])
                v, f = h.mesh.arrays()
                self.assertLess(f.max(), len(v))
                self.assertTrue(np.isin(v[:, 12], list(kit.KIND.values())).all())
                self.assertFalse(check_scene.wrong(build.dressed(v, {}, {}, {}, {})).any())

    def test_end_choices_do_not_move_people_or_the_next_house(self):
        def layout(sides, fine):
            rng = np.random.default_rng(936)
            h = house.House(8., rng, bays=3, sides=sides, fine=fine, shops=1.)
            return h.doors, h.boards, h.shops, h.layout.random(), rng.random()
        self.assertEqual(layout((True, True), True), layout((False, False), False))


if __name__ == '__main__':
    unittest.main()
