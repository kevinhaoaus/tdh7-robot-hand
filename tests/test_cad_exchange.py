import math
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'cad'))
import cadquery as cq
from audit_step import load_parts, intersections
import housing_routes as HR


class ExchangeTests(unittest.TestCase):
    def test_step_keeps_names_and_placement(self):
        a = cq.Assembly()
        a.add(cq.Workplane().box(2, 2, 2), name='left', loc=cq.Location(cq.Vector(10, 0, 0)))
        a.add(cq.Workplane().box(2, 2, 2), name='right', loc=cq.Location(cq.Vector(11, 0, 0)))
        with tempfile.TemporaryDirectory() as d:
            path = str(Path(d) / 'test.step')
            a.save(path)
            parts = load_parts(path)
        self.assertEqual({n for n, _ in parts}, {'left', 'right'})
        self.assertAlmostEqual(dict(parts)['left'].Center().x, 10)
        for prefix in ('left', 'right'):
            hits = list(intersections(parts, prefix))
            self.assertEqual(len(hits), 1)
            self.assertAlmostEqual(hits[0]['volume_mm3'], 4)
        self.assertEqual(list(intersections(parts, 'absent')), [])

    def test_touching_is_not_intersection(self):
        cube = cq.Workplane().box(2, 2, 2).val()
        self.assertEqual(list(intersections([('a', cube), ('b', cube.translate((2, 0, 0)))])), [])

    def test_bearing_axles_fit(self):
        bearings = dict(HR.pulleys())
        screws = dict(HR.axle_screw_solids())
        self.assertEqual(len(bearings), 13)
        for name, bearing in bearings.items():
            with self.subTest(name=name):
                self.assertTrue(bearing.isValid())
                self.assertEqual(len(bearing.Solids()), 1)
                self.assertAlmostEqual(bearing.Volume(), math.pi * (6**2 - 1.5**2) * 4, places=4)
                self.assertLess(bearing.intersect(screws[name.replace('bearing_', 'screw_', 1)]).Volume(), 1e-6)


if __name__ == '__main__':
    unittest.main()
