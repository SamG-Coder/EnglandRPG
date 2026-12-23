"""A harness fitted on open arms and brought back to the rest pose."""

import struct
import tempfile
import unittest
from pathlib import Path

import harness
import numpy as np
from rig.arms import Arms, share
from wardrobe.motion import PLACE, THREAD

H = 0.0146
ARMS = Arms(H, np.radians(9.0))
#: Places on the skin and how much of them moves with the arm. The engine holds
#: the same table in src/people/tests.rs.
SHARES = (
    ((0.160, 0.020, 1.300), 0.1530),
    ((0.190, -0.050, 1.200), 0.6037),
    ((-0.165, 0.100, 1.260), 0.1290),
    ((0.210, 0.000, 1.000), 1.0),
    ((0.170, 0.000, 1.000), 0.0),
    ((-0.190, 0.050, 1.400), 0.6411),
    ((0.100, 0.000, 1.450), 0.0),
    ((-0.250, -0.050, 0.750), 1.0),
    ((0.183, 0.015, 1.142), 0.6086),
)


def patch(points, kind):
    """A sheet of 9 x 9 nodes over these places, each on skin of its own."""
    count = len(points)
    nodes = np.zeros((count, 8), "<f4")
    nodes[:, :3], nodes[:, 5] = points + [0.0, -0.006, 0.0], -1.0
    threads, places = np.zeros(count, THREAD), np.zeros(count, PLACE)
    threads["place"] = np.column_stack((points, kind))
    places["point"], places["normal"], places["kind"] = points, [0.0, -1.0, 0.0], kind > 0
    return nodes, threads, places


def sheet(folder, kind=0.0):
    """Cloth over chest and arm, fitted while the arms were open. Points lie
    loose on both sides of it."""
    x, z = np.meshgrid(np.linspace(0.12, 0.25, 9), np.linspace(1.02, 1.32, 9))
    points = ARMS.open(np.stack((x, np.full(x.shape, -0.05), z), -1).reshape(-1, 3))[0]
    nodes, threads, places = patch(points, np.full(81, kind))
    rng = np.random.default_rng(3)
    row, col = rng.integers(0, 8, (2, 500))
    a = 9 * row + col
    maps = np.column_stack((a, a + 1, a + 9, a + 10, rng.integers(0, 65536, (500, 2)))).astype("<u2")
    share, _ = harness.between(maps, Arms(H, 0.0).open(nodes[:, :3].astype(float))[1])
    v = np.zeros((500, 16), "<f4")
    v[:, :3] = (share * nodes[maps[:, :4], :3]).sum(1) + rng.uniform(-0.01, 0.01, (500, 3))
    v[:, 5] = -1.0
    v.tofile(folder / "sleeve.bin")
    with (folder / "sleeve.cloth").open("wb") as f:
        f.write(struct.pack("<4sIII", b"WVE3", 81, 0, 500))
        nodes.tofile(f)
        maps.tofile(f)
        f.write(struct.pack("<4I4f", 1, 0, 0, 81, 0.2, 20.0, 1.0, 0.0))
        np.array([9, 9], "<u2").tofile(f)
        threads.tofile(f)
        places.tofile(f)
    return dict(asset="sleeve", vertices=500), nodes[:, :3].astype(float), v[:, :7].astype(float), maps


class OpenArms(unittest.TestCase):
    def test_the_share_of_the_arm_is_that_of_the_engine(self):
        points, shares = zip(*SHARES)
        np.testing.assert_allclose(share(np.array(points), H), shares, atol=1e-4)

    def test_arms_open_and_close_again_and_the_trunk_stays(self):
        rng = np.random.default_rng(1)
        p = rng.uniform([-0.33, -0.12, 0.75], [0.33, 0.14, 1.52], (20000, 3))
        there, _ = ARMS.open(p)
        trunk = share(p, H) == 0.0
        np.testing.assert_allclose(there[trunk], p[trunk], atol=1e-12)
        hand = share(p, H) == 1.0
        reach = np.linalg.norm(p - [0.204, 0.019, 1.409 + 0.956 * H], axis=1)
        moved = np.linalg.norm(there - p, axis=1)
        self.assertGreater(moved[hand & (p[:, 0] > 0)].max(), 0.08)
        self.assertLess(moved[hand & (p[:, 0] > 0)].max(), 0.158 * reach.max())
        back = np.linalg.norm(ARMS.close(there)[0] - p, axis=1)
        self.assertLess(np.quantile(back, 0.99), 5e-5)

    def test_a_sleeve_opens_again_to_the_shape_in_which_it_was_fitted(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            item, nodes, v, maps = sheet(folder)
            harness.close(folder, item, ARMS, None)
            now, _, threads, places = harness.parts((folder / "sleeve.cloth").read_bytes())
            mesh = np.fromfile(folder / "sleeve.bin", "<f4").reshape(-1, 16)
        # What the engine does with it: every node follows its place on the
        # skin, and the points between four nodes follow those.
        spot = threads["place"][:, :3].astype(float)
        turn = ARMS.turn(spot, share(spot, H))
        self.assertGreater(np.linalg.norm(now[:, :3] - nodes, axis=1).max(), 0.04)
        np.testing.assert_allclose(turn.point(now[:, :3].astype(float)), nodes, atol=5e-5)
        np.testing.assert_allclose(ARMS.open(places["point"].astype(float))[0], nodes + [0, 0.006, 0], atol=5e-5)
        part, back = harness.between(maps, turn)
        corner = maps[:, :4]
        away = mesh[:, :3] - (part * now[corner, :3]).sum(1)
        there = (part * nodes[corner]).sum(1) + back.way(away)
        np.testing.assert_allclose(there, v[:, :3], atol=5e-5)
        np.testing.assert_allclose(back.way(mesh[:, 4:7].astype(float)), v[:, 4:7], atol=1e-3)

    def test_cloth_that_rests_on_the_clothes_below_stays(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            item, nodes, v, _ = sheet(folder, kind=2.0)
            harness.close(folder, item, ARMS, None)
            now, _, _, places = harness.parts((folder / "sleeve.cloth").read_bytes())
            mesh = np.fromfile(folder / "sleeve.bin", "<f4").reshape(-1, 16)
        np.testing.assert_allclose(now[:, :3], nodes, atol=1e-6)
        np.testing.assert_allclose(places["point"], nodes + [0, 0.006, 0], atol=1e-6)
        np.testing.assert_allclose(mesh[:, :7], v, atol=1e-6)

    def test_the_strap_of_the_mail_has_a_name_of_its_own(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for name in ("leather-girdle.bin", "leather-girdle.cloth", "mail-shirt.bin"):
                (folder / name).touch()
            strap = harness.renamed(folder, dict(slot="girdle", asset="leather-girdle"))
            mail = harness.renamed(folder, dict(slot="mail", asset="mail-shirt"))
            self.assertEqual((strap["slot"], strap["asset"]), ("mail-strap", "mail-strap"))
            self.assertEqual((mail["slot"], mail["asset"]), ("mail", "mail-shirt"))
            names = sorted(path.name for path in folder.iterdir())
        self.assertEqual(names, ["mail-shirt.bin", "mail-strap.bin", "mail-strap.cloth"])


if __name__ == "__main__":
    unittest.main()
