"""Check the shipped purchase links without contacting sellers."""
import csv
import json
from pathlib import Path
import unittest
from urllib.parse import quote
import xml.etree.ElementTree as ET
from zipfile import ZipFile


BOM = Path(__file__).resolve().parents[1] / 'bom'


class PurchaseLinks(unittest.TestCase):
    def test_taobao_sources_and_exports(self):
        rows = json.loads((BOM / 'bom_items.json').read_text())
        guide = json.loads((BOM / 'taobao.json').read_text())
        with (BOM / 'TDH7_BOM.csv').open() as stream:
            purchases = list(csv.DictReader(stream))
        self.assertEqual([p['Item'] for p in purchases], [r[1] for r in rows])
        self.assertEqual(set(guide), {r[1] for r in rows})

        with ZipFile(BOM / 'TDH7_BOM.xlsx') as workbook:
            def links(sheet):
                root = ET.fromstring(workbook.read(f'xl/worksheets/sheet{sheet}.xml'))
                # A stale native hyperlink could override the displayed formula.
                self.assertIsNone(root.find('{*}hyperlinks'))
                return {c.get('r'): c.findtext('{*}f').split('"')[1]
                        for c in root.findall('.//{*}c')
                        if c.findtext('{*}f', '').startswith('HYPERLINK("')}
            main, shopping = links(1), links(3)

        line = 4
        for i, (row, purchase) in enumerate(zip(rows, purchases), 4):
            name, supplier, url = row[1], row[5], row[6]
            self.assertEqual(main[f'I{i}'], url)
            self.assertEqual(purchase['Link'], url)
            self.assertEqual(purchase['Supplier'], supplier)
            for index, part in enumerate(guide[name]):
                search = 'https://s.taobao.com/search?q=' + quote(part['query'], safe='')
                self.assertEqual(shopping[f'D{line}'], search)
                if index == 0:
                    self.assertEqual(purchase['Taobao search'], search)
                    self.assertEqual(purchase['Selection notes'], part['note'])
                    self.assertEqual(purchase['Reference'], part.get('reference', ''))
                    self.assertEqual(supplier, 'Taobao search' if url == search else 'Taobao item')
                item = part.get('link') if index else (url if url != search else None)
                if item:
                    self.assertRegex(item, r'^https://item\.taobao\.com/item\.htm\?id=\d+(&skuId=\d+)?$')
                    self.assertTrue(part.get('reference'), name)
                self.assertEqual(shopping.get(f'C{line}'), item)
                self.assertEqual(shopping.get(f'F{line}'), part.get('reference'))
                line += 1
