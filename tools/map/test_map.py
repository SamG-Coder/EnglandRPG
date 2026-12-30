"""Do the sheets show what the game has, and does the grid of each place lead to it?

    python tools/map/test_map.py"""
import json
import unittest

import numpy as np
from PIL import Image

import draw
import hand
import known
import skin
from bend import place
from pen import Sheet
from sheet_country import Country
from sheet_glen import Glen
from sheet_north import North

MAPS = known.ROOT/'assets'/'map'


def beside(p, box, room):
    """How far a point lies outside of a box, less some room round it."""
    return max(box[0]-p[0], p[0]-box[2], box[1]-p[1], p[1]-box[3])-room


class Country_(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.map = Country(quick=True)            # without the woods, which take long
        cls.sheet = cls.map.draw()
        cls.table = draw.table(cls.sheet, cls.map.grids(skin.PAD[:2]))

    def test_the_net_never_folds(self):
        self.assertEqual(self.map.at.folds(), 0)

    def test_the_grid_is_the_net(self):
        rng = np.random.default_rng(3)
        for name, reach in (('wharram', (180., 260.)), ('way', (420., 160.)), ('york', (420., 90.))):
            p = rng.uniform(-1., 1., (200, 2))*reach
            there = self.map.at(known.here(name, p))+skin.PAD[:2]
            self.assertLess(abs(place(self.table['places'][name], p)-there).max(), .02, name)

    def test_the_places_lie_on_their_drawings(self):
        seen = [q for q in self.sheet.drawings if 'at' in q]
        self.assertGreater(len(seen), 60)
        for q in seen:
            p = place(self.table['places'][q['place']], q['at'])[0]-skin.PAD[:2]
            # houses stand a little beside their place where the road needs the room
            self.assertLess(beside(p, q['box'], 24.), 0., q['id'])

    def test_what_one_looks_for_is_there(self):
        drawn = {q['id'] for q in self.sheet.drawings}
        self.assertLessEqual({'minster', 'castle', 'monk-bar', 'bootham-bar', 'micklegate-bar', 'walmgate-bar', 'ouse-bridge', 'foss-bridge', 'stamford-bridge',
                              'church', 'mill', 'pond', 'manor', 'thursday-market', 'abbey'}, drawn)
        said = {q['text'] for q in self.table['names']}
        self.assertLessEqual({'York', 'Wharrom Percy', 'Staynford brigge', 'Monkbarre', 'the Mynster', 'the Castel'}, said)

    def test_no_name_lies_on_another(self):
        flat = [q for q in self.table['names'] if not q['text'].startswith(('the water', 'the Fosse'))]
        for i, a in enumerate(flat):
            for b in flat[:i]:
                x = min(a['box'][2], b['box'][2])-max(a['box'][0], b['box'][0])
                y = min(a['box'][3], b['box'][3])-max(a['box'][1], b['box'][1])
                small = min((q['box'][2]-q['box'][0])*(q['box'][3]-q['box'][1]) for q in (a, b))
                self.assertLess(max(x, 0)*max(y, 0), .25*small, (a['text'], b['text']))


class North_(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.map = North()
        cls.sheet = cls.map.draw()
        cls.grids = cls.map.grids(skin.PAD[:2])

    def test_the_stops_follow_each_other(self):
        km = [q['km'] for q in self.map.stops]
        self.assertEqual(km, sorted(km))
        self.assertEqual(sum(q['days'] for q in self.map.stops), 28)
        for a, b in zip(self.map.stops, self.map.stops[1:]):
            self.assertTrue(b['strip'] > a['strip'] or b['foot'] < a['head'], b['id'])

    def test_each_place_lies_on_its_strip(self):
        boxes = {q['place']: q['box'] for q in self.sheet.drawings}
        for name, at in (('york', (-229., -53.)), ('york', (-250., -500.)), ('galtres', (0., 0.)), ('drumochter', (0., 60.)), ('urquhart', (0., 0.))):
            self.assertLess(beside(place(self.grids[name], at)[0]-skin.PAD[:2], boxes[name], 4.), 0., name)
        # he comes to the ferry over the Tweed from below
        p, q = (place(self.grids['border'], (0., n))[0] for n in (-70., 70.))
        self.assertGreater(p[1], q[1])


class Glen_(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.map = Glen()
        cls.sheet = cls.map.draw()
        cls.grid = cls.map.grids(skin.PAD[:2])['urquhart']

    def test_the_net_never_folds_and_is_the_grid(self):
        self.assertEqual(self.map.net.folds(), 0)
        p = np.random.default_rng(4).uniform((-480., -230.), (96., 510.), (300, 2))
        self.assertLess(abs(place(self.grid, p)-self.map.at(p)-skin.PAD[:2]).max(), .02)

    def test_the_places_lie_on_their_drawings(self):
        seen = {q['id']: q for q in self.sheet.drawings}
        self.assertLessEqual({'gate', 'drawbridge', 'great-tower', 'hall', 'chapel', 'kitchen', 'mound', 'water-gate', 'landing', 'bay', 'march-gate', 'shieling', 'peats', 'kale', 'well',
                              'house-boatman', 'house-smith', 'cattle-low', 'cattle-high', 'ponies-by-road'}, set(seen))
        for q in seen.values():
            # beasts, boats and the garden stand beside the point where people do
            room = 110. if q['id'] in ('landing', 'cattle-high', 'cattle-low', 'ponies-by-road') else 26.
            self.assertLess(beside(place(self.grid, q['at'])[0]-skin.PAD[:2], q['box'], room), 0., q['id'])

    def test_no_way_goes_through_the_loch(self):
        wet, step = self.map.wet
        for points, *_ in self.map.known['plan'].WAYS[:2]:
            # the second one ends in the water, where the boats go in
            for x, y in self.map.even(points)[:-1]:
                self.assertLess(wet[int((y+40.)/step), int((x+40.)/step)], .9)


class Files(unittest.TestCase):
    def test_what_is_in_the_repository_fits_together(self):
        for name in sorted(q.stem for q in MAPS.glob('*.png')):
            d = json.loads((MAPS/f'{name}.json').read_text(encoding='utf-8'))
            img = Image.open(MAPS/f'{name}.png')
            self.assertEqual((img.mode, list(img.size)), ('RGBA', d['size']), name)
            self.assertLess((MAPS/f'{name}.png').stat().st_size, 6.5e6, name)
            cover = np.asarray(img)[..., 3]
            self.assertEqual((int(cover[0, 0]), int(cover[-1, -1]), int(cover[cover.shape[0]//2, cover.shape[1]//2])), (0, 0, 255), name)
            for q in d['names']:
                x0, y0, x1, y1 = q['box']
                self.assertTrue(0 <= x0 < x1 <= d['size'][0] and 0 <= y0 < y1 <= d['size'][1], q)
            for g in d['places'].values():
                self.assertEqual(len(g['points']), g['count'][0]*g['count'][1])


class Hand(unittest.TestCase):
    def test_no_letter_is_written_twice_alike(self):
        rng = np.random.default_rng(1)
        (_, p), (_, q) = hand.letter('W', rng), hand.letter('W', rng)
        self.assertGreater(abs(p[0]-q[0]).max(), .005)

    def test_a_line_is_as_long_as_it_says(self):
        s = Sheet(900, 90, 1)
        box = hand.write(s, 'Wharrom Percy', 20, 60, 34.)
        self.assertLess(abs(box[2]-box[0]-hand.width('Wharrom Percy', 34.)), 34.)


if __name__ == '__main__':
    unittest.main()
