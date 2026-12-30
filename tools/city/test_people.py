"""Checks that whoever is known in York stays where he is known."""

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parent.parent/'way')]
import people  # noqa: E402
import plan  # noqa: E402


def row(id_, at, **more):
    return dict(id=id_, at=list(at), faces=[0., 1.], does='rest', **more, basis='C, a test')


def house(id_, at):
    spots = [[[at[0]+k, at[1]], [0., 1.]] for k in (0., .8, 1.6)]
    return dict(id=id_, bed=spots, table=spots, yard=spots, basis='C, a test')


class Stay(unittest.TestCase):
    def setUp(self):
        # an open square round the bar, with one barrel in it
        self.c = np.round(np.array(plan.START, float))
        barrel = [*(self.c+[3.8, 3.8]), *(self.c+[4.2, 4.2])]
        lo, hi = self.c-20., self.c+20.
        self.book = people.Book(people.Floor([barrel], lo, hi))

    def at(self, x, y):
        return (self.c+[x, y]).tolist()

    def stay(self, places=(), houses=(), **more):
        people.stay(self.book, dict(places=list(places), houses=list(houses)), **more)
        return {r['id']: r for r in self.book.places}, {r['id']: r for r in self.book.houses}

    def test_who_has_room_does_not_move(self):
        old = row('a', self.at(-5., 2.))
        self.book.places = [row('a', self.at(9., 9.))]
        self.assertEqual(self.stay([old])[0]['a'], old)

    def test_who_stands_in_a_barrel_steps_aside(self):
        new = self.stay([row('a', self.at(4., 4.))])[0]['a']
        far = np.hypot(*(np.array(new['at'])-self.at(4., 4.)))
        self.assertTrue(.5 < far < 1.2, far)
        self.assertGreaterEqual(self.book.floor.spare(new['at']), people.SPARE)

    def test_a_round_for_two_keeps_its_stops(self):
        old = row('a', self.at(-6., 0.), next=[.75, 0.], then=[[self.at(4., 4.), [0., 1.]], [self.at(0., 9.), [1., 0.]]])
        new = self.stay([old])[0]['a']
        self.assertEqual(len(new['then']), 2)
        self.assertTrue(np.allclose(new['then'][1][0], self.at(0., 9.)))
        self.assertTrue(all(self.book.floor.good(q) for q in people.spots_of(new)))

    def test_the_new_come_behind_the_known(self):
        self.book.places = [row('new', self.at(1., -8.)), row('a', self.at(9., 9.))]
        self.stay([row('b', self.at(-3., 0.)), row('a', self.at(-5., 2.))])
        self.assertEqual([r['id'] for r in self.book.places], ['b', 'a', 'new'])

    def test_a_seller_keeps_his_shop_and_its_trade(self):
        shop = (np.array(self.at(4., 4.5)), np.array(self.at(4., 4.)), np.array([0., 1.]), 'baker')
        old = row('sells-1', self.at(4., 4.), sells='baker')
        self.assertEqual(self.stay([old], sellers=[shop])[0]['sells-1'], old)

    def test_a_shop_that_is_gone_moves_with_those_who_buy_there(self):
        shop = lambda x, y, trade: (np.array(self.at(x, y)), np.array(self.at(x, y+.5)), np.array([0., -1.]), trade)
        old = [row('shop-1', self.at(-8., -8.), others=[]), row('sells-1', self.at(-8., -7.), sells='baker'),
               row('shop-2', self.at(9., 8.6), others=[]), row('sells-2', self.at(9., 9.9), sells='cutler')]
        sellers = [shop(9., 9., 'cutler'), shop(-3., 9., 'girdler')]
        new = self.stay(old, sellers=sellers, counters=[(it[0], it[2]) for it in sellers])[0]
        self.assertEqual((new['sells-1']['sells'], new['sells-2']['sells']), ('girdler', 'cutler'))
        self.assertEqual(new['shop-2'], old[2])
        for n in (1, 2):
            self.assertLess(np.hypot(*np.subtract(new[f'sells-{n}']['at'], new[f'shop-{n}']['at'])), 1.6)

    def test_a_house_that_is_gone_gives_its_people_the_next(self):
        doors = [(np.array(self.at(-8., -8.)), None), (np.array(self.at(-8., 8.)), None)]
        self.book.houses = [house('1', self.at(-8., -8.)), house('2', self.at(-8., 8.))]
        old = [house('1', self.at(-8., -8.)), house('2', self.at(8., 8.))]
        new = self.stay(houses=old, doors=doors)[1]
        self.assertEqual(new['1'], old[0])
        self.assertEqual(new['2']['bed'][0][0], self.at(-8., 8.))


if __name__ == '__main__':
    unittest.main()
