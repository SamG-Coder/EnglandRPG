"""python tools/test_look_over.py: what the searches write is read as they mean it."""
import unittest

import look_over


class Look(unittest.TestCase):
    def test_empty_ground(self):
        share, worst = look_over.bare('grass: 7.2 ha of plain ground, 6.28 ha more than 1.0 m, 3.00 ha more than 2.0 m, 1.00 ha more than 3.0 m\n'
                                      'earth: 8.4 ha of plain ground, 7.10 ha more than 1.0 m, 1.00 ha more than 2.0 m\nall land 16.0 ha\n'
                                      '  1    196.8    -64.8  67.8 m  earth [0.41, 0.355, 0.149]\n')
        self.assertAlmostEqual(share, 25.)
        self.assertEqual(worst, [('196.8', '-64.8', '67.8')])

    def test_maps_that_come_again(self):
        rows = look_over.again('map          piece                             m2  again after  copies in a row\n'
                               'crag         Rock                            4678       0.61 m             22.8\n'
                               "timber       St Martin's                       12       0.88 m              9.0\n"
                               'plaster      North House                      178       2.70 m              5.0\n73 of them repeat after less than 2 m\n')
        self.assertEqual(rows, [('crag', 'Rock', 4678, .61)])


if __name__ == '__main__':
    unittest.main()
