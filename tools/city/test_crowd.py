"""The shops on the rounds must be the shops that trade."""
import json
import unittest

import crowd


def read(name):
    return json.loads((crowd.LIFE/('york-'+name+'.json')).read_text(encoding='utf8'))


class Stock(unittest.TestCase):
    def test_each_seller_has_his_own_trade_and_enough_to_set_out(self):
        people, rounds = read('people')['outsiders'], read('rounds')
        shops = {p['id']: p['sells'] for p in read('places')['places'] if 'sells' in p}
        work = {p['id']: p['work'][0] for p in people}
        houses = crowd.stock(people, rounds['days'], rounds['rounds'])
        self.assertEqual(houses, read('stock')['houses'])
        self.assertEqual(set(shops.values()), set(crowd.DEALS))
        self.assertCountEqual(shops.keys(), [h['shop'] for h in houses if 'shop' in h])
        for h in houses:
            if 'shop' in h:
                self.assertEqual(work[h['who']], shops[h['shop']])
                lots = {w['kind']: w['count'] for w in h['has']}
                self.assertTrue(2 <= len(lots) <= 5)
                self.assertEqual(lots, {s['kind']: s['up_to'] for s in h['comes']})


if __name__ == '__main__':
    unittest.main()
