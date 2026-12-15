"""
Palm, cover, spread bar, wrist plate and thumb carrier.

Palm frame coordinates: X from the wrist face (x=0) toward the fingers, Y lateral (+Y = thumb /
radial side, right hand), Z dorsal. Palm z in [Z_BOT, Z_TOP], split plane Z_SPLIT between the
palmar frame and the dorsal cover. Finger centrelines (MCP) at Z_C.
"""
import math
import cadquery as cq
import params as P
import finger as F
from lib import cyl, tube, hermite, rbox, best_hermite

Z_BOT, Z_C, Z_SPLIT = -17.0, -3.5, 6.5
BAR_Z0 = Z_C + P.SPREAD_LEVER_Z0 + P.SPREAD_LEVER_T + 0.3    # spread-bar layer inside the cover
BAR_Z1 = BAR_Z0 + 2.7
ROOF_T = 4.5                          # cover roof over the bar: holds the blind top abduction pins
Z_TOP = BAR_Z1 + ROOF_T               # v2: 15.0 -> 17.2 (levers above the MCP idlers + a real roof)
ORDER = ["index", "middle", "ring", "little"]

# thumb geometry (palm coords)
TH_AXIS_Y, TH_AXIS_Z = 44.0, -4.0
TH_HUB_X0 = 20.0                      # palm x of hub-local x = 0
TH_HUB_A, TH_HUB_L = -4.5, 34.0       # hub spans hub-local x in [A, L]
TH_HUB_R = P.THUMB_ABD_PULLEY_R + 1.6
TH_SPIGOT_D, TH_SPIGOT_L = 9.4, 4.5   # hollow spigot at the proximal end (tendons pass through it)
TH_SPIGOT_BORE = 5.6
# drum grooves at the proximal end of the hub: the arm root's footprint covers hub-local x 1.7..41,
# and only here (and beyond x = 37) do the straight spans to the redirect pins clear the arm over
# 0-60 deg. Grooves are cut AFTER the arm is unioned on (v2.0 cut them first; the arm filled them).
TH_GROOVE_LOCAL = (TH_HUB_A + 1.8, TH_HUB_A + 6.0)     # adduct (top) / abduct (bottom)
TH_GROOVE_X = tuple(TH_HUB_X0 + g for g in TH_GROOVE_LOCAL)
TH_PIN_Y = 29.5                       # redirect pins: >= 2.5 mm wall to the carrier recess (was 0.5)
TH_EAR_T = 6.5                        # bearing ear thickness (x)
TH_ARM_ROOT = 13.0                    # hub-local x where the arm centreline meets the axis (v1: 18, which
                                      # put the arm's footprint on top of the distal bearing ear)
TH_ARM_L = 36.0                       # carrier arm length behind the thumb MCP pivot
TH_ARM_ANGLE = 50.0                   # arm direction from the abduction axis (deg)

# wrist entry layout (y, z) at x = 0, also the ferrule pockets in the wrist plate
ENTRIES = {}
for f, y in zip(ORDER, (14.0, 5.0, -4.0, -13.0)):
    # flexor tangent line rises toward the wrist, extensor falls -> flexor row on top (no crossing)
    ENTRIES[f + "_flex"] = (y, -1.0)
    ENTRIES[f + "_ext"] = (y, -10.0)
# thumb flexion pair enters ON the abduction axis line and runs straight to the hollow spigot
# (v2.0: tight S-bend from y = 28, and the pair crossed the axis 2 mm off-centre -> kink + coupling)
ENTRIES.update({"thumb_flex": (TH_AXIS_Y, TH_AXIS_Z + 3.0), "thumb_ext": (TH_AXIS_Y, TH_AXIS_Z - 3.0),
                "thumb_adduct": (21.0, 4.0), "thumb_abduct": (21.0, -12.0),
                "spread": (0.0, (BAR_Z0 + BAR_Z1) / 2)})


def finger_layout():
    """dict finger -> (y_centre, x_abduction_axis). Fingers packed from +Y (index) to -Y (little)."""
    widths = {f: P.finger_dims(f)["W"][0] for f in ORDER}
    total = sum(widths.values()) + P.FINGER_GAP * 3
    y = total / 2
    out = {}
    for f in ORDER:
        yc = y - widths[f] / 2
        out[f] = (yc, P.MCP_X - P.ABD_AXIS_SETBACK + P.MCP_X_OFFSETS[f])
        y = yc - widths[f] / 2 - P.FINGER_GAP
    return out


LAYOUT = finger_layout()


def trough_start():
    """proximal end of the knuckle trough: clears every yoke tail corner over the spread range."""
    return min(xa - math.hypot(P.YOKE_TAIL, P.finger_dims(f)["W"][0] / 2) - 1.0 for f, (yc, xa) in LAYOUT.items())


def bar_channel():
    """(x0, x1) of the spread-bar channel in the cover."""
    bx0 = trough_start() - 4.0 - P.SPREAD_STROKE - 9.0
    return bx0, max(xa for _, xa in LAYOUT.values()) + P.ROOF_BOSS_D / 2 + 0.3 + P.SPREAD_STROKE + 2.8


def lever_tip(f):
    yc, xa = LAYOUT[f]
    return xa, yc + P.SPREAD_LEVER_SIGN[f] * P.SPREAD_LEVER[f]


# ----------------------------------------------------------------------------- liner paths
FSR_Y = -28.0                         # FSR wire channel (in the cover, under the bar layer)


def liner_paths():
    """centreline points of every liner channel in the palm frame, by entry name (palm coords)."""
    out = {}
    # fingers: horizontal at both ends; they arrive at the trough face at the height where the
    # yoke liner crosses the abduction axis (v2.0 aimed them along the 50 deg idler tangent, and the
    # default Hermite scale made them overshoot out of the frame by up to 5.6 mm)
    zx = F.yoke_exit_z()
    x_end = trough_start() + 0.5
    for f, (yc, xa) in LAYOUT.items():
        for key in ("f", "e"):
            name = f + ("_flex" if key == "f" else "_ext")
            ey, ez = ENTRIES[name]
            out[name] = hermite((-1.0, ey, ez), (1, 0, 0), (x_end, yc, Z_C + zx[key]), (1, 0, 0), n=12)
    # thumb flexion pair: along the abduction axis to the spigot face
    x_sp = TH_HUB_X0 + TH_HUB_A - TH_EAR_T - 1.0 - 0.6     # stop step ends before the saddle void
    for key, dz in (("thumb_flex", 1.6), ("thumb_ext", -1.6)):
        ey, ez = ENTRIES[key]
        out[key] = hermite((-1.0, ey, ez), (1, 0, 0), (x_sp, TH_AXIS_Y, TH_AXIS_Z + dz), (1, 0, 0), n=12)
    for key, gx, zt_ in (("thumb_adduct", TH_GROOVE_X[0], TH_AXIS_Z + P.THUMB_ABD_PULLEY_R),
                         ("thumb_abduct", TH_GROOVE_X[1], TH_AXIS_Z - P.THUMB_ABD_PULLEY_R)):
        ey, ez = ENTRIES[key]
        xc = gx - 1.5 - P.TENDON_D / 2
        out[key] = best_hermite((-1.0, ey, ez), (1, 0, 0), (xc - 2.0, TH_PIN_Y - 1.5 - P.TENDON_D / 2, zt_), (1, 0, 0))
    return out


def _seg_dist(p, q, a, b):
    """minimum distance between 3D segments pq and ab."""
    import numpy as np
    p, q, a, b = (np.asarray(v, float) for v in (p, q, a, b))
    d1, d2, r = q - p, b - a, p - a
    A, E, Fv = d1 @ d1, d2 @ d2, d2 @ r
    C, Bv = d1 @ r, d1 @ d2
    den = A * E - Bv * Bv
    s = np.clip((Bv * Fv - C * E) / den, 0, 1) if den > 1e-12 else 0.0
    t = np.clip((Bv * s + Fv) / E, 0, 1)
    s = np.clip((Bv * t - C) / A, 0, 1)
    return float(np.linalg.norm((p + d1 * s) - (a + d2 * t)))


def _clear_of_paths(p, q, r_need):
    for pts in liner_paths().values():
        for a, b in zip(pts[:-1], pts[1:]):
            if _seg_dist(p, q, a, b) < r_need:
                return False
    return True


_SCREWS = None


def spring_z():
    """Spring axis; larger Kit A coils occupy local reliefs above/below the thin bar."""
    return BAR_Z0 + (P.SPREAD_SPRING_OD - 0.9) / 2


def spring_clearance():
    """Continuous loading pocket + swept seat clearance, with fixed proximal spring seat."""
    start = plateau_x0()
    end = bar_channel()[0] + 0.3 + P.SPREAD_STROKE + 1.2
    out = None
    for y in (-P.SPREAD_SPRING_Y, P.SPREAD_SPRING_Y):
        tool = cyl(P.SPREAD_SPRING_SEAT_D + 0.4, end - start,
                   "X", ((end + start) / 2, y, spring_z()))
        # Open downward to the split face so the spring/slider can be installed.
        tool = tool.union(cq.Workplane().box(end-start, P.SPREAD_SPRING_SEAT_D+0.4,
                          spring_z()-Z_SPLIT, centered=(False, True, False))
                          .translate((start, y, Z_SPLIT)))
        out = tool if out is None else out.union(tool)
    return out


def bar_clamp_x():
    """x of the spread-bar M2 tendon clamp at the rest position."""
    return bar_channel()[0] + 0.3 + P.SPREAD_STROKE + 4.0


def cover_screws():
    """M3 cover screws, 3 rows x 2: placed automatically as far outboard as possible while keeping
    >= 0.6 mm wall to every liner channel, the FSR channel, the return springs and the thumb mount.
    (v1 hard-coded them; two sat on tendon channels and two went through the sliding spread bar.)"""
    global _SCREWS
    if _SCREWS is not None:
        return _SCREWS
    r_ins = P.M3_INSERT_D / 2 + 0.3 + P.LINER_CHANNEL_D / 2 + 0.6
    bx0, _ = bar_channel()
    env = thumb_envelope().val()
    out = []
    for x in (10.0, (10.0 + bx0 - 12) / 2, trough_start() - 5.0):
        for sgn in (-1, 1):
            for y in [sgn * (P.PALM_W / 2 - 5.0 - k) for k in range(0, 40)]:
                if not _clear_of_paths((x, y, Z_SPLIT - P.M3_INSERT_L - 0.5), (x, y, Z_SPLIT), r_ins):
                    continue
                if bx0 < x < bar_channel()[1] and abs(y) > (P.PALM_W / 2 - P.PALM_WALL - 0.5) - P.SCREW_COLUMN_D / 2 - 2.0:
                    continue
                if abs(y - FSR_Y) < 3.0 + P.M3_CLEAR / 2 + 1.0:
                    continue
                if any(abs(y - ys) < P.SPREAD_SPRING_OD / 2 + P.M3_CLEAR / 2 + 1.5
                       for ys in (-P.SPREAD_SPRING_Y, P.SPREAD_SPRING_Y)) and bx0 - 15 < x < bx0 + 1:
                    continue
                if any(env.isInside(cq.Vector(x + dx, y + dy, z), 0.01) for dx in (-3.5, 0, 3.5)
                       for dy in (-3.5, 0, 3.5) for z in (Z_SPLIT - 5, Z_SPLIT, Z_TOP - 1)):
                    continue
                out.append((x, y))
                break
            else:
                raise RuntimeError(f"no clear cover-screw position at x = {x}")
    _SCREWS = out
    return out


# ----------------------------------------------------------------------------- swept clearances
_ENV_CACHE = {}


def thumb_envelope(clear=0.8, step=5.0):
    """Volume the thumb carrier arm (+ MCP fork) sweeps over the abduction range, inflated by
    `clear`, in palm coords. Carved out of the palm so the carrier can never hit it."""
    key = ("thumb", clear, step)
    if key in _ENV_CACHE:
        return _ENV_CACHE[key]
    W = P.scaled(P.THUMB_WIDTH)
    Hc = W * P.THICK_RATIO
    arm = F.side_profile(-TH_ARM_L, 0, Hc + 2 * clear, -W / 2 - clear, W / 2 + clear, round_a=False, round_b=True)
    arm = cq.Workplane().add(arm.val().moved(thumb_frame_loc()))
    hub = cyl(2 * (TH_HUB_R + clear), TH_HUB_L - TH_HUB_A, "X", ((TH_HUB_L + TH_HUB_A) / 2, 0, 0))
    one = arm.union(hub).val()
    rng = P.THUMB_ABD_RANGE_DEG if P.THUMB_ENABLE_ABDUCTION else 0
    angles = [rng * i / max(1, round(rng / step)) for i in range(int(max(1, round(rng / step))) + 1)]
    env = None
    for a in angles:
        s = one.rotate(cq.Vector(0, 0, 0), cq.Vector(1, 0, 0), -a)
        env = s if env is None else env.fuse(s)
    env = cq.Workplane().add(env.clean().translate(cq.Vector(TH_HUB_X0, TH_AXIS_Y, TH_AXIS_Z)))
    _ENV_CACHE[key] = env
    return env


def spread_angle_max(f):
    """largest yoke rotation (deg about +Z) of finger f over the spread stroke (0 = adducted rest)."""
    if f not in P.SPREAD_LEVER or (f == "middle" and P.MIDDLE_FINGER_FIXED):
        return 0.0
    return P.SPREAD_LEVER_SIGN[f] * math.degrees(math.asin(P.SPREAD_STROKE / P.SPREAD_LEVER[f]))


def finger_root_envelope(f, clear=0.6, step=10.0):
    """Volume the proximal phalanx (+ its pad) and the MCP idler sweep over the MCP flexion range
    and the spread range, inflated by `clear`, in palm coords."""
    key = ("finger", f, clear, step)
    if key in _ENV_CACHE:
        return _ENV_CACHE[key]
    d = P.finger_dims(f)
    W, H, L = d["W"][0], d["H"][0], d["L"][0]
    link = F.side_profile(0, L, H + 2 * clear, -W / 2 - clear, W / 2 + clear)
    xs, xe = H / 2 + 1.0 + P.PAD_JOINT_CLEAR, L - d["H"][1] / 2 - P.PAD_JOINT_CLEAR
    pad = F.box(xs - clear, xe + clear, -W / 2, W / 2, -H / 2 - 2.0 - clear, 0)
    one = link.union(pad).val()
    idler = cyl(2 * (F.idler_rim(P.R_MOMENT[0]) + clear), P.IDLER_W + 2 * clear, "Y").val()
    n = int(round(P.FINGER_RANGE_DEG[0] / step))
    flex = None
    for i in range(n + 1):
        s = one.rotate(cq.Vector(0, 0, 0), cq.Vector(0, 1, 0), P.FINGER_RANGE_DEG[0] * i / n)
        flex = s if flex is None else flex.fuse(s)
    flex = flex.fuse(idler).clean().translate(cq.Vector(P.ABD_AXIS_SETBACK, 0, 0))
    phi = spread_angle_max(f)
    env = None
    for k in range(3 if phi else 1):
        s = flex.rotate(cq.Vector(0, 0, 0), cq.Vector(0, 0, 1), phi * k / 2)
        env = s if env is None else env.fuse(s)
    yc, xa = LAYOUT[f]
    env = cq.Workplane().add(env.clean().translate(cq.Vector(xa, yc, Z_C)))
    _ENV_CACHE[key] = env
    return env


def carve_moving_parts(body):
    """Cut every swept clearance volume (finger roots, thumb carrier) from a palm part."""
    for f in ORDER:
        body = body.cut(finger_root_envelope(f))
    return body.cut(thumb_envelope())


# ----------------------------------------------------------------------------- palm frame
def palm_frame():
    L, W = P.PALM_LEN, P.PALM_W
    body = rbox(L, W, Z_SPLIT - Z_BOT, 6.0, center=(False, True, False)).translate((0, 0, Z_BOT))
    x_tr = trough_start()
    # knuckle trough for the four yokes (open front and top)
    body = body.cut(cq.Workplane("XY").box(L - x_tr + 5, W - 2 * P.PALM_WALL, Z_SPLIT - (Z_C - 9.9) + 1, centered=(False, True, False))
                    .translate((x_tr, 0, Z_C - 9.9)))
    for f, (yc, xa) in LAYOUT.items():
        H = P.finger_dims(f)["H"][0]
        zb = Z_C - H / 2
        body = body.cut(cyl(P.PIN_HOLE_PRESS, 20, "Z", (xa, yc, zb - 10 + 0.01)))       # abduction pin, bottom
        if f not in F.SPREAD_ANGLES_MAX:               # fixed finger: lock pin (off the tendon plane)
            lx, ly, _ = F.lock_pin_xy(f)
            body = body.cut(cyl(P.PIN_HOLE_PRESS, 20, "Z", (xa + P.ABD_AXIS_SETBACK + lx, yc + ly, zb - 10)))
        # spacer pad so every yoke sits at Z_C regardless of its height
        pad_h = zb - (Z_C - 9.9)
        if pad_h > 0.05:
            body = body.union(cyl(10.0, pad_h, "Z", (xa, yc, Z_C - 9.9 + pad_h / 2)).cut(cyl(P.PIN_HOLE_PRESS, 20, "Z", (xa, yc, zb))))
    # liner channels wrist -> yoke abduction axis (aimed along the yoke tangent line) and to the thumb
    # each ends in a 1.4 mm bare-tendon step: the liner (pushed in from the wrist face) stops there
    # instead of walking out into the trough / spigot / drum slot with the tendon's drag
    for name, pts in liner_paths().items():
        pe, pq = cq.Vector(*pts[-1]), cq.Vector(*pts[-2])
        u = (pe - pq).normalized()
        trimmed = [p for p in pts[:-1] if (cq.Vector(*p) - pe).Length > 2.0] + [tuple(pe - u * 1.5)]
        body = body.cut(tube(trimmed, P.LINER_CHANNEL_D, ext=(0.8, 0.0)))
        body = body.cut(cq.Workplane().add(cq.Solid.makeCylinder(P.BARE_CHANNEL_D / 2, 2.4, pe - u * 1.8, u)))
    # thumb mount: recess for the carrier hub, proximal ear (spigot bore), distal ear (pin)
    ear_y0, ear_y1 = 33.5, TH_AXIS_Y + TH_HUB_R + 3.0
    zb, zt = Z_BOT, Z_SPLIT
    hx0, hx1 = TH_HUB_X0 + TH_HUB_A, TH_HUB_X0 + TH_HUB_L          # hub ends, palm x
    ears = cq.Workplane("XY").box(hx1 - hx0 + 2 * TH_EAR_T, ear_y1 - ear_y0, zt - zb, centered=(False, False, False)) \
        .translate((hx0 - TH_EAR_T, ear_y0, zb))
    body = body.union(ears)
    body = body.cut(cq.Workplane("XY").box(hx1 - hx0 + 0.8, 40, 40, centered=(False, False, True))
                    .translate((hx0 - 0.4, ear_y0, TH_AXIS_Z)))
    # proximal ear: open-topped U saddle for the spigot so the carrier drops in from above (a closed
    # bore + 0.8 mm axial play made it impossible to install); the cover's tongue closes it
    sd = TH_SPIGOT_D + 0.6
    body = body.cut(cyl(sd, TH_EAR_T + 2, "X", (hx0 - TH_EAR_T / 2, TH_AXIS_Y, TH_AXIS_Z)))
    body = body.cut(cq.Workplane("XY").box(TH_EAR_T + 2, sd, Z_SPLIT - TH_AXIS_Z + 1, centered=(True, True, False))
                    .translate((hx0 - TH_EAR_T / 2, TH_AXIS_Y, TH_AXIS_Z)))
    # distal ear: pressed pin, inserted from the distal face after the carrier is in
    body = body.cut(cyl(P.PIN_HOLE_PRESS, TH_EAR_T + 2.0, "X", (hx1 + TH_EAR_T / 2 + 0.5, TH_AXIS_Y, TH_AXIS_Z)))
    # abduction drum tendons: channel to the redirect pins, slots across to the drum
    for key, gx, zt_ in (("thumb_adduct", TH_GROOVE_X[0], TH_AXIS_Z + P.THUMB_ABD_PULLEY_R),
                         ("thumb_abduct", TH_GROOVE_X[1], TH_AXIS_Z - P.THUMB_ABD_PULLEY_R)):
        ey, ez = ENTRIES[key]
        xc = gx - 1.5 - P.TENDON_D / 2
        if zt_ > TH_AXIS_Z:      # adduct pin: pressed down from the split face to 3 mm below its tendon
            z0, z1 = zt_ - 3.0, Z_SPLIT + 0.01
        else:                    # abduct pin: pressed up from the palmar face to 3 mm above its tendon
            z0, z1 = Z_BOT - 0.01, zt_ + 3.0
        body = body.cut(cyl(P.PIN_HOLE_PRESS, z1 - z0, "Z", (xc, TH_PIN_Y, (z0 + z1) / 2)))
        body = body.cut(cq.Workplane("XY").box(7.0, 8.0, 2.4, centered=(True, False, True)).translate((xc + 1.0, TH_PIN_Y - 3.5, zt_)))
    # wrist bolts (M3 heat-set inserts in the x=0 face) and cover screws
    for y in (-34, 34):
        for z in (-13.0, 2.5):
            body = body.cut(cyl(P.M3_INSERT_D, P.M3_INSERT_L + 1, "X", (P.M3_INSERT_L / 2 - 0.01, y, z)))
    for (x, y) in cover_screws():
        zt_ins = plateau_top() if bar_channel()[0] < x < trough_start() else Z_SPLIT
        body = body.cut(cyl(P.M3_INSERT_D, P.M3_INSERT_L + 1, "Z", (x, y, zt_ins - (P.M3_INSERT_L + 1) / 2 + 0.01)))
    # plateau above the split plane between the bar channel start and the trough: the spread bar
    # slides on it, and the FSR wires run in a groove under it. (Before, the cover had a closed
    # 13 mm tunnel here that the bar could not be slid into past the cover bosses.)
    bx0 = bar_channel()[0]
    x_tr = trough_start()
    xp0 = plateau_x0()
    plat = cq.Workplane("XY").box(x_tr - xp0, W - 2 * P.PALM_WALL - 0.4, plateau_top() - Z_SPLIT + 0.01,
                                  centered=(False, True, False)).translate((xp0, 0, Z_SPLIT - 0.01))
    plat = plat.cut(cq.Workplane("XY").box(x_tr - xp0 + 2, 6.0, 2.4, centered=(False, True, False))
                    .translate((xp0 - 1, FSR_Y, Z_SPLIT - 0.02)))
    # Only cylindrical relief in the floor; preserve support beneath the spring.
    for y in (-P.SPREAD_SPRING_Y, P.SPREAD_SPRING_Y):
        end = bx0 + 0.3 + P.SPREAD_STROKE + 1.2
        plat = plat.cut(cyl(P.SPREAD_SPRING_SEAT_D + 0.4, end - xp0, "X",
                            ((end + xp0) / 2, y, spring_z())))
    body = body.union(plat)
    for (x, y) in cover_screws():
        if bx0 < x < x_tr:
            body = body.cut(cyl(P.M3_INSERT_D, P.M3_INSERT_L + 1, "Z", (x, y, plateau_top() - (P.M3_INSERT_L + 1) / 2 + 0.01)))
    return carve_moving_parts(body)


def plateau_top():
    return BAR_Z0 - 0.3


def plateau_x0():
    """start of the frame plateau / cover opening: far enough back to hold the return springs, which
    drop in with the bar (closed spring tunnels made the bar impossible to install)."""
    rest_x = bar_channel()[0] + 0.3 + P.SPREAD_STROKE
    return rest_x - (P.SPREAD_SPRING_FREE_L - P.SPREAD_SPRING_PRECOMP)


# ----------------------------------------------------------------------------- palm cover
def palm_cover():
    L, W = P.PALM_LEN, P.PALM_W
    body = rbox(L, W, Z_TOP - Z_SPLIT, 6.0, center=(False, True, False)).translate((0, 0, Z_SPLIT))
    try:
        body = body.faces(">Z").edges().fillet(3.0)
    except Exception:
        pass
    # opening below the bar layer starts at the bar channel, not at the trough, so the bar and its
    # springs drop in from below; between bx0 and the trough the frame's plateau is the floor
    x_open = plateau_x0()
    body = body.cut(cq.Workplane("XY").box(L - x_open + 5, W - 2 * P.PALM_WALL, BAR_Z0 - Z_SPLIT + 0.01, centered=(False, True, False))
                    .translate((x_open, 0, Z_SPLIT - 0.005)))
    # spread bar channel (bar slides along X)
    bx0, bx1 = bar_channel()
    # distal end wall = hard stop at the adducted rest position (v1 left the channel open, so the
    # return springs could push the bar - and the fingers - past neutral into each other)
    body = body.cut(cq.Workplane("XY").box(bx1 - bx0, W - 2 * P.PALM_WALL, BAR_Z1 - BAR_Z0 + 0.3, centered=(False, True, False))
                    .translate((bx0, 0, BAR_Z0 - 0.01)))
    body = body.cut(spring_clearance())
    # bosses through the bar layer: each top abduction pin is pressed 5+ mm into the cover and is
    # supported down to 0.3 mm above its lever / yoke boss (v2.0: 2.7 mm press, 3.3 mm free span),
    # and the boss underside captures the yoke axially. The bar has matching slots.
    for f, (yc, xa) in LAYOUT.items():
        zb0 = BAR_Z0 + 0.1                      # 0.4 mm above the yoke/lever boss top (BAR_Z0 - 0.3)
        body = body.union(cyl(P.ROOF_BOSS_D, BAR_Z1 + 0.5 - zb0, "Z", (xa, yc, (BAR_Z1 + 0.5 + zb0) / 2)))
        z0, z1 = zb0 - 0.5, Z_TOP - 1.5
        body = body.cut(cyl(P.PIN_HOLE_PRESS, z1 - z0, "Z", (xa, yc, (z0 + z1) / 2)))
    # columns for the cover screws that pass through the bar, so tightening clamps cover to frame
    # instead of squeezing a thin skin onto the sliding bar
    for (x, y) in cover_screws():
        if bx0 < x < bx1:
            zc0 = plateau_top() if x < trough_start() else Z_SPLIT
            body = body.union(cyl(P.SCREW_COLUMN_D, BAR_Z1 + 0.5 - zc0, "Z", (x, y, (BAR_Z1 + 0.5 + zc0) / 2)))
    # access hole over the bar's M2 tendon clamp (at the rest position)
    x_clamp = bar_clamp_x()
    body = body.cut(cq.Workplane("XY").box(4.5 + P.SPREAD_STROKE + 2.0, 4.5, Z_TOP - BAR_Z1 + 1, centered=True)
                    .translate((x_clamp - P.SPREAD_STROKE / 2 + 1.0, 0, (Z_TOP + BAR_Z1) / 2)).edges("|Z").fillet(2.24))
    # tongue that closes the thumb spigot saddle in the frame's proximal ear
    hx0 = TH_HUB_X0 + TH_HUB_A
    sd = TH_SPIGOT_D + 0.6
    z_lo = TH_AXIS_Z + TH_SPIGOT_D / 2 + 0.3
    body = body.union(cq.Workplane("XY").box(TH_EAR_T - 0.4, sd - 0.4, Z_SPLIT - z_lo + 0.01, centered=(True, True, False))
                      .translate((hx0 - TH_EAR_T / 2 - 0.2, TH_AXIS_Y, z_lo)))
    # FSR wiring channel (5 pairs), under the bar layer, from the trough to the wrist
    # (v1 ran it in the frame across the little-finger flexor channel)
    body = body.cut(cq.Workplane("XY").box(plateau_x0() + 1.5, 6.0, 3.0, centered=(False, True, False))
                    .translate((-0.5, FSR_Y, Z_SPLIT - 0.01)))
    # spread tendon channel along y = 0 to the wrist
    ey, ez = ENTRIES["spread"]
    # (v1 stopped this 6 mm short of the bar channel - the tendon had no path to the bar)
    x_ls = plateau_x0() - 1.5                       # liner stops here (1.4 mm step), bare tendon on
    body = body.cut(cyl(P.LINER_CHANNEL_D, x_ls + 1.0, "X", ((x_ls + 1.0) / 2 - 1.0, ey, ez)))
    body = body.cut(cyl(P.BARE_CHANNEL_D, bx0 - x_ls + 1.0, "X", ((bx0 + x_ls) / 2, ey, ez)))
    # wrist bolts
    for y in (-34, 34):
        body = body.cut(cyl(P.M3_INSERT_D, P.M3_INSERT_L + 1, "X", (P.M3_INSERT_L / 2 - 0.01, y, 11.5)))
    # cover screws (counterbored)
    for (x, y) in cover_screws():
        body = body.cut(cyl(P.M3_CLEAR, 20, "Z", (x, y, Z_SPLIT + 5)))
        body = body.cut(cyl(6.0, 4.0, "Z", (x, y, Z_TOP - 1.0)))
    return carve_moving_parts(body)


def spread_bar():
    """3 mm bar sliding along X under the cover. Lever pins (2 mm) ride in Y-slots."""
    bx0, bx1 = bar_channel()
    x1 = bx1                              # rest = adducted: springs hold the bar against the distal wall
    x0 = bx0 + 0.3 + P.SPREAD_STROKE      # tendon pull moves it proximal by SPREAD_STROKE (= full spread)
    W = P.PALM_W - 2 * P.PALM_WALL - 1.0
    t = BAR_Z1 - BAR_Z0 - 0.3
    bar = cq.Workplane("XY").box(x1 - x0, W, t, centered=(False, True, False)).translate((x0, 0, BAR_Z0))
    zc = BAR_Z0 + t / 2
    for f in ("index", "ring", "little"):
        xt, yt = lever_tip(f)
        bar = bar.cut(cq.Workplane("XY").box(2.3, 3.4, 10, centered=True).translate((xt, yt, zc)))
    rb = P.ROOF_BOSS_D / 2 + 0.3
    for f, (yc, xa) in LAYOUT.items():          # slots around the cover's pin bosses (bar moves -X)
        bar = bar.cut(cq.Workplane("XY").box(2 * rb + P.SPREAD_STROKE + 0.3, 2 * rb, 10, centered=True)
                      .translate((xa + P.SPREAD_STROKE / 2 - 0.15, yc, zc)).edges("|Z").fillet(rb - 0.01))
    # spring guide pins (in the bar plane) and tendon anchor (M2 screw clamp) at the proximal edge
    for y in (-P.SPREAD_SPRING_Y, P.SPREAD_SPRING_Y):
        # Full annular seat carries the coil above/below the thin slider layer.
        bar = bar.union(cyl(P.SPREAD_SPRING_SEAT_D, 0.8, "X", (x0 + 0.4, y, spring_z())))
        bar = bar.union(cyl(P.SPREAD_SPRING_OD - 0.9, P.SPREAD_STROKE, "X", (x0 - P.SPREAD_STROKE / 2 + 0.25, y, spring_z())))
    # tendon runs along a 1.6 mm cross-hole; an M2x3 set screw from the top (blind hole, so the
    # screw tip cannot poke out of the bar's underside and drag on the cover) pinches it
    zt = BAR_Z0 + t
    depth = t / 2 + 1.0
    bar = bar.cut(cyl(P.M2_TAP, depth, "Z", (bar_clamp_x(), 0, zt - depth / 2 + 0.01)))
    bar = bar.cut(cyl(1.6, bar_clamp_x() - x0 + 5.0, "X", ((bar_clamp_x() + x0) / 2 + 0.5, 0, zc)))
    bar = bar.cut(cq.Workplane("XY").box(2.0, 2.8, zt - (zc - 0.8) + 0.5, centered=(False, True, False))
                  .translate((bar_clamp_x() + 1.6, 0, zc - 0.8)))
    # slots for cover screws that pass through the bar (screw moves +X relative to the bar when pulled)
    for (x, y) in cover_screws():
        if bx0 < x < bx1:
            r = P.SCREW_COLUMN_D / 2 + 0.3
            bar = bar.cut(cq.Workplane("XY").box(2 * r + P.SPREAD_STROKE + 0.3, 2 * r, 10, centered=True)
                          .translate((x + P.SPREAD_STROKE / 2 - 0.15, y, zc)).edges("|Z").fillet(r - 0.01))
    # clear the thumb carrier's swept envelope at every bar position (the bar moves -X when pulled,
    # so the envelope moves +X relative to it)
    env = thumb_envelope()
    for k in range(3):
        bar = bar.cut(env.translate((P.SPREAD_STROKE * k / 2, 0, 0)))
    return bar


# ----------------------------------------------------------------------------- wrist plate
WRIST_T = P.WRIST_H
WRIST_W = P.PALM_W                    # v2: 80 -> palm width (the thumb flexion pair enters at y = 44)


def wrist_plate():
    """Sits between the forearm cap and the palm (palm coords x in [-WRIST_T, 0]).
    Housing ferrules seat in pockets on the bottom face; bare tendon continues into the palm liners."""
    body = rbox(WRIST_T, WRIST_W, Z_TOP - Z_BOT, 4.0, center=(False, True, False)).translate((-WRIST_T, 0, Z_BOT))
    for name, (y, z) in ENTRIES.items():
        body = body.cut(cyl(P.HOUSING_FERRULE_OD + 0.2, 9.0, "X", (-WRIST_T + 4.5 - 0.01, y, z)))
        body = body.cut(cyl(P.BARE_CHANNEL_D + 0.2, WRIST_T + 2, "X", (-WRIST_T / 2, y, z)))
        body = body.cut(cyl(P.LINER_CHANNEL_D, 3.0, "X", (-1.5 + 0.01, y, z)))     # liner starts here
    for y in (-34, 34):
        for z in (-13.0, 2.5, 11.5):
            body = body.cut(cyl(P.M3_CLEAR, WRIST_T + 2, "X", (-WRIST_T / 2, y, z)))
    # FSR cable pass
    body = body.cut(cq.Workplane("XY").box(WRIST_T + 2, 7.0, 4.0, centered=(True, True, False)).translate((-WRIST_T / 2, FSR_Y, Z_SPLIT - 0.5)))
    return body


# ----------------------------------------------------------------------------- thumb carrier
def _thumb_frame():
    a = math.radians(TH_ARM_ANGLE)
    X = (math.cos(a), math.sin(a), 0.0)
    n1 = (math.sin(a), -math.cos(a), 0.0)
    t = math.radians(P.THUMB_FLEX_PLANE_TILT)
    pal = (math.sin(t) * n1[0], math.sin(t) * n1[1], -math.cos(t))
    Z = (-pal[0], -pal[1], -pal[2])
    Y = (Z[1] * X[2] - Z[2] * X[1], Z[2] * X[0] - Z[0] * X[2], Z[0] * X[1] - Z[1] * X[0])
    origin = (TH_ARM_ROOT + TH_ARM_L * X[0], TH_ARM_L * X[1], 0.0)        # MCP pivot in carrier coords
    return origin, X, Y, Z


def thumb_frame_loc():
    o, X, Y, Z = _thumb_frame()
    return cq.Location(cq.Plane(origin=o, xDir=X, normal=Z))


def _to_carrier(p):
    o, X, Y, Z = _thumb_frame()
    x, y, z = p
    return tuple(o[i] + x * X[i] + y * Y[i] + z * Z[i] for i in range(3))


def _dir_to_carrier(d):
    o, X, Y, Z = _thumb_frame()
    x, y, z = d
    return tuple(x * X[i] + y * Y[i] + z * Z[i] for i in range(3))


def thumb_carrier():
    """Rotates about local X (abduction axis). Local origin = proximal end of hub on the axis.
    Carries the abduction drum (two grooves) and the thumb MCP fork (built in the thumb frame)."""
    R = TH_HUB_R
    A, Lh = TH_HUB_A, TH_HUB_L
    hub = cyl(2 * R, Lh - A, "X", ((Lh + A) / 2, 0, 0))
    hub = hub.union(cyl(TH_SPIGOT_D, TH_SPIGOT_L + 0.01, "X", (A - TH_SPIGOT_L / 2, 0, 0)))
    # distal pin stub
    hub = hub.cut(cyl(P.PIN_HOLE_FREE, 7.0, "X", (Lh - 3.5 + 0.01, 0, 0)))

    # MCP fork + arm in the thumb frame (same fork construction as every finger joint)
    W = P.scaled(P.THUMB_WIDTH)
    Hc = W * P.THICK_RATIO
    r, w0, rng = P.R_MOMENT_THUMB[0], P.WRAP_W0_THUMB_DEG[0], P.THUMB_RANGE_DEG[0]
    arm = F.side_profile(-TH_ARM_L, 0, Hc, -W / 2, W / 2, round_a=False, round_b=True)
    arm = F.fork_cut(arm, 0, W, Hc, Hc, r, rng)
    arm_s = arm.val().moved(thumb_frame_loc())
    body = hub.union(cq.Workplane().add(arm_s))
    # abduction drum grooves + M2 anchor screws, cut after the arm so nothing fills them
    for gx in TH_GROOVE_LOCAL:
        ring = (cq.Workplane("YZ").circle(R + 6).circle(P.THUMB_ABD_PULLEY_R - P.TENDON_D / 2).extrude(1.1)
                .translate((gx - 0.55, 0, 0)))
        body = body.cut(ring)
    # tendon anchors: a 1.2 mm bore from each groove floor out through the hub's proximal end face,
    # where a stopper knot sits in a counterbore (M2 anchor screw heads collided with the palm)
    # axial bore at r 6.8 (below the other groove's floor at 7.7), radial link up into its own groove
    r_b = 6.8
    r_g = P.THUMB_ABD_PULLEY_R - P.TENDON_D / 2
    for gx, s, ang in ((TH_GROOVE_LOCAL[0], -1, -35), (TH_GROOVE_LOCAL[1], 1, 35)):
        for tool in (cyl(1.2, gx - A + 0.6, "X", ((gx + A) / 2 - 0.3, 0, s * r_b)),            # axial
                     cyl(1.2, r_g + 0.6 - r_b + 0.6, "Z", (gx, 0, s * (r_b - 0.6 + r_g + 0.6) / 2)),  # radial
                     cyl(3.0, 2.0, "X", (A + 0.6, 0, s * r_b))):                                     # knot
            body = body.cut(tool.rotate((0, 0, 0), (1, 0, 0), ang))
    # hollow spigot: both flexion tendons cross the abduction axis inside one bore
    body = body.cut(cyl(TH_SPIGOT_BORE, TH_SPIGOT_L + 3.0, "X", (A - TH_SPIGOT_L / 2 + 1.0, 0, 0)))
    # flexor / extensor channels: from the spigot (z = +-1.6, either side of the axis) to the MCP guides
    gp = F.guide_points(r, w0)
    sp = F.standoff(r)
    for key, dz, yl in (("f", 1.6, -P.IDLER_GROOVE_Y), ("e", -1.6, P.IDLER_GROOVE_Y)):
        T, dv = gp["TG" + key], gp["dG" + key]
        E = (T[0] - sp * dv[0], yl, T[1] - sp * dv[1])
        Ec = _to_carrier(E)
        dc = _dir_to_carrier((dv[0], 0, dv[1]))
        pts = hermite((A - 1.0, 0.0, dz), (1, 0, 0), Ec, dc, n=14, scale=45.0)
        body = body.cut(tube(pts, P.LINER_CHANNEL_D))
        Tc = _to_carrier((T[0], yl, T[1]))
        u = [Ec[i] - Tc[i] for i in range(3)]
        n = math.sqrt(sum(c * c for c in u))
        body = body.cut(cq.Workplane().add(cq.Solid.makeCylinder(
            P.BARE_CHANNEL_D / 2, n + 1.5, cq.Vector(*[Tc[i] - u[i] / n for i in range(3)]), cq.Vector(*u).normalized())))
    return body


def palm_pad():
    """Flat bonding face at Z=0. Leave pivot pins and thumb redirects accessible."""
    x0, x1 = 6.0, min(x for _, x in LAYOUT.values()) - 4.0
    y0, y1 = -P.PALM_W / 2 + 6, TH_PIN_Y - 3.5
    pad = rbox(x1 - x0, y1 - y0, 3.0, 5.0, center=(False, True, False))
    pad = pad.translate((x0, (y0 + y1) / 2, 0)).faces(">Z").edges().fillet(1.2)
    # Shallow transverse grooves leave a continuous 2.3 mm TPU backing.
    x = x0 + 7
    while x <= x1 - 5:
        pad = pad.cut(cyl(2.4, y1 - y0 + 2, "Y", (x, (y0 + y1) / 2, 3.5)))
        x += 7
    return pad


def place_palm_pad(shape):
    """Turn the grooved face outward while retaining the asymmetric thumb margin."""
    bb = shape.BoundingBox()
    return shape.rotate((0, 0, 0), (0, 1, 0), 180).translate((bb.xmin + bb.xmax, 0, Z_BOT))
