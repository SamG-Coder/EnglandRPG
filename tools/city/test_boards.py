"""Checks of where a ware lies on a board, without the city."""
import json
import unittest

import numpy as np

import boards


def table(x0, y0, x1, y1, z):
    """A level piece as two faces."""
    p = np.array([[x0, y0, z], [x1, y0, z], [x1, y1, z], [x0, y1, z]], float)
    return p[[[0, 1, 2], [0, 2, 3]]]


def stall(*goods):
    """A board before him who sells at the origin and looks north, as it is
    seen from above."""
    faces = [table(-1.2, .35, 1.2, 1.05, .85), *goods]
    return boards.seen(faces, np.zeros(2), np.array([0., 1.]), 0.)


def loaves(x0, x1):
    """Goods from here to there, no two neighbours of the same height. A level
    piece over most of the board would be taken for a cloth on it."""
    at = np.arange(x0, x1-.05, .1)
    return [table(x, y, x+.09, y+.09, .90+.02*((3*i+5*j) % 7))
            for i, x in enumerate(at) for j, y in enumerate(np.arange(.36, .96, .1))]


class Boards(unittest.TestCase):
    def test_an_empty_board_has_room_in_its_middle_near_to_the_buyer(self):
        _, out, left, z, _ = boards.spot(stall(), (.10, .15))
        self.assertLess(abs(left), .02)
        self.assertGreater(out, .75)
        self.assertLess(out+.10, 1.05)
        self.assertAlmostEqual(z, .85, delta=.005)

    def test_it_lies_beside_the_goods_and_not_on_them(self):
        _, out, left, z, _ = boards.spot(stall(*loaves(-.6, 1.2)), (.10, .15))
        # To his left is west, for he looks north.
        self.assertGreater(left-.10, .6)
        self.assertAlmostEqual(z, .85, delta=.005)

    def test_a_full_board_has_no_room(self):
        self.assertIsNone(boards.spot(stall(*loaves(-1.2, 1.2)), (.10, .15)))

    def test_what_stands_covers_only_its_foot(self):
        size = np.array([.10, .09, .30])
        np.testing.assert_allclose(boards.covers(size, True), [.045, .05])
        np.testing.assert_allclose(boards.covers(size, False), [.05, .15])

    def test_the_list_agrees_with_the_stock(self):
        read = lambda name: json.loads((boards.LIFE/name).read_text(encoding='utf8'))
        stock = {h['who']: {w['kind']: w['count'] for w in h['has']} for h in read('york-stock.json')['houses']}
        found = read('york-boards.json')['boards']
        self.assertGreater(len(found), 50)
        self.assertEqual(len({b['whose'] for b in found}), len(found))
        for b in found:
            self.assertGreaterEqual(stock[b['whose']].get(b['kind'], 0), 2, b['whose'])


if __name__ == '__main__':
    unittest.main()
