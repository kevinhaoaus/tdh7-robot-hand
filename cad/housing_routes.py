"""
Tendon / housing routing on the forearm tower (tower coords: X forward, Y lateral, Z up).

v2 fix for the "housing runs into the next spool" bug. Each tendon now:
  1. leaves its spool groove tangentially straight up (as before) for a few mm,
  2. wraps a 623VV V-groove bearing (12 mm OD, groove radius ~5) carried in the servo's redirect
     block above the spool. The bearing's plane is vertical and turned (angle PSI) toward the
     tendon's own wrist pocket; it tips the tendon forward by THETA, out of the spool plane,
  3. runs through the block's 5.5 mm hole and captive M5 nut into the barrel adjuster (+ extensor spring sleeve),
     whose axis is that same tipped direction,
  4. the lined housing starts on top of the adjuster/sleeve, curves back to vertical (Hermite
     spline, centreline radius >= MIN_BEND_R) in the free space in front of the spools and enters
     its ferrule pocket in the wrist plate vertically through a guide hole in the forearm cap.
All routing geometry lives in ROUTES below; forearm_stand builds the blocks/cap/comb from it.
"""
import math
import cadquery as cq
import params as P
import hand_parts as HP
import forearm_stand as FS
from lib import tube

PULLEY_R = 5.0           # tendon centreline radius on a 623VV bearing (3 x 12 x 4, V-groove)
PULLEY_OD, PULLEY_W = 12.0, 4.0
ADJ_D, ADJ_L = 8.0, 20.0     # barrel of the M5 barrel adjuster
BARREL_INSERT = 4.0
WRIST_INSERT = 8.0           # nominal cut allowance, verify ferrules before crimping
# v2.2 extensor spring sleeve: its bottom cup (ID 8.3, ribbed) grips the top SLEEVE_CUP mm of the knurled
# barrel, so turning the sleeve turns the adjuster (tension_tool engages the sleeve window).
SLEEVE_D, SLEEVE_CUP = 11.0, 6.0
SLEEVE_L = 22.0 + SLEEVE_CUP           # stack end S stays adjuster end + 22
# tension-tool access corridor (short slotted sockets slipped onto the housing beyond the stack end and slid
# down onto it): radius (tool OD/2 + 0.3) / free length needed beyond the stack end (= tool length 18)
TOOL_L = 18.0
TOOL_R_BARREL, TOOL_R_SLEEVE, TOOL_EXTRA = 6.3, 7.5, TOOL_L
MIN_BEND_R = 25.0
SLOT_R, SLOT_GAP = 6.8, 0.6           # bearing slot radius / side gap (fill with M3 washers)
BLOCK_WALL = 2.5                      # radial wall around the bearing slot
AXLE_WALL = 3.0                       # v2.1: wall each side of the slot under the axle screw head / nut (was 2.0)
# v2.1 adjuster seat (review A): the 117 N housing load is taken by a steel M5 nut on the adjuster thread
# (held captive in a hex pocket, see NUT_POCKET_AF),
# bearing on the flat face of a boss that follows the adjuster axis. The M5 shank passes a 5.5 mm hole;
# the boss wall between the bearing slot and the face is SEAT_WALL (was: ~0.5 mm of PETG thread).
SEAT_WALL = 3.0
NUT5_R = 4.7                          # M5 nut footprint radius (8 AF, corners 4.62)
# Q -> nut face such that >= SEAT_WALL of plastic lies between the bearing slot and EVERY point of the nut
# footprint (worst point: the footprint edge on the bearing-centre side): 9.8 mm
SEAT_GAP = math.sqrt((SLOT_R + SEAT_WALL) ** 2 - (PULLEY_R - NUT5_R) ** 2)
WRENCH_D, WRENCH_L = 12.0, 12.0       # clearance around the nut collar (cut from the nut face outward, then
                                      # the collar is added back): nut drop-in corridor along the adjuster axis
# v2.1 captive nut (no spanner): the M5 nut sits in a hex pocket (AF 8.0 + 0.2) sunk in a collar on the boss
# face; pocket floor = the nut face (3.0 mm wall to the bearing slot behind it, full face support). The
# nut cannot turn; the knurled barrel adjuster is screwed through it by hand.
NUT5_AF = 8.0
NUT_POCKET_AF = NUT5_AF + 0.2
NUT_COLLAR_R = 5.9                    # collar outer radius (pocket corners 4.73 -> >= 1.15 mm wall)
ADJ_TRAVEL = 4.0                      # +- barrel-adjuster travel checked for clearance
SEAT_HOLE_D = 5.5
BOSS_R = 6.0                          # boss radius (M5 nut 8 AF, corners 4.6)
BOSS_FACE_R = 4.75                    # flat nut face radius after the rim taper (nut corners 4.62)
BOSS_TAPER_L = 4.5                    # rim taper length (r 6.0 -> 4.75)
NUT5_T, NUT5_D = 4.0, 9.4             # M5 nut thickness / corner diameter (+0.2)
CAP_GUIDE_D = P.HOUSING_OD + 1.2      # housing guide holes through the forearm cap
FINAL_STRAIGHT = 10.0                 # vertical housing run below the pocket (through the cap guide hole)

# servo -> [(entry, groove index, side)]; side +1: tendon leaves the spool at y = yc + R
FEED = {
    "index": [("index_flex", 0, +1), ("index_ext", 1, -1)],
    "middle": [("middle_flex", 0, -1), ("middle_ext", 1, +1)],
    "ring": [("ring_flex", 0, -1), ("ring_ext", 1, +1)],
    "little": [("little_flex", 0, +1), ("little_ext", 1, -1)],
    "thumb_flex": [("thumb_flex", 0, -1), ("thumb_ext", 1, +1)],
    "thumb_abd": [("thumb_adduct", 0, -1), ("thumb_abduct", 1, +1)],
    "spread": [("spread", 0, +1)],
}
SLEEVED = {"index_ext", "middle_ext", "ring_ext", "little_ext", "thumb_ext", "thumb_adduct"}

# v2.2 values (optimiser incl. spool sweeps, collars, axle corridors, tool corridors, palm-key lines).
# Values found with the clearance optimiser (scratch tool, 0.8 mm target margin, bend radius sampled
# at n=200) for the v2 servo order and the v2.1 palm (thumb flexion pair entering at y = 44).
# per entry: psi (deg, bearing plane direction in XY from +X), a (bearing centre above the horn
# axis), theta (deg, forward tip of the adjuster from vertical), k0/k1 (Hermite tangent scales)
ROUTES = {
    "index_flex": (9.005, 19.642, 41.868, 2.600, 1.595),
    "index_ext": (30.353, 26.175, 78.176, 1.804, 0.803),
    "middle_flex": (-17.936, 20.131, 42.046, 1.664, 1.332),
    "middle_ext": (-12.949, 19.300, 37.954, 1.283, 0.986),
    "ring_flex": (-23.897, 23.360, 46.837, 0.834, 1.136),
    "ring_ext": (-5.930, 19.300, 49.082, 2.461, 1.088),
    "little_flex": (-20.286, 19.300, 18.024, 1.384, 1.094),
    "little_ext": (16.293, 20.115, 27.281, 0.921, 1.377),
    "thumb_flex": (31.530, 20.784, 35.881, 0.932, 0.830),
    "thumb_ext": (66.913, 18.371, 23.023, 1.534, 1.539),
    "thumb_adduct": (3.644, 18.022, 41.794, 1.686, 0.929),
    "thumb_abduct": (83.982, 18.450, 37.900, 1.646, 1.094),
    "spread": (-61.511, 16.512, 30.299, 0.718, 1.300),
}


# ----------------------------------------------------------------------------- small vector helpers
def _add(a, b, s=1.0):
    return tuple(a[i] + s * b[i] for i in range(3))


def _sub(a, b):
    return tuple(a[i] - b[i] for i in range(3))


def _len(a):
    return math.sqrt(sum(c * c for c in a))


def _unit(a):
    m = _len(a)
    return tuple(c / m for c in a)


def pocket(entry):
    """Tower point where the housing ends: wrist-plate bottom face, under the ferrule pocket."""
    y, z = HP.ENTRIES[entry]
    return (FS.WRIST_X - z, y, FS.TH + 6.0)


def entries():
    return [e for lst in FEED.values() for e, _, _ in lst]


def servo_of(entry):
    for s, lst in FEED.items():
        for e, g, side in lst:
            if e == entry:
                return s, g, side
    raise KeyError(entry)


def layout(routes=None):
    """Full geometric description of every tendon route (list of dicts, ordered as FEED)."""
    routes = routes or ROUTES
    srv = {n: (y, zc) for n, y, zc in FS.SERVOS}
    out = []
    for s, lst in FEED.items():
        yc, zc = srv[s]
        h = FS.horn_z(zc)
        R = FS.SPOOL_R[s]
        for e, g, side in lst:
            psi, a, th, k0, k1 = routes[e]
            ps, t = math.radians(psi), math.radians(th)
            u = (math.cos(ps), math.sin(ps), 0.0)
            axis = (-math.sin(ps), math.cos(ps), 0.0)
            x_g, y_t = FS.GROOVE_X[g], yc + side * R
            tan_pt = (x_g, y_t, h)                     # spool tangent point
            contact = (x_g, y_t, h + a)
            C = _add(contact, u, PULLEY_R)
            Q = (x_g + PULLEY_R * (1 - math.cos(t)) * u[0], y_t + PULLEY_R * (1 - math.cos(t)) * u[1],
                 h + a + PULLEY_R * math.sin(t))
            d = (math.sin(t) * u[0], math.sin(t) * u[1], math.cos(t))
            seat = _add(Q, d, SEAT_GAP)                # boss face = M5 nut seat
            nut_end = _add(seat, d, NUT5_T)
            adj_end = _add(nut_end, d, ADJ_L)
            sleeved = e in SLEEVED
            sleeve0 = _add(adj_end, d, -SLEEVE_CUP)
            S = _add(sleeve0, d, SLEEVE_L) if sleeved else adj_end
            E = pocket(e)
            out.append(dict(entry=e, servo=s, groove=g, side=side, h=h, yc=yc, R=R, u=u, axis=axis, psi=psi,
                            theta=th, tan_pt=tan_pt, contact=contact, C=C, Q=Q, d=d, seat=seat, nut_end=nut_end,
                            adj_end=adj_end, sleeve0=sleeve0, S=S, E=E, sleeved=sleeved, k0=k0, k1=k1))
    return out


def cage_box(r):
    """Axis-aligned cage around the bearing slot: 2.5 mm radial wall, AXLE_WALL + 1 mm each side along
    the axle (head-side wall AXLE_WALL, far tapped wall AXLE_WALL + 1). Sits above the
    spool flange, fused to the plate face (x = 0)."""
    C, ax, u = r["C"], r["axis"], r["u"]
    rr = SLOT_R + BLOCK_WALL
    hw = PULLEY_W / 2 + SLOT_GAP + AXLE_WALL + 1.0
    pts = []
    for k in range(24):
        a = 2 * math.pi * k / 24
        for s in (-1, 1):
            pts.append(tuple(C[i] + rr * (math.cos(a) * u[i] + math.sin(a) * (0, 0, 1)[i]) + s * hw * ax[i] for i in range(3)))
    lo = [min(p[i] for p in pts) for i in range(3)]
    hi = [max(p[i] for p in pts) for i in range(3)]
    lo[2] = max(lo[2], r["h"] + r["R"] + P.SPOOL_FLANGE + 0.7)
    lo[0] = 0.0
    # stay 0.5 mm clear of the other servo column's spools (their flanges reach |y| = YC - 12.5)
    lim = FS.YC - FS.SPOOL_R["index"] - P.SPOOL_FLANGE - 0.5
    if r["yc"] > 0:
        lo[1] = max(lo[1], -lim)
    else:
        hi[1] = min(hi[1], lim)
    return lo, hi


def nut_frame(r):
    """Plane at the nut face, normal along the adjuster axis, x axis fixed so hex flats are reproducible."""
    d = cq.Vector(*r["d"])
    ref = cq.Vector(0, 0, 1) if abs(d.z) < 0.95 else cq.Vector(1, 0, 0)
    xd = d.cross(ref).normalized()
    return cq.Plane(origin=cq.Vector(*r["seat"]), xDir=xd, normal=d)


def nut_hex(r, af, length, start=0.0):
    """Hex prism (across-flats af) on the adjuster axis from seat + start*d, length along d."""
    pl = nut_frame(r)
    w = cq.Workplane(pl).workplane(offset=start).polygon(6, af / math.cos(math.pi / 6)).extrude(length)
    return w.val()


def boss_segment(r):
    """Seat boss: cylinder BOSS_R along the adjuster axis d from inside the cage to the nut face."""
    p0 = _add(r["Q"], r["d"], -2.0)
    return p0, r["d"], SEAT_GAP + 2.0, BOSS_R


def block_box(r):
    """AABB of the whole redirect block (cage + seat boss); used by the clearance models."""
    lo, hi = cage_box(r)
    p0, d, L, R = boss_segment(r)
    p1 = _add(p0, d, L)
    for i in range(3):
        ext = R * math.sqrt(max(0.0, 1 - d[i] ** 2))
        lo[i] = min(lo[i], p0[i] - ext, p1[i] - ext)
        hi[i] = max(hi[i], p0[i] + ext, p1[i] + ext)
    lo[0] = max(lo[0], 0.0)
    return lo, hi


# ----------------------------------------------------------------------------- bearing axles
# Each 623VV runs on an M3x12 socket-head screw cut ONLY through its own block: head in a counterbore on
# one side (seat AXLE_SEAT_T from the slot centre, 3 mm wall), shank through the bearing, threaded into a
# 2.5 mm tap hole in the 4 mm far wall of the cage (thread-forming into PETG, ~3.8 mm engagement; the
# axle load is shear on both walls, the thread only locates the screw). v2.1: no nut / nut-trap channel -
# the downward nut-trap channels of neighbouring axles were what clashed. The tap hole stops 0.4 past the tip.
# Head side and counterbore length per tendon were chosen by boolean wall
# tests (>= 0.8 mm to every other cut / tendon path, scratch tool axle_select.py); re-run after
# changing ROUTES.
AXLE_BORE_D = P.M3_CLEAR
AXLE_CB_D = 6.4                       # M3 SHCS head 5.5
AXLE_SEAT_T = PULLEY_W / 2 + SLOT_GAP + AXLE_WALL   # head seat from the slot centre plane (3 mm wall)
AXLE_TAP_D = P.M3_TAP
AXLE_FAR_T = PULLEY_W / 2 + SLOT_GAP + AXLE_WALL + 1.0   # outer face of the tapped far wall (= cage half-width)
AXLE_SCREW_L = 12
# v2.2: axles whose button of a socket head would stick out of the cage into a spool slide-on sweep use an
# M3x12 countersunk screw (DIN 7991) sunk flush in the cage face instead
AXLE_CSK = {"index_ext"}
CSK_D, CSK_H = 6.0, 1.7


def axle_head_t(e):
    """distance from the slot centre plane to where the screw head's outer face / insertion corridor starts."""
    return AXLE_SEAT_T + 1.0 if e in AXLE_CSK else AXLE_SEAT_T
# entry: (head side along +axis (+1) or -axis (-1), screw length under head, counterbore length past the seat)
AXLES = {
    "index_flex": (1, 12, 3.5),
    "index_ext": (-1, 12, 6.5),
    "middle_flex": (-1, 12, 5.25),
    "middle_ext": (1, 12, 2.0),
    "ring_flex": (-1, 12, 6.25),
    "ring_ext": (1, 12, 1.25),
    "little_flex": (1, 12, 3.0),
    "little_ext": (-1, 12, 4.75),
    "thumb_flex": (-1, 12, 9.0),
    "thumb_ext": (1, 12, 16.75),
    "thumb_adduct": (-1, 12, 2.75),
    "thumb_abduct": (1, 12, 12.0),
    "spread": (1, 12, 9.25),
}


def axle_cut_solids(r, spec=None):
    """[(solid, role)] for one bearing axle: role in bore (clearance, head side + slot) / tap / cb."""
    V = cq.Vector
    s, L_scr, cb_len = spec or AXLES[r["entry"]]
    C, ax = V(*r["C"]), V(*r["axis"])
    h = ax * s                                     # toward the head
    t_tip = L_scr - AXLE_SEAT_T                    # screw tip beyond the slot centre, far side
    t_slot = PULLEY_W / 2 + SLOT_GAP
    if r["entry"] in AXLE_CSK and spec is None:
        tf = axle_head_t(r["entry"])
        return [(cq.Solid.makeCylinder(AXLE_BORE_D / 2, tf + t_slot + 0.2, C + h * tf, -h), "bore"),
                (cq.Solid.makeCylinder(AXLE_TAP_D / 2, L_scr - tf + 0.4, C, -h), "tap"),
                (cq.Solid.makeCone(AXLE_BORE_D / 2, CSK_D / 2 + 0.2, CSK_H + 0.4, C + h * (tf - CSK_H - 0.2), h), "cb"),
                (cq.Solid.makeCylinder(CSK_D / 2 + 0.2, cb_len, C + h * (tf + 0.2), h), "cb")]
    return [(cq.Solid.makeCylinder(AXLE_BORE_D / 2, AXLE_SEAT_T + t_slot + 0.2, C + h * AXLE_SEAT_T, -h), "bore"),
            (cq.Solid.makeCylinder(AXLE_TAP_D / 2, t_tip + 0.4, C, -h), "tap"),
            (cq.Solid.makeCylinder(AXLE_CB_D / 2, cb_len, C + h * AXLE_SEAT_T, h), "cb")]


def axle_screws():
    """BOM: [(entry, 'M3 x L SHCS', fixing)]."""
    return [(e, f"M3x{v[1]} SHCS", "thread-formed into 2.5 mm hole") for e, v in AXLES.items()]


def _hermite(p0, t0, p1, t1, k0, k1, n):
    dist = _len(_sub(p1, p0))
    pts = []
    for j in range(n + 1):
        s = j / n
        h00, h10, h01, h11 = 2*s**3 - 3*s**2 + 1, s**3 - 2*s**2 + s, -2*s**3 + 3*s**2, s**3 - s**2
        pts.append(tuple(h00*p0[i] + h10*k0*dist*t0[i] + h01*p1[i] + h11*k1*dist*t1[i] for i in range(3)))
    return pts


def housing_points(r, n=40):
    """Housing centreline: Hermite from the adjuster/sleeve top (tangent d) to the start of the
    final vertical run, then straight up into the pocket."""
    E = r["E"]
    E1 = (E[0], E[1], E[2] - FINAL_STRAIGHT)
    pts = _hermite(r["S"], r["d"], E1, (0, 0, 1), r["k0"], r["k1"], n)
    pts += [(E[0], E[1], E1[2] + FINAL_STRAIGHT * j / 4) for j in range(1, 5)]
    return pts


def tendon_points(r, n_arc=8):
    """Bare tendon: spool tangent -> bearing contact -> wrap -> adjuster seat."""
    pts = [r["tan_pt"], r["contact"]]
    C, u = r["C"], r["u"]
    t = math.radians(r["theta"])
    for j in range(1, n_arc + 1):
        f = t * j / n_arc
        pts.append((C[0] - PULLEY_R * math.cos(f) * u[0], C[1] - PULLEY_R * math.cos(f) * u[1],
                    C[2] + PULLEY_R * math.sin(f)))
    pts.append(r["seat"])
    return pts


def housing_paths(routes=None):
    return [(r["entry"], housing_points(r)) for r in layout(routes)]


def min_bend_radius(points):
    """Smallest circumradius over consecutive point triples of a polyline (inf if straight)."""
    best = float("inf")
    for a, b, c in zip(points[:-2], points[1:-1], points[2:]):
        ab, bc, ca = _len(_sub(b, a)), _len(_sub(c, b)), _len(_sub(a, c))
        cr = _sub(b, a), _sub(c, a)
        cross = (cr[0][1]*cr[1][2] - cr[0][2]*cr[1][1], cr[0][2]*cr[1][0] - cr[0][0]*cr[1][2],
                 cr[0][0]*cr[1][1] - cr[0][1]*cr[1][0])
        area2 = _len(cross)
        if area2 < 1e-9:
            continue
        best = min(best, ab * bc * ca / (2 * area2))
    return best


# ----------------------------------------------------------------------------- solids
def _cyl(p0, d, length, dia):
    return cq.Solid.makeCylinder(dia / 2, length, cq.Vector(*p0), cq.Vector(*d))


def housings(routes=None):
    # The first sampled chord is tilted from the ferrule axis. Use the analytic
    # tangent so the swept end face sits squarely on its ferrule.
    return [(f"housing_{r['entry']}", tube(housing_points(r), P.HOUSING_OD, ext=(0, 0),
                                          start_tangent=r["d"]).val())
            for r in layout(routes)]


def tendon_spans(routes=None):
    out = []
    for r in layout(routes):
        p = tendon_points(r)
        # straight rise, the wrap + run to the seat as one smooth sweep
        out.append((f"tendon_{r['entry']}_rise", _cyl(p[0], (0, 0, 1), p[1][2] - p[0][2], 0.8)))
        out.append((f"tendon_{r['entry']}_wrap", tube(p[1:], 0.8, ext=(0, 0)).val()))
    return out


def axle_screw_solids(routes=None):
    """M3 SHCS axle per bearing as simple solids: head in its counterbore + shank (thread minor radius)."""
    out = []
    for r in layout(routes):
        s_, Ls, _cbl = AXLES[r["entry"]]
        C, ax = cq.Vector(*r["C"]), cq.Vector(*r["axis"])
        h = ax * s_
        if r["entry"] in AXLE_CSK:
            tf = axle_head_t(r["entry"])
            out.append((f"screw_{r['entry']}", cq.Solid.makeCone(1.5, CSK_D / 2, CSK_H, C + h * (tf - CSK_H), h)
                        .fuse(cq.Solid.makeCylinder(1.2, Ls - CSK_H, C + h * (tf - CSK_H), -h)).clean()))
            continue
        out.append((f"screw_{r['entry']}", cq.Solid.makeCylinder(2.75, 3.0, C + h * AXLE_SEAT_T, h)
                    .fuse(cq.Solid.makeCylinder(1.2, Ls, C + h * AXLE_SEAT_T, -h)).clean()))
    return out


def pulleys(routes=None):
    """623VV bearings: 12 mm OD, 4 mm wide, 3 mm axle bore.

    A solid disc falsely overlaps its own screw in section/interference views.
    """
    out = []
    for r in layout(routes):
        start = _add(r["C"], r["axis"], -PULLEY_W / 2)
        outer = _cyl(start, r["axis"], PULLEY_W, PULLEY_OD)
        bore = _cyl(_add(start, r["axis"], -0.1), r["axis"], PULLEY_W + 0.2, 3.0)
        out.append((f"bearing_{r['entry']}", outer.cut(bore)))
    return out


def _annulus(origin, direction, length, od, bore):
    return _cyl(origin, direction, length, od).cut(
        _cyl(_add(origin, direction, -0.1), direction, length + 0.2, bore))


def lower_insert(r):
    """Housing allowance to the ferrule contact plane at nominal preload."""
    if not r["sleeved"]:
        return BARREL_INSERT
    installed = P.KIT_SERIES.free_length - P.EXT_SPRING_PRECOMP
    return SLEEVE_L - SLEEVE_CUP - FS.SLEEVE_LIP - installed - FS.SEAT_FLOOR


def adjusters(routes=None):
    """Purchased envelopes include only the seated portions of the ferrules."""
    out = []
    for r in layout(routes):
        d = r["d"]
        nut = nut_hex(r, NUT5_AF, NUT5_T).cut(_cyl(_add(r["seat"], d, -0.1), d, NUT5_T + 0.2, 5.0))
        out.append((f"nut5_{r['entry']}", nut))
        barrel = _annulus(r["nut_end"], d, ADJ_L, ADJ_D, 2.2)
        barrel = barrel.cut(_cyl(_add(r["adj_end"], d, -BARREL_INSERT), d,
                                 BARREL_INSERT + 0.1, P.HOUSING_FERRULE_OD + 0.2))
        out.append((f"adjuster_{r['entry']}", barrel))
        depth = lower_insert(r)
        out.append((f"lower_ferrule_{r['entry']}", _annulus(_add(r["S"], d, -depth), d,
                    depth, P.HOUSING_FERRULE_OD, 2.2)))
        out.append((f"wrist_ferrule_{r['entry']}", _annulus(r["E"], (0, 0, 1),
                    WRIST_INSERT, P.HOUSING_FERRULE_OD, 2.2)))
        if r["sleeved"]:
            out.append((f"sleeve_{r['entry']}", along_axis(FS.extensor_spring_sleeve().val(), r["sleeve0"], r["d"])))
            spring = P.KIT_SERIES
            length = spring.free_length - P.EXT_SPRING_PRECOMP
            floor = SLEEVE_CUP + FS.SLEEVE_LIP
            seat_z = floor + length
            out.append((f"series_spring_{r['entry']}", _annulus(_add(r["sleeve0"], d, floor),
                        d, length, spring.od, spring.od - 2 * spring.wire)))
            out.append((f"spring_seat_{r['entry']}", along_axis(FS.spring_ferrule_seat().val(),
                        _add(r["sleeve0"], r["d"], seat_z), r["d"])))
    return out


def along_axis(shape, origin, direction):
    """Place local +Z along direction using the same rotation as the parked tools."""
    z, d = cq.Vector(0, 0, 1), cq.Vector(*direction).normalized()
    axis = z.cross(d)
    if axis.Length > 1e-9:
        shape = shape.rotate(cq.Vector(0, 0, 0), axis, math.degrees(math.acos(max(-1, min(1, z.dot(d))))))
    elif z.dot(d) < 0:
        shape = shape.rotate(cq.Vector(0, 0, 0), cq.Vector(1, 0, 0), 180)
    return shape.translate(cq.Vector(*origin))


def tool_corridor(r):
    """(start, d, length, radius) of the tension_tool access corridor along the adjuster axis: over the barrel
    (unsleeved) or over the sleeve window (sleeved), plus TOOL_EXTRA beyond the stack end."""
    if r["sleeved"]:
        p0 = _add(r["sleeve0"], r["d"], 9.0)
        return p0, r["d"], _len(_sub(r["S"], p0)) + TOOL_EXTRA, TOOL_R_SLEEVE
    p0 = _add(r["nut_end"], r["d"], 2.0)
    return p0, r["d"], ADJ_L - 2.0 + TOOL_EXTRA, TOOL_R_BARREL


# ----------------------------------------------------------------------------- keep-out envelopes (v2.2)
KEEP = 0.6          # margin by which every functional envelope is grown before it carves printed support


def keepouts(routes=None, margin=KEEP):
    """Solids that printed material added for printability (chins) must never fill: every moving element
    (housing, tendon, bearing, nut, adjuster / sleeve over +-ADJ_TRAVEL), assembly corridors (axle-screw
    insertion, nut drop-in, tension tool), spool slide-on sweeps and the cap-to-palm bolt access columns."""
    V = cq.Vector
    m = margin
    out = []
    for r in layout(routes):
        d = r["d"]
        out.append(tube(housing_points(r), P.HOUSING_OD + 2 * m, ext=(0, 0)).val())
        p = tendon_points(r)
        out.append(_cyl(p[0], (0, 0, 1), p[1][2] - p[0][2], 0.8 + 2 * m))
        out.append(tube(p[1:], 0.8 + 2 * m, ext=(0, 0)).val())
        out.append(_cyl(_add(r["C"], r["axis"], -PULLEY_W / 2 - m), r["axis"], PULLEY_W + 2 * m, PULLEY_OD + 2 * m))
        out.append(_cyl(_add(r["nut_end"], d, -ADJ_TRAVEL - m), d, ADJ_L + 2 * ADJ_TRAVEL + 2 * m, ADJ_D + 2 * m))
        if r["sleeved"]:
            out.append(_cyl(_add(r["sleeve0"], d, -ADJ_TRAVEL - m), d, SLEEVE_L + 2 * ADJ_TRAVEL + 2 * m, SLEEVE_D + 2 * m))
        out.append(nut_hex(r, NUT5_AF + 2 * m, 25.0, 0.3))                       # nut drop-in corridor
        p0, dd, Lt, Rt = tool_corridor(r)
        out.append(_cyl(p0, dd, Lt, 2 * (Rt + m)))
        s_, Ls, cbl = AXLES[r["entry"]]
        C, ax = V(*r["C"]), V(*r["axis"])
        h = ax * s_
        out.append(cq.Solid.makeCylinder(2.85 + m, 15.0 + cbl, C + h * axle_head_t(r["entry"]), h))   # head + insertion
    for n, y, zc in FS.SERVOS:
        out.append(cq.Solid.makeCylinder(FS.SPOOL_R[n] + P.SPOOL_FLANGE + 0.2 + m, 80.0 - FS.SPOOL_X0,
                                         V(FS.SPOOL_X0, y, FS.horn_z(zc)), V(1, 0, 0)))
    for bx, by in FS.PALM_BOLTS:
        out.append(cq.Solid.makeCylinder(2.9 + m, FS.PALM_BOLT_HEAD_Z, V(bx, by, FS.TH - FS.PALM_BOLT_HEAD_Z), V(0, 0, 1)))
        p0, dv = FS.palm_key_axis(bx, by)
        out.append(cq.Solid.makeCylinder(1.6 + m, FS.PALM_KEY_LEN, V(*p0), V(*dv)))
    return out


# ----------------------------------------------------------------------------- parked tension tools
# v2.3 (review round 2): where the comb leaves too little bare housing to slip a tool on later, or finger
# access to the barrel is poor, a tension tool is fitted before the comb and stays on the adjuster.
PARKED_TOOLS = {"spread": "barrel", "little_flex": "barrel", "thumb_flex": "barrel", "little_ext": "sleeve"}


def parked_tool_solids(travel=0.0):
    """[(name, solid)] of the parked tools, engaged 12 mm on the barrel (or over the sleeve top) and shifted
    by `travel` mm along the adjuster axis."""
    out = []
    for r in layout():
        kind = PARKED_TOOLS.get(r["entry"])
        if not kind:
            continue
        d = cq.Vector(*r["d"])
        top = cq.Vector(*(r["S"] if kind == "sleeve" else r["adj_end"]))
        base = top - d * 12.0 + d * travel
        sol = (FS.tension_tool_sleeve() if kind == "sleeve" else FS.tension_tool()).val()
        if kind == "sleeve":
            # Key is on local -Y, sleeve window is on +Y.
            sol = sol.rotate((0, 0, 0), (0, 0, 1), 180)
        out.append((f"tool_{r['entry']}", along_axis(sol, base.toTuple(), r["d"])))
    return out


def parked_tools():
    return parked_tool_solids(0.0)
