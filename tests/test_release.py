"""Cross-check saved files as well as the parametric model."""
import csv
import hashlib
import json
import math
from pathlib import Path
import sys
import unittest

import trimesh

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'cad'), str(ROOT / 'bom')]
import build_all as B
import forearm_stand as FS
import hand_parts as HP
import housing_routes as HR
from make_bom import print_schedule


class ReleaseTests(unittest.TestCase):
    def test_step_audits_match_only_known_contacts(self):
        # Compare exact mating pairs AND volumes, never ignore an entire class.
        expected = {frozenset(('servo_horn_'+name, 'servo_output_shaft_'+name)): 1.843
                    for name, _, _ in FS.SERVOS}
        expected.update({frozenset(('sleeve_'+route, 'adjuster_'+route)): 5.024
                         for route in HR.SLEEVED})
        expected.update({frozenset(('tool_'+route, 'adjuster_'+route)): 6.782
                         for route, kind in HR.PARKED_TOOLS.items() if kind == 'barrel'})
        for build, filename in [('stand', 'assembly.step'), ('robot', 'robot_assembly.step')]:
            report = json.loads((ROOT/f'analysis/{build}_step_audit.json').read_text())
            self.assertEqual(report['sha256'], hashlib.sha256((ROOT/'cad_out'/filename).read_bytes()).hexdigest())
            self.assertFalse(report['scope_prefix'])
            self.assertFalse(report['invalid'])
            self.assertLessEqual(report['tolerance_mm3'], .05)
            actual = {frozenset((p['a'],p['b'])): p['volume_mm3'] for p in report['overlaps']}
            self.assertEqual(actual.keys(), expected.keys())
            for pair, volume in actual.items():
                self.assertAlmostEqual(volume, expected[pair], delta=.01, msg=str(pair))

    def test_prints_match_catalog_and_are_closed(self):
        parts = json.loads((ROOT/'docs/parts.json').read_text())
        schedule = print_schedule(parts)
        self.assertEqual(schedule, json.loads((ROOT/'bom/printed_parts.json').read_text()))
        self.assertEqual({p[0] for p in schedule}, set(B.CATALOG))
        self.assertEqual({p.stem for p in (ROOT/'stl').glob('*.stl')}, set(B.CATALOG))
        for name, arm, material, stand, file, grams in schedule:
            with self.subTest(part=name):
                self.assertEqual(max(arm, stand), B.CATALOG[name][1])
                self.assertEqual(material, B.CATALOG[name][4]['mat'])
                mesh = trimesh.load_mesh(ROOT/file)
                self.assertTrue(mesh.is_volume)
                self.assertEqual(mesh.body_count, 1)
                self.assertAlmostEqual(mesh.bounds[0, 2], 0, delta=.05)
                self.assertTrue((ROOT/f'cad_out/parts/{name}.step').is_file())

    def test_exchange_matches_print_schedule(self):
        folder = ROOT/'cad_out/FusionFactoryMount'
        manifest = json.loads((folder/'manifest.json').read_text())
        source = folder.parent/manifest['source']
        self.assertEqual(manifest['source_sha256'], hashlib.sha256(source.read_bytes()).hexdigest())
        self.assertEqual(manifest['entry_sha256'], manifest['source_sha256'])
        self.assertEqual(manifest['entry_sha256'], hashlib.sha256((folder/'START_HERE.step').read_bytes()).hexdigest())
        components = manifest['components']
        self.assertEqual(len({p['name'] for p in components}), len(components))
        self.assertTrue(all((folder/p['step']).is_file() for p in components))
        prints = json.loads((ROOT/'bom/printed_parts.json').read_text())
        for material, kind, loose in [('PETG','printed_PETG',2), ('TPU 95A','printed_TPU',0)]:
            self.assertEqual(sum(p[1] for p in prints if p[2] == material),
                             sum(p['kind'] == kind for p in components) + loose)

    def test_budget_coverage(self):
        with (ROOT/'bom/TDH7_BOM.csv').open() as file:
            rows = list(csv.DictReader(file))
        source = json.loads((ROOT/'bom/bom_items.json').read_text())
        allowances = json.loads((ROOT/'bom/budget_allowances.json').read_text())
        self.assertEqual([r['Item'] for r in rows], [r[1] for r in source])
        for r, (_, name, _, qty, price, *_) in zip(rows, source):
            expected = qty * allowances[name] if qty and price is None else 0
            self.assertAlmostEqual(float(r['Applied allowance (USD)']), expected)
            if expected:
                self.assertEqual(r['Line total (USD)'], 'QUOTE')
            else:
                self.assertAlmostEqual(float(r['Line total (USD)']), qty * (price or 0))

    def test_palm_pad_clearances(self):
        pad = HP.place_palm_pad(HP.palm_pad().val())
        bounds = pad.BoundingBox()
        self.assertAlmostEqual(bounds.zmax, HP.Z_BOT, places=5)
        self.assertLess(bounds.ymax, HP.TH_PIN_Y - 1.5)
        self.assertLess(bounds.xmax, min(x for _, x in HP.LAYOUT.values()) - 1.5)
        self.assertLess(pad.intersect(HP.thumb_envelope().val()).Volume(), .001)

    def test_housing_and_tool_fit(self):
        tools = dict(HR.parked_tools())
        housings = dict(HR.housings())
        hardware = dict(HR.adjusters())
        cuts = []
        for r in HR.layout():
            key = r['entry']
            with self.subTest(route=key):
                points = HR.housing_points(r, 200)
                self.assertGreaterEqual(HR.min_bend_radius(points), HR.MIN_BEND_R)
                length = sum(math.dist(a, b) for a, b in zip(points, points[1:]))
                cuts.append(5 * math.ceil((length + HR.WRIST_INSERT + HR.lower_insert(r)) / 5))
                ferrule = hardware['lower_ferrule_' + key]
                housing = housings['housing_' + key]
                self.assertAlmostEqual(housing.distance(ferrule), 0, places=5)
                self.assertLess(housing.intersect(ferrule).Volume(), .001)
                if key in HR.PARKED_TOOLS:
                    tool = tools['tool_' + key]
                    self.assertLess(tool.intersect(housing).Volume(), .001)
                    if r['sleeved']:
                        self.assertLess(tool.intersect(hardware['sleeve_' + key]).Volume(), .001)
                if r['sleeved']:
                    seat = hardware['spring_seat_' + key]
                    spring = hardware['series_spring_' + key]
                    for part in (spring, ferrule):
                        self.assertLess(seat.intersect(part).Volume(), .001)
                        self.assertAlmostEqual(seat.distance(part), 0, places=5)
        self.assertEqual((len(cuts), min(cuts), max(cuts), sum(cuts)), (13, 40, 240, 1660))
