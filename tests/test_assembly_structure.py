import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'cad'))
import cadquery as cq
from audit_step import load_parts, intersections
from export_fusion import export_package, make_assembly
import forearm_stand as FS


class StructureTests(unittest.TestCase):
    def test_nested_exchange_preserves_parts_positions_and_types(self):
        cube = cq.Workplane().box(2, 3, 4).val()
        parts = [('index_proximal', cube.translate((8, 20, 30))),
                 ('servo_index', cube.translate((-10, 10, 20))),
                 ('spool_index', cube.translate((4, 10, 20))),
                 ('gopro_connector', cube.translate((4, 30, 50)))]
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/'source.step'
            a = cq.Assembly()
            for n, s in parts:
                a.add(s, name=n)
            a.save(str(path))
            out = Path(d)/'package'
            manifest = export_package(path, out)
            actual = dict(load_parts(out/'START_HERE.step'))
            self.assertEqual(set(actual), {n for n, _ in parts})
            for n, s in parts:
                self.assertLess((actual[n].Center()-s.Center()).Length, 1e-6)
                self.assertAlmostEqual(actual[n].Volume(), s.Volume())
            loaded = cq.Assembly.load(str(out/'START_HERE.step'))
            paths = [n for _, n, _, _ in loaded]
            self.assertTrue(any('01_Hand/02_Index/index_proximal' in n for n in paths))
            self.assertTrue(any('Reference_only/servo_index' in n for n in paths))
            sub = dict(load_parts(out/'01_Hand/02_Index/_assembly.step'))
            self.assertEqual(set(sub), {'index_proximal'})
            self.assertLess((sub['index_proximal'].Center()-actual['index_proximal'].Center()).Length, 1e-6)
            self.assertTrue(all((out/e['step']).exists() for e in manifest['components']))
            self.assertFalse(json.loads((out/'manifest.json').read_text())['native_timeline'])

    def test_factory_mounts_align_without_case_interference(self):
        import servo_mount as SM
        rear = FS.forearm_rear().val()
        self.assertTrue(rear.isValid())
        self.assertEqual(len(rear.Solids()), 1)
        for i, (name, y, zc) in enumerate(FS.SERVOS):
            hz = FS.horn_z(zc)
            self.assertAlmostEqual(hz, 18.9 + i*25)
            case = SM.place(SM.case_shape(), y, hz)
            self.assertTrue(case.isValid())
            self.assertLess(case.intersect(rear).Volume(), 1e-5)
            self.assertAlmostEqual(case.distance(rear), 0, places=5)
            for _, screw in SM.screws(y, hz):
                self.assertLess(screw.intersect(rear).Volume(), 1e-5)
                self.assertLess(screw.intersect(case).Volume(), 1e-5)
            # Centre of each open bay remains free behind the case.
            probe = cq.Workplane().box(FS.REAR_T+2, 8, 8).translate(
                (FS.X_REAR_BACK+FS.REAR_T/2, y, hz+20)).val()
            self.assertLess(probe.intersect(rear).Volume(), 1e-5)

    def test_horn_spacer_and_fastener_stack(self):
        import servo_mount as SM
        y, hz = 13.6, 18.9
        horn = SM.place(SM.drive_horn(), y, hz)
        spacer = FS.horn_spacer().val().rotate((0,0,0),(0,1,0),90).translate((SM.HORN_FACE_X,y,hz))
        self.assertAlmostEqual(spacer.distance(horn), 0, places=5)
        self.assertLess(spacer.intersect(horn).Volume(), 1e-5)
        self.assertAlmostEqual(spacer.BoundingBox().xmax, FS.SPOOL_X0)
        for radius, grooves, length in [(9,2,18),(7,2,18),(6,2,18),(5.5,1,16)]:
            adaptor = FS.spool_adaptor(radius, grooves).val()
            self.assertTrue(adaptor.isValid())
            _,_,_,width,_,cb=FS._spool_dims(radius,grooves)
            tip=FS.SPOOL_X0+width-cb-length
            # Supplier shaft thread starts at vendor Y=7.35 (tower X=-3.65).
            engagement=-3.65-tip
            self.assertGreater(engagement, 4)
            self.assertLess(engagement, 5)
        self.assertAlmostEqual(8-(2.5+3.4), 2.1) # M3 countersunk horn bolts

    def test_output_shaft_engages_drive_horn_on_spool_side(self):
        import servo_mount as SM
        # Compare against the independent, unrotated supplier assembly. A
        # mirrored/rear-side or detached horn must fail this engagement test.
        vendor=SM.vendor_parts()
        gear=next(s for n,s in vendor.items() if n.startswith('GE_'))
        horn=next(s for n,s in vendor.items() if '驱动' in n)
        factory_engagement=gear.intersect(horn).Volume()
        self.assertGreater(factory_engagement, 1)
        for _, y, zc in FS.SERVOS:
            hz=FS.horn_z(zc)
            shaft=SM.place(SM.output_shaft(), y, hz)
            drive=SM.place(SM.drive_horn(), y, hz)
            case=SM.place(SM.case_shape(), y, hz)
            self.assertTrue(shaft.isValid())
            self.assertAlmostEqual(shaft.intersect(drive).Volume(), factory_engagement, delta=0.01)
            self.assertLess(shaft.intersect(case).Volume(), 1e-5)
            b=shaft.BoundingBox()
            # An odd tooth count has an asymmetric bounding box; measure the
            # cylindrical centre-bore axis, not the tooth-envelope midpoint.
            from OCP.BRepAdaptor import BRepAdaptor_Surface
            bores=[BRepAdaptor_Surface(f.wrapped).Cylinder() for f in shaft.Faces()
                   if f.geomType()=='CYLINDER' and
                   abs(BRepAdaptor_Surface(f.wrapped).Cylinder().Radius()-1.25)<1e-4]
            self.assertTrue(bores)
            axis=bores[0].Axis()
            self.assertAlmostEqual(abs(axis.Direction().X()),1,places=6)
            self.assertAlmostEqual(axis.Location().Y(),y,places=6)
            self.assertAlmostEqual(axis.Location().Z(),hz,places=6)
            self.assertGreater(b.xmin, SM.REAR_MOUNT_X)
            self.assertGreater(b.xmax, drive.BoundingBox().xmin)
            self.assertLess(b.xmax, SM.HORN_FACE_X)


if __name__ == '__main__':
    unittest.main()
