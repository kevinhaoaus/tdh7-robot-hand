"""ST3215 supplier-reference geometry and rear factory mounting interface.

Source: https://docs.waveshare.com/ST3215_Servo/Resources-And-Documents
The supplier labels the drawing SCS215; verify the supplied C001 case before
printing. Factory PA2 pilots are not M3 threaded inserts or case-closing screws.
All dimensions below were read from the STEP and cross-checked with the drawing.
"""
from functools import lru_cache
from pathlib import Path
import cadquery as cq

VENDOR_STEP = Path(__file__).with_name('vendor')/'ST3215.step'
VENDOR_AXIS_X = -25.5
VENDOR_HORN_FACE_Y = 9.6
VENDOR_REAR_MOUNT_Y = -25.6
CASE_TRANSLATE_X = -11.0       # case's highest front face 7.5 -> tower -3.5
HORN_FACE_X = VENDOR_HORN_FACE_Y + CASE_TRANSLATE_X  # -1.4
REAR_MOUNT_X = VENDOR_REAR_MOUNT_Y + CASE_TRANSLATE_X  # -36.6
REAR_HOLE_Z_FROM_AXIS = (8.3, 32.75)  # 24.45 pitch along case
REAR_HOLE_HALF_WIDTH = 10.25         # 20.5 across case
MOUNT_CLEAR_D = 2.3
MOUNT_LAND_T = 2.0
MOUNT_SCREW_L = 5.0
MOUNT_ENGAGEMENT = MOUNT_SCREW_L-MOUNT_LAND_T
NEUTRAL_HORN_ANGLE = 45.0


@lru_cache(maxsize=1)
def vendor_parts():
    return {name.split('/')[-1]: shape.moved(loc)
            for shape,name,loc,_ in cq.Assembly.load(str(VENDOR_STEP))}


@lru_cache(maxsize=1)
def case_shape():
    parts=vendor_parts()
    case=[]
    for name, shape in parts.items():
        if not name.startswith(('ZK_', 'SG-ZIJI_', 'XG-ZIJI_')):
            continue
        if name.startswith('XG-ZIJI_') and not shape.isValid():
            # Supplier rear cover contains an invalid, buried 8 mm x 0.2 mm
            # cavity shell. Rebuild its external shell and the six other voids.
            # Preserve all external contact surfaces and mounting pilots.
            shells=[cq.Solid.makeSolid(s) for s in shape.Shells()]
            if len(shells)!=8 or abs(shells[-1].Volume()-6.1261)>0.001:
                raise ValueError('Supplier rear-cover topology changed')
            shape=shells[0].cut(*shells[1:-1],tol=1e-5).clean()
        if not shape.isValid():
            raise ValueError(f'Invalid supplier case piece: {name}')
        case.append(shape)
    if len(case)!=3:
        raise ValueError('Supplier case component names changed')
    result=case[0].fuse(*case[1:]).clean()
    if not result.isValid():
        raise ValueError('Invalid fused supplier case')
    return result


@lru_cache(maxsize=1)
def drive_horn():
    horn=next(s for n,s in vendor_parts().items() if '驱动' in n)
    # Set the pictured neutral horn to the adaptor's diagonal hole pattern.
    # Firmware zero is calibrated after assembly; this is not a spline index claim.
    return horn.rotate((VENDOR_AXIS_X,0,0),(VENDOR_AXIS_X,1,0),NEUTRAL_HORN_ANGLE)


@lru_cache(maxsize=1)
def output_shaft():
    """Supplier output spline, including its central screw bore.

    Retain the exposed native Y=4.91..8.1 portion, 0.01 mm beyond the
    case face at Y=4.9; omit the internal bearing/gear geometry. Rotate the spline
    with the horn so their supplier mating relationship is preserved. The
    supplier's spline/horn solids already overlap slightly; retain and report
    that reference overlap instead of cutting either purchased part to hide it.
    """
    gear=next(s for n,s in vendor_parts().items() if n.startswith('GE_'))
    gear=gear.rotate((VENDOR_AXIS_X,0,0),(VENDOR_AXIS_X,1,0),NEUTRAL_HORN_ANGLE)
    clip=cq.Workplane().box(50,5.09,50).translate((VENDOR_AXIS_X,7.455,0)).val()
    shaft=gear.intersect(clip,tol=1e-5).clean()
    if not shaft.isValid() or len(shaft.Solids())!=1:
        raise ValueError('Invalid supplier output shaft extraction')
    return shaft


def place(shape,y,horn_z):
    # Vendor XYZ -> tower ZXY (proper rotation, not a reflection).
    return shape.rotate((0,0,0),(1,1,1),-120).translate(
        (CASE_TRANSLATE_X,y,horn_z-VENDOR_AXIS_X))


def mounting_holes(y,horn_z):
    return [(y+side*REAR_HOLE_HALF_WIDTH,horn_z+dz)
            for dz in REAR_HOLE_Z_FROM_AXIS for side in (-1,1)]


def screws(y,horn_z):
    out=[]
    seat=REAR_MOUNT_X-MOUNT_LAND_T
    for i,(hy,hz) in enumerate(mounting_holes(y,horn_z)):
        # Smooth 1.5 mm screw core fits the supplier's 1.6 mm PA2 pilot.
        # Major thread is 2 mm and intentionally omitted, not a smaller fastener.
        core=cq.Solid.makeCylinder(0.75,MOUNT_SCREW_L,cq.Vector(seat,hy,hz),cq.Vector(1,0,0))
        head=cq.Solid.makeCylinder(1.9,1.5,cq.Vector(seat-1.5,hy,hz),cq.Vector(1,0,0))
        out.append((f'case_screw_{i}',core.fuse(head)))
    return out
