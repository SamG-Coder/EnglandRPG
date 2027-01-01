"""Has every thing its picture, and does the index lead to what lies in the files?

    python tools/book/test_book.py"""
import io
import json
import unittest

import bind
import goods
import hand
import letters
import signs
from PIL import Image

ROOT = bind.HERE.parents[1]
BOOK = ROOT/'assets'/'book'


class Drawn(unittest.TestCase):
    def test_every_kind_of_thing_is_drawn(self):
        for file in sorted((ROOT/'assets'/'life'/'things').glob('*.json')):
            for kind in json.loads(file.read_text(encoding='utf-8')):
                self.assertIn(kind['id'], goods.PICTURES, f'{file.name}: draw it in tools/book/goods.py')

    def test_no_name_is_used_twice(self):
        self.assertFalse(set(goods.PICTURES) & set(signs.PICTURES))

    def test_both_hands_have_every_letter_of_a_name(self):
        for sign in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789':
            self.assertIn(sign, letters.BOOK)
        for sign in letters.signs('text'):
            self.assertGreater(letters.text(sign, 0).ink.max(), .5, sign)


class Bound(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.book = json.loads((BOOK/'book.json').read_text(encoding='utf-8'))
        cls.plan = json.loads((BOOK/'plan.json').read_text(encoding='utf-8'))

    def test_the_files_are_those_of_the_tool(self):
        self.assertEqual(set(self.book['pictures']), set(bind.PICTURES))
        self.assertEqual(set(self.book['first']), set(hand.LARGE))
        self.assertEqual(self.book['marks']['names'], list(bind.wear.MARKS))

    def test_every_large_picture_can_be_read(self):
        blob = (BOOK/'large.bin').read_bytes()
        ends = 0
        for it in [*self.book['pictures'].values(), *self.book['first'].values()]:
            start, long = it['large']
            self.assertEqual(start, ends)
            ends = start+long
            self.assertEqual(Image.open(io.BytesIO(blob[start:ends])).mode, 'P')
        self.assertEqual(ends, len(blob))

    def test_the_signs_lead_to_pictures(self):
        for name, to in json.loads((BOOK/'signs.json').read_text(encoding='utf-8')).items():
            self.assertIn(to, self.book['pictures'], name)

    def test_the_leaf_has_the_shape_of_the_plan(self):
        with Image.open(BOOK/'leaf.png') as img:
            self.assertEqual((img.mode, *img.size), ('RGBA', *(round(v*bind.leaf.FINE) for v in self.plan['size'])))
        p = self.plan
        self.assertLessEqual(p['rows']+p['row']*p['count'], p['band'][1])
        self.assertLess(sum(f.stat().st_size for f in BOOK.iterdir()), 13e6)


if __name__ == '__main__':
    unittest.main()
