import unittest
from collections import Counter
import core, storage, reference

class CatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.menu=storage.load(storage.ROOT/'dishes.csv')

    def test_reference_complete(self):
        for d in self.menu:
            self.assertEqual(reference.ref[d['name'],d['category']],[d[k] for k in core.KEYS[1:]])

    def test_pdf_and_buffet(self):
        self.assertEqual(sum(r['source'].startswith('Основное меню') for r in self.menu),106)
        self.assertEqual(sum(r['category']=='Буфет' for r in self.menu),6)
        self.assertFalse(any(v>1 for v in Counter(d['name'] for d in self.menu).values()))

    def test_every_set(self):
        for deal in core.DEALS:
            o=core.tray(self.menu,deal)
            self.assertEqual(o['deal'],deal['name'])
            self.assertEqual(o['total'][0],180)
            self.assertEqual(len(set(d['category'] for d in o['items'])),len(o['items']))
            for tag in {t for d in o['items'] for t in d['tags']}:
                with self.assertRaises(ValueError):
                    core.tray(self.menu,dict(deal,tags=[tag]))

    def test_surcharge(self):
        for deal in core.DEALS:
            ids=deal['ids']
            order=core.tray(self.menu,dict(ids=ids+ids[:1]))
            self.assertEqual(order['total'][0],180+order['items'][0]['price'])
            self.assertEqual(order['discount'],core.tray(self.menu,deal)['discount'])
