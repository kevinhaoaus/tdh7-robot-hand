"""Editable mounting interfaces; dimensions in params.py, no assumed robot flange.

GoPro connector is in palm coordinates. Arm plate is in tower coordinates.
HERO5 needs its existing Frame: this part supplies the mating three-finger fork.
"""
import cadquery as cq
import params as P
import hand_parts as HP
import forearm_stand as FS
from lib import cyl, rbox


def gopro_connector():
    # Rear cover screw pair; the narrow bridge leaves the next screw row accessible.
    (x, ya), (xb, yb) = HP.cover_screws()[:2]
    if abs(x - xb) > 1e-6:
        raise ValueError('GoPro bridge requires a transverse pair of cover screws')
    t, z = P.GOPRO_BRIDGE_T, HP.Z_TOP
    body = rbox(8.0, abs(yb - ya) + 9.0, t, 2.0).translate((x, (ya + yb) / 2, z + t / 2))
    pitch = P.GOPRO_TAB_T + P.GOPRO_TAB_GAP
    width = 2 * pitch + P.GOPRO_TAB_T
    body = body.union(rbox(2 * P.GOPRO_TAB_R + 2, width + 4, t, 2).translate((x, 0, z + t / 2)))
    axis_z = z + t + 12.0
    for y in (-pitch, 0, pitch):
        tab = cq.Workplane().box(2 * P.GOPRO_TAB_R, P.GOPRO_TAB_T, 12.5).translate((x, y, z + t + 5.75))
        tab = tab.union(cyl(2 * P.GOPRO_TAB_R, P.GOPRO_TAB_T, 'Y', (x, y, axis_z)))
        body = body.union(tab)
    body = body.cut(cyl(P.GOPRO_BOLT_D, width + 2, 'Y', (x, 0, axis_z)))
    for y in (ya, yb):
        body = body.cut(cyl(P.M3_CLEAR, t + 2, 'Z', (x, y, z + t / 2)))
    return body


def arm_base_plate():
    """Blank underside for custom flange holes; four tower fasteners and cable opening."""
    lx, ly, t = P.ARM_PLATE_SIZE
    cx = FS.X_REAR_BACK / 2
    body = rbox(lx, ly, t, 5).translate((cx, 0, -t / 2))
    for x in (FS.INSERT_X_FRONT, FS.INSERT_X_REAR):
        for y in (-FS.INSERT_Y, FS.INSERT_Y):
            body = body.cut(cyl(P.M3_CLEAR, t + 2, 'Z', (x, y, -t / 2)))
            body = body.cut(cyl(6.4, 3.1, 'Z', (x, y, -t + 1.5)))
    body = body.cut(rbox(24, 32, t + 2, 3).translate((-20, 0, -t / 2)))
    return body
