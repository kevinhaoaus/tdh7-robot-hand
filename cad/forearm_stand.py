"""
Forearm tower, spools and stand.

Tower coordinates: X forward (palm faces +X), Y lateral, Z up. The front plate occupies x in
[-6, 0]; servos sit behind it with their output horns facing +X through the plate; dual-groove
spools are in front of the plate. v2 routing fix: each tendon rises from its spool into a redirect
block above it, wraps a 623VV bearing that tips it forward (out of the spool plane, toward its
own wrist pocket) into an M5 barrel adjuster screwed into the block; the lined housing leaves the
adjuster in the free space in front of the spools, is clipped by the comb under the cap and enters
the wrist plate vertically through guide holes in the cap. Routing geometry: housing_routes.py.
"""
import math
import cadquery as cq
import params as P
import hand_parts as HP
import servo_mount as SM
from lib import cyl, rbox, tube

S = P.SERVO
FRONT_T, REAR_T = 6.0, 6.0
REC_F, REC_R = 2.5, 2.0
X_FRONT_BACK = -FRONT_T
X_SERVO_TOP = X_FRONT_BACK + REC_F
X_SERVO_BOT = X_SERVO_TOP - S["body_h"]
X_REAR_FRONT = X_SERVO_BOT + REC_R
X_REAR_BACK = X_REAR_FRONT - REAR_T
TW = P.FOREARM_W
TH = P.FOREARM_H   # 236 in v2 (was 210): +26 mm gives the top servos room to turn their housings vertical
HORN_FROM_CENTRE = S["body_l"] / 2 - S["horn_offset"]   # horn axis below the body centre

# (name, y_centre, z_centre of servo body); horn at z_centre - HORN_FROM_CENTRE
YC = 13.6  # retain proven tendon lane centres while correcting the case envelope
# v2 order: spread (one tendon, no spring sleeve, pocket nearest the spools) on top, where there
# is least height left to turn a housing vertical; thumb_abd low so its two far-apart pockets
# are reached before the finger housings fill the front lane.
SERVOS = [("index", YC, 31.4), ("ring", -YC, 56.4), ("thumb_abd", YC, 81.4), ("middle", -YC, 106.4),
          ("thumb_flex", YC, 131.4), ("little", -YC, 156.4), ("spread", YC, 181.4)]
SPOOL_R = {"index": P.SPOOL_R_FINGER, "middle": P.SPOOL_R_FINGER, "ring": P.SPOOL_R_FINGER,
           "little": P.SPOOL_R_FINGER, "thumb_flex": P.SPOOL_R_THUMB, "thumb_abd": P.SPOOL_R_ABD,
           "spread": P.SPOOL_R_SPREAD}
SPOOL_X0 = 2.0                     # adaptor back face; horn face is -1.4
SPOOL_END_FL = 2.5                 # v2.2: back / front flange thickness (was 1.5): knot exit holes + front flange cone
SPOOL_MID_FL = 2.0
GROOVE_X = (SPOOL_X0 + SPOOL_END_FL + P.SPOOL_GROOVE_W / 2,
            SPOOL_X0 + SPOOL_END_FL + P.SPOOL_GROOVE_W * 1.5 + SPOOL_MID_FL)
WRIST_X = 28.0                     # palm centre plane (palm Z=0) in tower X
COMB_Z = TH - 14.0                 # housing comb (6 mm plate) under the cap; every housing passes it
COMB_T = 6.0
FS_TH_CLIP = TH - 1.0              # print chins stay below the cap
# print chins off: the keep-out fuse hung the front build (> 8 h) and the chins left the worst six bosses
# overhanging anyway -> forearm_front prints with paint-on supports under the seat bosses / nut collars
PRINT_CHINS = False
COMB_X = (8.0, 46.0)
COMB_SCREW_X = 16.0                # M3 through each cap gusset into the comb ends
CAP_W = HP.WRIST_W + 4.0           # v2: wrist plate is palm-wide; thumb flexion pair arrives at y = 44
GUSSET_T = 4.0
GUSSET_IN = CAP_W / 2 - GUSSET_T   # inner face of the side gussets (|y|); housings stay inside it
# cap-to-palm bolts (M3x30 from below through cap + wrist plate); the housings keep a 3.5 mm-radius
# access column free under each one (housing_routes optimiser) and the comb has a hole there
PALM_BOLTS = [(WRIST_X - zp, sy * 34.0) for zp in (-13.0, 2.5, 11.5) for sy in (-1, 1)]
PALM_BOLT_ACCESS_D = 7.0
# v2.2: the bolts are put into the cap holes before the housings (heads hang in the top PALM_BOLT_HEAD_Z mm) and
# are tightened from below with a 2.5 mm ball-end hex key tilted PALM_KEY_TILT deg outward (away from y = 0);
# the routing keeps the head zone (r 2.9) and the tilted key line (r 1.6, PALM_KEY_LEN) free.
PALM_BOLT_HEAD_Z, PALM_KEY_TILT, PALM_KEY_LEN = 8.0, 20.0, 100.0


PALM_KEY_DIR = {(25.5, 34.0): (19.0, 85.0)}     # (tilt, azimuth deg) where the default outward tilt is crowded


def palm_key_axis(bx, by):
    tilt, az = PALM_KEY_DIR.get((round(bx, 1), round(by, 1)), (PALM_KEY_TILT, 90.0 if by > 0 else -90.0))
    t, a = math.radians(tilt), math.radians(az)
    return (bx, by, TH - PALM_BOLT_HEAD_Z), (math.sin(t) * math.cos(a), math.sin(t) * math.sin(a), -math.cos(t))
# FSR cable exit in the cap under the wrist-plate FSR pass (palm z in [Z_SPLIT - 0.5, Z_SPLIT + 3.5])
FSR_X = (WRIST_X - (HP.Z_SPLIT + 3.5) - 0.25, WRIST_X - (HP.Z_SPLIT - 0.5) + 0.25)
FSR_SLOT_W = 7.5
# v2.2: groove 4.2 wide x 2.2 deep: >= 0.8 mm to the palm-bolt counterbore (D6, y -34), the cap-screw holes
# (y -INSERT_Y) and the cap-screw counterbore floors; runs out through the cap's rear edge so the 10 FSR wires
# go down the back of the rear plate to the stand-lid slot behind the tower
FSR_GROOVE_Y = (HP.FSR_Y - 2.2, HP.FSR_Y + 2.0)
FSR_SLOT_Y = FSR_GROOVE_Y
FSR_GROOVE_D = 2.2
FSR_GROOVE_X0 = X_REAR_BACK - 1.0
# heat-set inserts in the plate top/bottom edges (cap + stand-lid screws): v2.2 moved to x -4.5 / X_REAR_BACK + 4.5,
# |y| 23.3, each in a boss 9 (x) x 8 (y) x 6.5 so the insert bore keeps >= 2 mm wall (was 1.0)
INSERT_Y = 23.3
# v2.3: front-to-rear column screws. The -y middle one moved from z = TH/2 (buried under the middle_flex cage)
# to z = 94.5, the free band between the ring_flex (z <= 82) and middle_flex (z >= 107) blocks.
COLUMN_Z = {+1: (6.0, TH / 2, TH - 6.0), -1: (6.0, 94.5, TH - 6.0)}


def column_positions():
    return [(sy * (TW / 2 - 5), z) for sy in (1, -1) for z in COLUMN_Z[sy]]
INSERT_X_FRONT = X_FRONT_BACK + 1.5
INSERT_X_REAR = X_REAR_BACK + 4.5
INSERT_BOSS = (9.0, 8.0, 6.5)


def horn_z(zc):
    return zc - HORN_FROM_CENTRE


# ----------------------------------------------------------------------------- spool
# v2.3 (review round 2): the horn bolts no longer pass through the spool (on the 14 mm circle they cut the
# grooves of the R7/R6/R5.5 spools). The back flange is a separate ADAPTOR DISC screwed to the horn with 4 flush
# countersunk M3 screws; the grooved spool body keys onto the disc's hex boss and is clamped by one long central
# M3 screw (replaces the horn centre screw) through spool body, boss and horn into the servo shaft.
ADAPTOR_HEX_AF, ADAPTOR_HEX_FIT = 7.0, 0.3
ADAPTOR_CSK = (6.2, 1.6)          # M3 countersink: head dia, depth
GROOVE_CHAMFER = 1.0              # 45 deg chamfer at the groove floor / ceiling corner (rest of the ceiling flat)
KNOT_SLOT_DEPTH = 1.7             # groove-A knot slot in the adaptor back face (2.0 left 0.5 mm under the knot)


def _spool_dims(R, grooves):
    fe, fm, g = SPOOL_END_FL, SPOOL_MID_FL, P.SPOOL_GROOVE_W
    w = fe + g + (fm + g if grooves == 2 else 0) + fe
    sock = 3.5 if grooves == 2 else 2.0          # hex socket depth in the spool body
    cb = 3.2 if grooves == 2 else 1.5            # centre-screw head counterbore (spread: head stands 1.5 proud)
    return fe, fm, g, w, sock, cb


def spool(R, grooves=2):
    """Grooved spool body (local z from SPOOL_END_FL to w; the back flange z 0..SPOOL_END_FL is spool_adaptor).
    Printed horn side down. Groove walls are flat (full-thickness flanges out to the rim R + SPOOL_FLANGE) with a
    1 mm 45 deg chamfer where floor meets ceiling, so the printed ceiling ledge is 2.8 mm. Groove B's tendon goes
    through a 1.2 mm axial hole in the front flange at r = R + 1 and is knotted on the front face."""
    fe, fm, g, w, sock, cb = _spool_dims(R, grooves)
    ro = R + P.SPOOL_FLANGE
    body = cq.Workplane("XY").circle(ro).extrude(w - fe).translate((0, 0, fe))
    r0 = R - P.TENDON_D / 2
    c = GROOVE_CHAMFER
    z = fe
    gz = []
    for i in range(grooves):
        prof = [(r0, z - 0.01 if i == 0 else z), (ro + 1, z - 0.01 if i == 0 else z), (ro + 1, z + g), (r0 + c, z + g), (r0, z + g - c)]
        ring = cq.Workplane("XZ").polyline(prof).close().revolve(360, (0, 0, 0), (0, 1, 0))
        body = body.cut(ring)
        gz.append(z + g / 2)
        z += g + fm
    # hex socket for the adaptor boss, centre screw hole + head counterbore
    body = body.cut(cq.Workplane("XY").polygon(6, (ADAPTOR_HEX_AF + ADAPTOR_HEX_FIT) / math.cos(math.pi / 6))
                    .extrude(sock + 0.01).translate((0, 0, fe - 0.01)))
    body = body.cut(cyl(P.M3_CLEAR, w + 2, "Z", (0, 0, w / 2)))
    body = body.cut(cyl(6.4, cb + 0.01, "Z", (0, 0, w - cb / 2 + 0.005)))
    if grooves == 2:    # groove B anchor: axial hole through the front flange at r = R + 1
        ra = R + 1.0
        body = body.cut(cyl(1.2, fe + 1.0, "Z", (0, -ra, w - fe / 2)))
    return body


def horn_spacer():
    """3.4 mm spacer: factory horn face -1.4 to existing spool back face +2."""
    t=SPOOL_X0-SM.HORN_FACE_X
    body=cq.Workplane('XY').circle(9.6).extrude(t)
    body=body.cut(cyl(P.M3_CLEAR,t+2,'Z',(0,0,t/2)))
    for i in range(4):
        a=math.pi/4+i*math.pi/2
        body=body.cut(cyl(3.3,t+2,'Z',(7*math.cos(a),7*math.sin(a),t/2)))
    return body


def spool_adaptor(R, grooves=2):
    """Back flange of the spool as a separate disc (dia 2(R + SPOOL_FLANGE), SPOOL_END_FL thick): 4 countersunk
    M3 x 8 through the spacer into the horn on the horn bolt circle, a 7 mm AF hex boss that keys the spool body, central 3.4 hole
    for the long centre screw. Groove A's tendon passes a 1.2 mm hole at r = R + 1 and is knotted in a 2 mm
    deep radial slot on the back (horn) face. Printed horn face down."""
    fe, fm, g, w, sock, cb = _spool_dims(R, grooves)
    ro = R + P.SPOOL_FLANGE
    body = cq.Workplane("XY").circle(ro).extrude(fe)
    # lobes round the 4 countersinks so the rim keeps >= 0.85 mm on the small (R6, R5.5) adaptors
    for i in range(S["horn_bolt_n"]):
        a = 2 * math.pi * i / S["horn_bolt_n"] + math.pi / 4
        body = body.union(cyl(ADAPTOR_CSK[0] + 1.8, fe, "Z", (S["horn_bolt_circle"] / 2 * math.cos(a), S["horn_bolt_circle"] / 2 * math.sin(a), fe / 2)))
    boss = (cq.Workplane("XY").polygon(6, ADAPTOR_HEX_AF / math.cos(math.pi / 6)).extrude(sock - 0.2)
            .translate((0, 0, fe)))
    body = body.union(boss)
    body = body.cut(cyl(P.M3_CLEAR, fe + sock + 2, "Z", (0, 0, (fe + sock) / 2)))
    hd, hdep = ADAPTOR_CSK
    for i in range(S["horn_bolt_n"]):
        a = 2 * math.pi * i / S["horn_bolt_n"] + math.pi / 4
        x, y = S["horn_bolt_circle"] / 2 * math.cos(a), S["horn_bolt_circle"] / 2 * math.sin(a)
        body = body.cut(cyl(S["horn_bolt_d"] + 0.2, fe + 2, "Z", (x, y, fe / 2)))
        body = body.cut(cq.Solid.makeCone((S["horn_bolt_d"] + 0.2) / 2, hd / 2, hdep + 0.01, cq.Vector(x, y, fe - hdep), cq.Vector(0, 0, 1)))
    ra = R + 1.0                       # groove A anchor at +y (horn bolts are at 45 deg)
    body = body.cut(cyl(1.2, fe + 1.0, "Z", (0, ra, fe / 2)))
    slot = cq.Workplane("XY").box(2.6, ro + 1.0 - (ra - 1.3), KNOT_SLOT_DEPTH, centered=(True, False, False)).translate((0, ra - 1.3, -0.01))
    body = body.cut(slot)
    return body


# ----------------------------------------------------------------------------- tower plates
def _servo_recess(x_face, depth, into):
    """recess of the servo end face; into=+1 cuts toward +X from x_face."""
    sol = None
    for name, y, zc in SERVOS:
        b = cq.Workplane("XY").box(depth + 0.01, S["body_w"] + 2 * P.FIT_GAP, S["body_l"] + 2 * P.FIT_GAP,
                                   centered=(False, True, True)).translate((x_face if into > 0 else x_face - depth, y, zc))
        sol = b if sol is None else sol.union(b)
    return sol


def _solid_wp(solid):
    return cq.Workplane("XY").add(solid)


def _redirect_blocks():
    """One block per tendon (fused with the front plate face): carries the 623VV bearing on an
    M3x12 axle screw (thread-formed into the far wall) and the boss with the captive M5 nut the barrel
    adjuster turns through."""
    import housing_routes as HR
    sol = None
    for r in HR.layout():
        lo, hi = HR.cage_box(r)
        b = cq.Workplane("XY").box(*(hi[i] - lo[i] for i in range(3)), centered=False).translate(tuple(lo))
        p0, d, L, R = HR.boss_segment(r)
        # seat boss with a tapered rim (r BOSS_R -> BOSS_FACE_R over the last BOSS_TAPER_L mm; the face stays
        # flat out to BOSS_FACE_R > nut corners); keeps boss rims out of neighbouring axle-screw insertion corridors
        ch = HR.BOSS_TAPER_L
        V = cq.Vector
        boss = cq.Solid.makeCylinder(R, L - ch, V(*p0), V(*d)).fuse(
            cq.Solid.makeCone(R, HR.BOSS_FACE_R, ch, V(*p0) + V(*d) * (L - ch), V(*d)))
        b = b.union(cq.Workplane("XY").add(boss.clean()))
        sol = b if sol is None else sol.union(b)
    return sol


def _route_cuts(r):
    """Cuts that belong to one tendon's redirect block, except its axle (see _axle_cuts)."""
    import housing_routes as HR
    V = cq.Vector
    lo, hi = HR.cage_box(r)
    C, ax, u, d = r["C"], r["axis"], r["u"], r["d"]
    cuts = []
    # tendon entry from the spool: vertical 3 mm bore up to the bearing slot
    z0 = lo[2] - 1.0
    cuts.append(cq.Solid.makeCylinder(1.5, r["contact"][2] - z0 + 1.0, V(r["tan_pt"][0], r["tan_pt"][1], z0), V(0, 0, 1)))
    # bearing slot, open downward (the bearing drops in before the spool is fitted)
    w = HR.PULLEY_W + 2 * HR.SLOT_GAP
    cuts.append(cq.Solid.makeCylinder(HR.SLOT_R, w, V(*C) - V(*ax) * (w / 2), V(*ax)))
    # ...only down through its OWN block (v2.1: was 40 mm, which cut into the blocks below)
    pl = cq.Plane(origin=C, xDir=u, normal=ax)              # local y = -Z
    dep = C[2] - lo[2] + 1.5
    cuts.append(cq.Workplane(pl).center(0, dep / 2).rect(2 * HR.SLOT_R, dep).extrude(w / 2, both=True).val())
    # M5 shank hole through the seat boss (adjuster held by an M5 nut on the boss face, review A);
    # nothing is cut beyond the face, so no route's bore enters another block
    cuts.append(cq.Solid.makeCylinder(HR.SEAT_HOLE_D / 2, HR.SEAT_GAP + 1.0, V(*r["Q"]) - V(*d) * 1.0, V(*d)))
    # clearance around the nut collar from the nut face outward (nut drop-in corridor); the collar with the
    # captive-nut hex pocket is added back afterwards (_nut_collars). Keep this LAST (see _redirect_cuts).
    cuts.append(cq.Solid.makeCylinder(HR.WRENCH_D / 2, HR.WRENCH_L, V(*r["seat"]), V(*d)))
    return cuts


def _nut_collars():
    """Captive-nut collars on the seat-boss faces (union after the cuts)."""
    import housing_routes as HR
    sol = None
    for r in HR.layout():
        c = cq.Solid.makeCylinder(HR.NUT_COLLAR_R, HR.NUT5_T, cq.Vector(*r["seat"]), cq.Vector(*r["d"]))
        sol = _solid_wp(c) if sol is None else sol.union(_solid_wp(c))
    return sol


def _nut_pockets():
    import housing_routes as HR
    sol = None
    for r in HR.layout():
        c = HR.nut_hex(r, HR.NUT_POCKET_AF, HR.NUT5_T + 0.6, 0.0)
        sol = _solid_wp(c) if sol is None else sol.union(_solid_wp(c))
    return sol


def _axle_cuts(r):
    """M3 axle screw for one bearing, cut only through its own block (spec in housing_routes.axle)."""
    import housing_routes as HR
    return [c for c, _role in HR.axle_cut_solids(r)]


def _redirect_cuts():
    import housing_routes as HR
    sol = None
    for r in HR.layout():
        for c in _route_cuts(r) + _axle_cuts(r):
            sol = _solid_wp(c) if sol is None else sol.union(_solid_wp(c))
    return sol


def _insert_bosses(body, x_ins, x_boss0):
    """Bosses at the plate top/bottom edges around the M3 heat-set inserts for the cap / stand-lid screws."""
    bx, by, bz = INSERT_BOSS
    for y in (-INSERT_Y, INSERT_Y):
        for z0 in (0.0, TH - bz):
            body = body.union(cq.Workplane("XY").box(bx, by, bz, centered=False).translate((x_boss0, y - by / 2, z0)))
        body = body.cut(cyl(P.M3_INSERT_D, P.M3_INSERT_L, "Z", (x_ins, y, TH - P.M3_INSERT_L / 2 + 0.01)))
        body = body.cut(cyl(P.M3_INSERT_D, P.M3_INSERT_L, "Z", (x_ins, y, P.M3_INSERT_L / 2 - 0.01)))
    return body


def _prism_minus_x(solid, length):
    """Region swept by `solid` translated along -x by 0..length (union of its face prisms)."""
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.gp import gp_Vec
    acc = solid
    for k, f in enumerate(solid.Faces()):
        try:
            pr = cq.Shape.cast(BRepPrimAPI_MakePrism(f.wrapped, gp_Vec(-length, 0, 0)).Shape())
            nxt = acc.fuse(pr, tol=1e-4)
            if nxt.isValid() and nxt.Volume() > acc.Volume() - 1e-6:
                acc = nxt
            else:
                print(f"    _prism_minus_x: face {k} skipped (fuse invalid or lost volume)", flush=True)
        except Exception as ex:
            print(f"    _prism_minus_x: face {k} skipped ({type(ex).__name__})", flush=True)
    return acc.clean()


def _print_chins():
    """v2.2 (review M1): forearm_front prints 'x_down' (+x up). Under every seat boss and nut collar a chin
    fills the space straight 'below' it in print (toward -x, down to the plate), so neither prints as an
    overhang and the 117 N seat load goes straight into the cage / plate. Each chin is carved by the grown
    keep-out envelopes of every moving element, assembly corridor, spool sweep and bolt column.
    Returns a list of solids (one per route)."""
    import housing_routes as HR
    V = cq.Vector
    keep = None
    for k in HR.keepouts():
        try:
            keep = k if keep is None else keep.fuse(k, tol=1e-4)
        except Exception:
            keep = keep.fuse(k)
    out = []
    for r in HR.layout():
        p0, d, L, R = HR.boss_segment(r)
        boss = cq.Solid.makeCylinder(R, L, V(*p0), V(*d))
        collar = cq.Solid.makeCylinder(HR.NUT_COLLAR_R, HR.NUT5_T, V(*r["seat"]), V(*d))
        sh = boss.fuse(collar).clean()
        bb = sh.BoundingBox()
        c = _prism_minus_x(sh, bb.xmax + 1.0)
        clip = cq.Solid.makeBox(bb.xmax + 2.0, bb.ylen + 2.0, FS_TH_CLIP - bb.zmin + 1.0, V(-1.0, bb.ymin - 1.0, bb.zmin - 1.0))
        try:
            c = c.intersect(clip).cut(keep, tol=1e-4).clean()
        except Exception as ex:
            print(f"  _print_chins: {r['entry']} SKIPPED (clip/carve failed: {type(ex).__name__})", flush=True)
            continue
        if c.isValid() and c.Volume() > 1.0:
            out.append(c)
        else:
            print(f"  _print_chins: {r['entry']} SKIPPED (valid={c.isValid()}, vol={c.Volume():.2f})", flush=True)
    print(f"  _print_chins: {len(out)}/{len(HR.layout())} chins", flush=True)
    assert len(out) >= 1, "no print chins built"
    return out


def forearm_front():
    body = cq.Workplane("XY").box(FRONT_T, TW, TH, centered=(False, True, False)).translate((-FRONT_T, 0, 0))
    body = body.cut(_servo_recess(-FRONT_T, REC_F, +1))
    for name, y, zc in SERVOS:
        body = body.cut(cyl(S["horn_d"] + 3.0, FRONT_T + 2, "X", (-FRONT_T / 2, y, horn_z(zc))))
    body = body.union(_redirect_blocks())
    body = body.cut(_redirect_cuts())
    # captive M5 nuts: collar back on each boss face, hex pocket in it, then re-cut every route's tendon /
    # slot / seat-hole cuts and the axles so no collar fills a neighbour's feature
    body = body.union(_nut_collars())
    for c in (_print_chins() if PRINT_CHINS else []):
        body = body.union(cq.Workplane("XY").add(c))
    body = body.cut(_nut_pockets())
    import housing_routes as HR
    rc = None
    for r in HR.layout():
        for c in _route_cuts(r)[:-1] + _axle_cuts(r):
            rc = _solid_wp(c) if rc is None else rc.union(_solid_wp(c))
    body = body.cut(rc)
    # screws into rear-plate columns, cap and lid
    for y, z in column_positions():
        if True:
            body = body.cut(cyl(P.M3_CLEAR, FRONT_T + 2, "X", (-FRONT_T / 2, y, z)))
            body = body.cut(cyl(6.0, 3.0, "X", (-1.5 + 0.01, y, z)))
    body = _insert_bosses(body, INSERT_X_FRONT, X_FRONT_BACK - 3.0)
    return body


def forearm_rear():
    body = cq.Workplane("XY").box(REAR_T, TW, TH, centered=(False, True, False)).translate((X_REAR_BACK, 0, 0))
    # Open windows, not blind rear pockets: no residual pocket floors behind
    # the case/connector. Factory mounting pads and four PA2 screws retain each case.
    body = body.cut(_servo_recess(X_REAR_FRONT + 0.01, REAR_T + 0.02, -1))
    col_len = X_FRONT_BACK - X_REAR_FRONT
    for y, z in column_positions():
        if True:
            col = cq.Workplane("XY").box(col_len, 9.0, 9.0, centered=(False, True, True)).translate((X_REAR_FRONT, y, z))
            col = col.cut(cyl(P.M3_INSERT_D, P.M3_INSERT_L, "X", (X_FRONT_BACK - P.M3_INSERT_L / 2 + 0.01, y, z)))
            body = body.union(col)
    # Keep the central spine; wiring can exit each full case window. A separate
    # top cable window sits above the highest servo rather than slicing the spine.
    body = body.cut(cq.Workplane("XY").box(REAR_T+2, 12.0, 18.0).translate(
        (X_REAR_BACK+REAR_T/2, 0, TH-17.0)))
    # Two crossbars per servo attach to its four factory PA2 mounting pilots.
    # Counterbores leave a 2 mm land against the rear mounting-pad plane.
    for _, y, zc in SERVOS:
        for dz in SM.REAR_HOLE_Z_FROM_AXIS:
            hz = horn_z(zc)+dz
            length = SM.REAR_MOUNT_X-X_REAR_BACK
            bar = cq.Workplane().box(length, S["body_w"]+1.0, 7.0).translate(
                ((X_REAR_BACK+SM.REAR_MOUNT_X)/2,y,hz+(0.7 if dz>20 else 0)))
            body = body.union(bar)
        for hy,hz in SM.mounting_holes(y,horn_z(zc)):
            body = body.cut(cyl(SM.MOUNT_CLEAR_D, REAR_T+2, 'X',
                                (X_REAR_BACK+REAR_T/2,hy,hz)))
            depth = SM.REAR_MOUNT_X-SM.MOUNT_LAND_T-X_REAR_BACK
            body = body.cut(cyl(4.5,depth+0.01,'X',(X_REAR_BACK+depth/2-0.005,hy,hz)))
    body = _insert_bosses(body, INSERT_X_REAR, X_REAR_BACK)
    return body


def forearm_cap():
    """Top cap: closes the tower and carries the wrist plate over the housing bundle."""
    x0, x1 = X_REAR_BACK, WRIST_X + 20.0
    t = 6.0
    body = rbox(x1 - x0, CAP_W, t, 5.0, center=(False, True, False)).translate((x0, 0, TH))
    # v2: one guide hole per housing, exactly under its ferrule pocket (housings arrive vertical)
    import housing_routes as HR
    for e in HR.entries():
        px, py, _ = HR.pocket(e)
        body = body.cut(cyl(HR.CAP_GUIDE_D, t + 2, "Z", (px, py, TH + t / 2)))
    for y in (-INSERT_Y, INSERT_Y):
        for x in (INSERT_X_FRONT, INSERT_X_REAR):
            body = body.cut(cyl(P.M3_CLEAR, t + 2, "Z", (x, y, TH + t / 2)))
            body = body.cut(cyl(6.0, 3.0, "Z", (x, y, TH + t - 1.5 + 0.01)))
    for x, y in PALM_BOLTS:            # wrist / palm through-bolts, M3x30 from below (palm z -> tower x = WRIST_X - z)
        body = body.cut(cyl(P.M3_CLEAR, t + 2, "Z", (x, y, TH + t / 2)))
        body = body.cut(cyl(6.0, 3.0, "Z", (x, y, TH + 1.5 - 0.01)))
    # FSR cable exit under the wrist-plate FSR pass + underside groove to the cap's rear edge (wires then run
    # down the back of the rear plate to the stand-lid slot behind the tower)
    fx0, fx1 = FSR_X
    sy0, sy1 = FSR_SLOT_Y
    body = body.cut(cq.Workplane("XY").box(fx1 - fx0, sy1 - sy0, t + 2, centered=(False, False, True))
                    .translate((fx0, sy0, TH + t / 2)))
    gy0, gy1 = FSR_GROOVE_Y
    body = body.cut(cq.Workplane("XY").box(fx1 - FSR_GROOVE_X0, gy1 - gy0, FSR_GROOVE_D + 0.01, centered=False)
                    .translate((FSR_GROOVE_X0, gy0, TH - 0.01)))
    # side gussets at the cap edges (|y| in [GUSSET_IN, CAP_W/2]); "XZ" extrudes toward -Y
    for sy in (-1, 1):
        g = (cq.Workplane("XZ").polyline([(0, TH), (WRIST_X + 15, TH), (0, TH - 40)]).close()
             .extrude(GUSSET_T).translate((0, CAP_W / 2 if sy > 0 else -GUSSET_IN, 0)))
        body = body.union(g)
    for sy in (-1, 1):                 # comb screws (M3 x 10 through the gusset into the comb end)
        body = body.cut(cyl(P.M3_CLEAR, GUSSET_T + 4.0, "Y", (COMB_SCREW_X, sy * (GUSSET_IN + GUSSET_T / 2), COMB_Z + COMB_T / 2)))
    return body


def housing_comb_locations():
    """Placement(s) of the housing comb in tower coords (comb modelled with its bottom at z = 0)."""
    return [cq.Location(cq.Vector(0, 0, COMB_Z))]


def housing_comb():
    """v2: a 6 mm plate spanning the cap gussets just under the cap, with one hole per housing cut
    by the housing path itself (+0.4 mm), so it clips all 13 housings exactly where they run, plus
    the two gusset screws. Thread the housings through before fitting the wrist-end ferrules."""
    import housing_routes as HR
    yw = 2 * (GUSSET_IN - 0.4)
    body = rbox(COMB_X[1] - COMB_X[0], yw, COMB_T, 3.0, center=(False, True, False)).translate((COMB_X[0], 0, 0))
    for r in HR.layout():
        pts = [(p[0], p[1], p[2] - COMB_Z) for p in HR.housing_points(r)]
        pts = [p for p in pts if -12.0 < p[2] < COMB_T + 12.0]
        body = body.cut(tube(pts, P.HOUSING_OD + 0.4, ext=(1.0, 1.0)))
        # clearance for the barrel adjuster (+ sleeve) over its +-ADJ_TRAVEL screw travel (spread reaches the comb)
        L_adj = HR.ADJ_L + (HR.SLEEVE_L if r["sleeved"] else 0.0) + 2 * HR.ADJ_TRAVEL + 1.0
        p0 = [r["nut_end"][i] - r["d"][i] * (HR.ADJ_TRAVEL + 0.5) - (COMB_Z if i == 2 else 0.0) for i in range(3)]
        body = body.cut(cq.Workplane("XY").add(cq.Solid.makeCylinder(
            (HR.SLEEVE_D if r["sleeved"] else HR.ADJ_D) / 2 + 0.7, L_adj, cq.Vector(*p0), cq.Vector(*r["d"]))))
        # v2.2: tension-tool corridor (tool slides along the housing onto the barrel / sleeve)
        q0, dq, Lq, Rq = HR.tool_corridor(r)
        q0 = [q0[i] - (COMB_Z if i == 2 else 0.0) for i in range(3)]
        body = body.cut(cq.Workplane("XY").add(cq.Solid.makeCylinder(Rq + 0.5, Lq, cq.Vector(*q0), cq.Vector(*dq))))
    for sy in (-1, 1):
        body = body.cut(cyl(P.M3_TAP, 9.0, "Y", (COMB_SCREW_X, sy * (yw / 2 - 4.5 + 0.01), COMB_T / 2)))
    for x, y in PALM_BOLTS:            # bolt-head + tilted ball-end key access to the cap-palm bolts
        dy = math.copysign(math.tan(math.radians(PALM_KEY_TILT)) * (TH - PALM_BOLT_HEAD_Z - COMB_Z) + 0.5, y)
        body = body.cut(cyl(PALM_BOLT_ACCESS_D, COMB_T + 2, "Z", (x, y, COMB_T / 2)))
        body = body.cut(cyl(PALM_BOLT_ACCESS_D, COMB_T + 2, "Z", (x, y + dy, COMB_T / 2)))
        body = body.cut(cq.Workplane("XY").box(PALM_BOLT_ACCESS_D, abs(dy), COMB_T + 2, centered=(True, False, True))
                        .translate((x, min(y, y + dy), COMB_T / 2)))
    return body


# ----------------------------------------------------------------------------- stand
BX, BY, BZ = P.BASE_DEPTH, P.BASE_WIDTH, P.BASE_H
WALL, FLOOR = 3.0, 3.0
TOWER_OFFSET_X = -5.0      # tower front plate at base x = -5


def stand_tray():
    body = rbox(BX, BY, BZ, 8.0, center=(True, True, False))
    body = body.cut(rbox(BX - 2 * WALL, BY - 2 * WALL, BZ, 6.0, center=(True, True, False)).translate((0, 0, FLOOR)))
    # lid screw bosses
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * (BX / 2 - 9), sy * (BY / 2 - 9)
            body = body.union(cyl(9.0, BZ - FLOOR, "Z", (x, y, FLOOR + (BZ - FLOOR) / 2)))
            body = body.cut(cyl(P.M3_INSERT_D, P.M3_INSERT_L + 1, "Z", (x, y, BZ - (P.M3_INSERT_L + 1) / 2 + 0.01)))
    # battery bay along the back wall: rails + strap slots
    bl, bw, bh = P.BATTERY_DIMS
    bx_c = -BX / 2 + WALL + bw / 2 + 6
    for dy in (-1, 1):
        body = body.union(cq.Workplane("XY").box(bw + 6, 3.0, 8.0, centered=(True, True, False))
                          .translate((bx_c, dy * (bl / 2 + 2.5), FLOOR)))
    for dy in (-40, 40):
        body = body.cut(cq.Workplane("XY").box(bw + 10, 22.0, FLOOR + 2, centered=(True, True, False)).translate((bx_c, dy, -1))
                        .cut(cq.Workplane("XY").box(bw + 4, 22.0, FLOOR + 4, centered=(True, True, False)).translate((bx_c, dy, -1))))
    # controller standoffs (Waveshare Servo Driver with ESP32: 58 x 23 mm M2.5 holes), USB-C toward the front wall
    cx, cy = BX / 2 - WALL - 40.0, 55.0
    for dx in (-29, 29):
        for dy in (-11.5, 11.5):
            body = body.union(cyl(6.0, 6.0, "Z", (cx + dx, cy + dy, FLOOR + 3)).cut(cyl(2.2, 7, "Z", (cx + dx, cy + dy, FLOOR + 3.5))))
    # power/bus perfboard (70 x 50, holes 64 x 44 M3)
    px, py = BX / 2 - WALL - 45.0, -50.0
    for dx in (-22, 22):
        for dy in (-32, 32):
            body = body.union(cyl(7.0, 6.0, "Z", (px + dx, py + dy, FLOOR + 3)).cut(cyl(P.M3_TAP, 7, "Z", (px + dx, py + dy, FLOOR + 3.5))))
    # front panel: rocker switch, wall-power jack, START button, USB-C slot
    fx = BX / 2 - WALL / 2
    body = body.cut(cq.Workplane("XY").box(WALL + 2, 30.5, 22.5, centered=True).translate((fx, -70, BZ / 2)))   # ON-OFF-ON rocker
    body = body.cut(cyl(12.2, WALL + 2, "X", (fx, -35, BZ / 2)))        # 5.5x2.5 panel jack
    body = body.cut(cyl(12.2, WALL + 2, "X", (fx, 0, BZ / 2)))          # START (momentary) button
    body = body.cut(cq.Workplane("XY").box(WALL + 2, 13.0, 8.0, centered=True).translate((fx, cy, FLOOR + 6 + 4)))  # USB-C
    # rubber feet recesses and ballast pocket marking
    for sx in (-1, 1):
        for sy in (-1, 1):
            body = body.cut(cyl(12.5, 1.0, "Z", (sx * (BX / 2 - 16), sy * (BY / 2 - 16), 0.5 - 0.01)))
    # vents
    for i in range(6):
        body = body.cut(cq.Workplane("XY").box(WALL + 2, 3.0, 18.0, centered=True).translate((-fx, -50 + 20 * i, BZ / 2)))
    return body


def stand_lid():
    t = 4.0
    body = rbox(BX, BY, t, 8.0, center=(True, True, False))
    for sx in (-1, 1):
        for sy in (-1, 1):
            body = body.cut(cyl(P.M3_CLEAR, t + 2, "Z", (sx * (BX / 2 - 9), sy * (BY / 2 - 9), t / 2)))
    # tower footprint: bolts into plate bottom-edge inserts, socket ribs, cable pass
    for y in (-INSERT_Y, INSERT_Y):
        for x in (INSERT_X_FRONT, INSERT_X_REAR):
            body = body.cut(cyl(P.M3_CLEAR, t + 2, "Z", (TOWER_OFFSET_X + x, y, t / 2)))
    x_r, x_f = TOWER_OFFSET_X + X_REAR_BACK, TOWER_OFFSET_X
    rib = (cq.Workplane("XY").box(x_f - x_r + 6, TW + 6, 6.0, centered=(False, True, False)).translate((x_r - 3, 0, t))
           .cut(cq.Workplane("XY").box(x_f - x_r + 0.4, TW + 0.4, 8.0, centered=(False, True, False)).translate((x_r - 0.2, 0, t))))
    body = body.union(rib)
    body = body.cut(rbox(24.0, 40.0, t + 2, 3.0, center=(True, True, False)).translate((TOWER_OFFSET_X - 20.0, 0, -1)))
    body = body.cut(rbox(20.0, 50.0, t + 2, 3.0, center=(True, True, False)).translate((TOWER_OFFSET_X + 25.0, 0, -1)))   # housings/FSR loop
    # v2.2: FSR wires come down the back of the rear plate -> slot behind the tower (outside the socket rib)
    body = body.cut(rbox(6.0, 8.0, t + 2, 2.0, center=(True, True, False)).translate((x_r - 8.0, HP.FSR_Y, -1)))
    return body


SEAT_FLOOR = 1.3  # spring contact to ferrule contact
SLEEVE_LIP = 1.6


def spring_ferrule_seat():
    """Sliding seat for Kit A 6 mm OD / 5 mm ID spring, local spring contact at z=0.

    A 4.6 mm pilot guides the spring. The 6.1 mm flange supports a 4.9 mm
    ferrule, which otherwise falls through the spring. Bare tendon passes centrally.
    """
    body = cyl(6.1, 2.0, "Z", (0, 0, 1.0))
    body = body.union(cyl(4.6, 1.6, "Z", (0, 0, -0.7)))
    body = body.cut(cyl(P.HOUSING_FERRULE_OD + 0.2, 0.8, "Z", (0, 0, SEAT_FLOOR + 0.4)))
    return body.cut(cyl(2.2, 5.0, "Z"))


def extensor_spring_sleeve():
    """Sits on the barrel adjuster of every extensor (and thumb-adduct) tendon. v2.2: its bottom cup (ID 8.3,
    6 ribs to 7.7) is pressed over the top 6 mm of the knurled barrel, so turning the sleeve (tension_tool tab in
    the window) turns the adjuster. The Kit A spring sits on the inner lip and supports
    a sliding ferrule seat. Use the window to check installed length. Print upright."""
    import housing_routes as HR
    od, idd, L, cup = HR.SLEEVE_D, 6.4, HR.SLEEVE_L, HR.SLEEVE_CUP
    lip = SLEEVE_LIP
    body = cyl(od, L, "Z", (0, 0, L / 2))
    body = body.cut(cyl(8.3, cup + 0.01, "Z", (0, 0, cup / 2 - 0.005)))
    for k in range(6):                                                # grip ribs on the knurl
        a = 60.0 * k
        rib = cq.Workplane("XY").box(1.0, 0.35, cup, centered=(True, False, False)).translate((0, 3.85, 0))
        body = body.union(rib.rotate((0, 0, 0), (0, 0, 1), a))
    body = body.cut(cyl(idd, L - cup - lip + 0.02, "Z", (0, 0, cup + lip + (L - cup - lip) / 2 + 0.01)))
    body = body.cut(cyl(2.2, lip + 0.2, "Z", (0, 0, cup + lip / 2)))      # tendon passes the lip
    zw = cup + lip + 2.0
    # v2.3: window runs open through the top end so the tension_tool_sleeve tab slides into it from above
    body = body.cut(cq.Workplane("XY").box(3.0, 10, L - zw + 1.0, centered=(True, False, False)).translate((0, 0, zw)))
    for k in range(7):          # 0.4 mm graduation notches every 2 mm beside the window
        body = body.cut(cq.Workplane("XY").box(1.2, 10, 0.4, centered=(False, False, True)).translate((1.5, 0, zw + 2 * k)))
    return body


TOOL_HEX_BARREL, TOOL_HEX_SLEEVE = 11.0, 14.0      # spanner flats (AF); corners turned to the tool corridor


def _hex_round(af, dia, L):
    hx = cq.Workplane("XY").polygon(6, af / math.cos(math.pi / 6)).extrude(L)
    return hx.intersect(cyl(dia, L, "Z", (0, 0, L / 2)))


def _housing_exit():
    """Flare the last 6 mm so the housing can curve away from the socket axis."""
    return cq.Workplane().add(cq.Solid.makeCone(2.6, 3.3, 6.04, cq.Vector(0, 0, 11.98)))


def tension_tool():
    """v2.3 barrel-adjuster tensioning tool (unsleeved routes): 18 mm slotted socket (ID 8.3 with 6 ribs to 7.7,
    12 mm engagement on the knurled barrel), outside 11 mm AF flats (corners turned to 12.4) so it can be turned
    by a spanner or a fingertip. Slipped onto the housing through the 4.4 mm side slot. Parked permanently on
    spread, little_flex and thumb_flex (fitted before the comb). Print top end down."""
    L = 18.0
    body = _hex_round(TOOL_HEX_BARREL, 12.4, L)
    body = body.cut(cyl(8.3, 12.0 + 0.01, "Z", (0, 0, 6.0 - 0.005)))
    for k in range(6):
        rib = cq.Workplane("XY").box(1.0, 0.3, 11.0, centered=(True, False, False)).translate((0, 3.85, 0))
        body = body.union(rib.rotate((0, 0, 0), (0, 0, 1), 60.0 * k + 30.0))
    body = body.cut(_housing_exit())
    body = body.cut(cq.Workplane("XY").box(4.4, 10.0, L + 2, centered=(True, False, False)).translate((0, 0, -1)))
    return body


def tension_tool_sleeve():
    """v2.3 tensioning tool for the sleeved routes: 18 mm slotted socket (ID 11.4, 12 mm deep) whose internal
    2.6 mm tab (socket z 1..11, opposite the side slot) slides down into the spring-sleeve window, which is open
    through the sleeve top: at full insertion the tab overlaps the window by 10 mm. Outside 14 mm AF flats
    (corners turned to 14.8). Parked permanently on little_ext. Print top end down."""
    L = 18.0
    body = _hex_round(TOOL_HEX_SLEEVE, 14.8, L)
    body = body.cut(cyl(11.4, 12.0 + 0.01, "Z", (0, 0, 6.0 - 0.005)))
    tab = cq.Workplane("XY").box(2.6, 1.0, 10.0, centered=(True, False, False)).translate((0, 4.75, 1.0))
    body = body.union(tab.rotate((0, 0, 0), (0, 0, 1), 180.0))
    body = body.cut(_housing_exit())
    body = body.cut(cq.Workplane("XY").box(4.4, 10.0, L + 2, centered=(True, False, False)).translate((0, 0, -1)))
    return body
