"""Whether the stage is as steep as it says, whether each act can be played on
it, whether the sheets measure what they name, and whether a body that deforms
strangely is found.
python tools/motion/test_motion.py"""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import acts  # noqa: E402
import bench  # noqa: E402
import sheet  # noqa: E402
import stage  # noqa: E402
import strain  # noqa: E402
import suit  # noqa: E402

STEPS = {'stand', 'lens', 'wait', 'pictures', 'walk', 'run', 'hold', 'look', 'state', 'bring', 'press', 'play', 'fell',
         'strike'}
NAMES = ['level', 'level-run', 'across-10', 'across-20', 'broken', 'steps-up', 'steps-down', 'pool', 'turn', 'stop',
         'start', 'start-run', 'back', 'strafe-left', 'strafe-right', 'draw', 'guard', 'parry', 'swing-right',
         'swing-left', 'swing-over', 'swing-under', 'fists', 'fall']


def about(axis, degrees):
    """A turn as x, y, z, w."""
    a = np.radians(degrees)/2.
    return np.append(np.sin(a)*np.array(axis, float), np.cos(a))


class Stage(unittest.TestCase):
    def setUp(self):
        self.rows = {row['name']: row for row in stage.layout()}

    def high(self, x, y=0.):
        return float(stage.ground(list(self.rows.values()), np.array([x]), np.array([y]))[0])

    def test_the_slopes_are_as_steep_as_their_names(self):
        for angle in stage.ANGLES:
            a, b = self.rows[f'slope-{angle:g}']['at']
            for at, way in ((a, 1.), (b, -1.)):
                rise = self.high(at+4.*way)-self.high(at+1.*way)
                self.assertAlmostEqual(np.degrees(np.arctan(rise/3.)), angle, places=6)

    def test_steps_rise_one_by_one(self):
        row = self.rows['steps']
        a = row['at'][0]
        high = [self.high(a+(k+.5)*row['tread']) for k in range(row['count'])]
        self.assertTrue(np.allclose(high, row['rise']*np.arange(1, row['count']+1)))

    def test_nothing_overlaps(self):
        ends = [row['at'] for row in self.rows.values()]
        self.assertTrue(all(a[1] <= b[0] for a, b in zip(ends, ends[1:])))
        self.assertTrue(stage.LOW[0] <= ends[0][0] and ends[-1][1] <= stage.HIGH[0])


class Acts(unittest.TestCase):
    def test_each_can_be_played(self):
        rows = stage.layout()
        slopes = [f'slope-{a:g}-{way}{run}' for a in stage.ANGLES for way in ('up', 'down') for run in ('', '-run')]
        for name in NAMES+slopes+['about-27-up', 'about-27-down']:
            it = acts.Stage(dict(rows=rows))
            it.act(name+':5')
            self.assertTrue(all(set(step) <= STEPS for step in it.steps), name)
            shots = [step['pictures'] for step in it.steps if 'pictures' in step]
            self.assertEqual([len(s) for s in shots], [5], name)
            self.assertTrue(all(file.startswith(name+'~') for file, _ in shots[0]), name)

    def test_an_unknown_one_is_refused(self):
        with self.assertRaises(SystemExit):
            acts.Stage(dict(rows=stage.layout())).act('cartwheel')


class Sheet(unittest.TestCase):
    def test_angles_of_a_known_pose(self):
        # He faces south. Turned about his own left (+x), a limb goes forward
        # with a negative angle, since what hangs below the joint goes the
        # other way than what is above it.
        names = ['root', 'pelvis', 'chest', 'head', *(f'{s} {n}' for s in ('right', 'left') for n in
                                                    ('hip', 'knee', 'ankle', 'shoulder', 'elbow'))]
        turn = np.tile([0., 0., 0., 1.], (1, len(names), 1))
        joint = {n: k for k, n in enumerate(names)}
        turn[0, joint['right hip']] = about([1, 0, 0], -30.)
        turn[0, joint['right knee']] = about([1, 0, 0], 20.)
        it = SimpleNamespace(turn=turn, joint=joint)
        angles = sheet.Trace.bend(it)
        self.assertAlmostEqual(float(angles['right thigh'][0]), 30., places=6)
        self.assertAlmostEqual(float(angles['right knee'][0]), 50., places=6)
        self.assertAlmostEqual(float(angles['left knee'][0]), 0., places=6)

    def test_every_section_has_bones_and_curves(self):
        for parts in sheet.SECTIONS.values():
            self.assertTrue(all(part in sheet.BONES for part in parts))


class Suit(unittest.TestCase):
    def test_every_ball_has_a_joint(self):
        for h in (-.06, .015):
            at = suit.places(h, (0., 0.))
            for joint, way, reach in [*suit.MIDDLE.values(), *suit.SIDES.values()]:
                self.assertIn(joint, at)
                self.assertGreater(np.linalg.norm(way)*reach, 0.)
        self.assertTrue(set(suit.ARM) < set(suit.SIDES))


class Strain(unittest.TestCase):
    """A leg that is a plain tube, bent and drawn in every way."""

    THIGH = strain.BODY.index('right thigh')

    def setUp(self):
        z, a = np.meshgrid(np.linspace(.30, .70, 81), np.arange(120)*np.pi/60., indexing='ij')
        self.rest = np.stack([-.09+.07*np.cos(a), .07*np.sin(a), z], -1).reshape(-1, 3)
        i, k = np.meshgrid(np.arange(80), np.arange(120), indexing='ij')
        a, b = (i*120+k).ravel(), (i*120+(k+1) % 120).ravel()
        self.faces = np.concatenate([np.stack([a, b, b+120], 1), np.stack([a, b+120, a+120], 1)])

    def found(self, *poses, turn=(0., 0., 0., 1.), moved=(0., 0., 0.), wears=1):
        n, joints = len(self.rest), 40
        bones = np.tile([*turn, *moved], (joints, 1))
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            with open(folder/'figure-rest.bin', 'wb') as out:
                out.write(self.rest.astype('<f4').tobytes()+self.faces.astype('<u4').tobytes()+bytes([self.THIGH])*n)
            np.rint(np.array(poses)*1e4).astype('<i2').tofile(folder/'figure.bin')
            row = np.concatenate([[0., 0., 0., 0., 0., 0., 1.], bones.ravel()]).astype('<f4')
            np.tile(row, len(poses)).tofile(folder/'figure-bones.bin')
            piece = dict(name='Resident | suit | tube | 0', item=1, under=0, cloth=False, corners=n)
            man = dict(corners=n, faces=len(self.faces), shoulder=1.42, pieces=[piece])
            rows = [dict(picture=2*i, wears=[wears]) for i in range(len(poses))]
            (folder/'figure.json').write_text(json.dumps(dict(steps=1e4, joints=joints, men=[man], rows=rows)), encoding="utf8")
            pictures = {f'walk~{i:02}': 2*i for i in range(len(poses))}
            (folder/'trace.json').write_text(json.dumps(dict(hz=60, pictures=pictures)), encoding="utf8")
            return strain.look(folder)[0]

    def test_a_leg_that_only_moves_is_fine(self):
        self.assertEqual(self.found(self.rest, self.rest), [])
        turn, moved = about((1., 0., 0.), 70.), np.array([.1, -.2, .3])
        self.assertEqual(self.found(strain.turned(turn, self.rest)+moved, turn=turn, moved=moved), [])

    def test_what_is_drawn_out_is_told_with_its_place(self):
        far = self.rest*[1., 1., 3.]-[0., 0., 1.]
        (it, *_) = [w for w in self.found(self.rest, far) if w['kind'] == 'stretched']
        self.assertAlmostEqual(it['value'], 3., delta=.02)
        self.assertEqual((it['act'], it['picture'], it['piece']), ('walk', 2, 'suit'))
        self.assertIn('right thigh', it['where'])
        self.assertAlmostEqual(it['seconds'], 2./60.)

    def test_a_thigh_as_flat_as_a_sail_is_thin(self):
        flat = np.where([[True, False, False]], -.09+(self.rest+[.09, 0., 0.])*.3, self.rest)
        self.assertIn('thin', {w['kind'] for w in self.found(flat)})

    def test_a_jump_beside_the_bones_is_told_and_only_what_shows_counts(self):
        off = self.rest+[0., .10, 0.]
        self.assertEqual({w['kind'] for w in self.found(self.rest, off)}, {'jumps', 'sags'})
        self.assertEqual(self.found(self.rest, off, wears=0), [])

    def test_skin_that_comes_through_another_skin_is_told(self):
        front = (self.rest[:, 0] > -.05) & (np.abs(self.rest[:, 2]-.50) < .021)
        up = self.rest.copy()
        up[front, 2] += .05
        self.assertIn('comes out', {it['kind'] for it in self.found(up)})
        # The two sides of a flat leg touch, but they face each other.
        flat = self.rest.copy()
        flat[:, 0] = -.09+(flat[:, 0]+.09)*.01
        self.assertNotIn('comes out', {it['kind'] for it in self.found(flat)})

    def test_faces_that_show_their_inner_side_are_told(self):
        # Rings of the skin change places, as at a ledge that is too sharp.
        mixed = self.rest.copy()
        front = (mixed[:, 0] > -.05) & (np.abs(mixed[:, 2]-.50) < .03)
        ring = np.rint(mixed[:, 2]/.005).astype(int)
        mixed[front, 2] += np.array([0., .007, 0., 0.])[ring[front] % 4]
        self.assertIn('turned over', {it['kind'] for it in self.found(mixed)})

    def test_a_thigh_that_hangs_through_between_hip_and_knee_sags(self):
        # As deep as that of a man who ran uphill, and evenly, so that nothing
        # about its skin is strange.
        def bent(deep):
            along = np.clip((self.rest[:, 2:]-.30)/.40, 0., 1.)
            return self.rest+np.array([[0., deep, 0.]])*np.sin(np.pi*along)
        self.assertEqual({w['kind'] for w in self.found(bent(.11))}, {'sags'})
        self.assertEqual(self.found(bent(.02)), [])


class Bench(unittest.TestCase):
    def test_how_far_a_place_is_from_a_thing(self):
        p = np.array([[.5, .5, .5], [1.3, 1.4, .5], [.5, .5, 1.2]])
        box = bench.Thing('box', [[0., 0., 0.], [1., 1., 1.]])
        self.assertTrue(np.allclose(box.off(p), [-.5, .5, .2]))
        jar = bench.Thing('jar', {'round': [.5, .5], 'wide': .4, 'from': 0., 'to': 1.})
        self.assertTrue(np.allclose(jar.off(p[[0, 2]]), [-.4, .2]))


if __name__ == '__main__':
    unittest.main()
