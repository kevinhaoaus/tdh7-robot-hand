import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'cad'))
import cadquery as cq
from spring_specs import CompressionSpring, SPREAD, SERIES
import params as P
import hand_parts as HP
import forearm_stand as FS
from lib import cyl


class SpringTests(unittest.TestCase):
    def test_known_rate_and_scaling(self):
        s = CompressionSpring(.5, 6, 20, 12)
        self.assertAlmostEqual(s.rate, .2700037565740045, places=8)
        self.assertAlmostEqual(CompressionSpring(.5, 6, 20, 24).rate, s.rate/2)
        self.assertAlmostEqual(s.force(8), 2.160030052592036, places=7)
        with self.assertRaises(ValueError):
            s.force(13)  # reaches estimated solid height

    def test_preload_firmware_and_travel(self):
        import re
        fw = (Path(__file__).resolve().parents[1]/'firmware/tdh7_firmware/tdh7_firmware.ino').read_text()
        preload = float(re.search(r'EXT_RETURN_PRELOAD_N\s*=\s*([\d.]+)f', fw)[1])
        self.assertAlmostEqual(preload, P.EXT_PRETENSION_N, places=2)
        self.assertGreater(SERIES.force(P.EXT_SPRING_PRECOMP - 4.1), 0)
        self.assertGreater(SPREAD.free_length-P.SPREAD_SPRING_PRECOMP-P.SPREAD_STROKE,
                           SPREAD.estimated_solid_length+1)

    def test_series_seat_fits_spring_and_sleeve_over_take_up(self):
        sleeve, seat = FS.extensor_spring_sleeve().val(), FS.spring_ferrule_seat().val()
        self.assertTrue(seat.isValid())
        self.assertEqual(len(seat.Solids()), 1)
        for extra in (0, 2, 4.1):
            length = 12 + extra
            shell = cyl(6, length, 'Z', (0, 0, 7.6+length/2)).cut(cyl(5, length+2, 'Z', (0, 0, 7.6+length/2))).val()
            placed = seat.translate((0, 0, 7.6+length))
            self.assertLess(placed.intersect(sleeve).Volume(), 1e-5)
            self.assertLess(placed.intersect(shell).Volume(), 1e-5)
            self.assertLess(shell.intersect(sleeve).Volume(), 1e-5)

    def test_spread_seats_and_coils_through_full_stroke(self):
        parts = [HP.palm_frame().val(), HP.palm_cover().val()]
        bar = HP.spread_bar().val()
        for s in parts+[bar]:
            self.assertTrue(s.isValid())
            self.assertEqual(len(s.Solids()), 1)
        start = HP.plateau_x0()
        rest = HP.bar_channel()[0] + .3 + P.SPREAD_STROKE
        self.assertAlmostEqual(rest-start, 11)
        for move in (0, .8, 1.6, 2.4, 3.2):
            shifted = bar.translate((-move,0,0))
            for fixed in parts:
                self.assertLess(shifted.intersect(fixed).Volume(), .01)
            for y in (-P.SPREAD_SPRING_Y, P.SPREAD_SPRING_Y):
                length = rest-move-start
                mid = ((rest-move+start)/2, y, HP.spring_z())
                shell = cyl(4, length, 'X', mid).cut(cyl(3.4, length+2, 'X', mid)).val()
                for fixed in parts+[shifted]:
                    self.assertLess(shell.intersect(fixed).Volume(), .01)


if __name__ == '__main__': unittest.main()
