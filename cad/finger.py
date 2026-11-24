"""
Finger parts for TDH-7.

Joint concept ("deep-U idler routing")
--------------------------------------
Every joint carries a free two-groove idler on the pivot pin. Flexor (groove at -Y) and extensor
(groove at +Y) both wrap it at the same pitch radius r. The flexor pre-wraps w0 = range+10 deg on the
palmar side, the extensor wraps over the dorsal side. Guide channels on both links are aligned with
the tangent lines, so the tendon never kinks at a guide: flexor length = const - r*theta, extensor =
const + r*theta for any theta -> the loop length on the dual-groove spool never changes.

Local frame of every link: origin at its proximal pivot, +X distal, +Z dorsal, pin along Y.

v2 construction rules (these are what made v1 produce invalid solids):
  * link bodies are 2D side profiles (true arcs) extruded along Y - never a box unioned with a
    cylinder of the same height (tangent faces);
  * sectors are true arcs, not 24-segment polylines (faceted chords left slivers against the
    round cuts);
  * liner channels keep >= 0.87 mm to the lug slots and MIN_WALL (0.8) to screw bores and spring
    pockets (check_clear raises otherwise). The one deliberate exception: where the flexor and
    extensor channels cross in side view they are 2 x IDLER_GROOVE_Y apart (0.35 mm web) - if it
    prints through, the two liners simply touch;
  * every liner channel ends on a bare-tendon bore that runs into the idler pocket (no blind ends).
"""
import math
import cadquery as cq
import params as P
from lib import cyl, polar, unit, add, sweep_channel, tube, GeometryError, best_hermite, min_bend_radius

GAP = P.JOINT_SIDE_GAP            # lug/idler/cheek side gap


def joint_stack(W=None):
    """Y layout of a joint: returns (idler_half, lug_inner, lug_outer, cheek_inner)."""
    ih = P.IDLER_W / 2
    li = ih + GAP
    lo = li + P.LUG_W
    ci = lo + GAP
    return ih, li, lo, ci


def idler_rim(r):
    return r + P.TENDON_D / 2 + P.IDLER_FLANGE


def guide_points(r, w0):
    """Tangent points and travel directions (distal-going) for a joint at the origin.
    Returns dict: TGf, dGf (arrival on parent), TAf, dAf (departure on child), same for e."""
    a = w0 / 2
    return dict(
        TGf=polar(r, -90 - a), dGf=unit(-a),
        TAf=polar(r, -90 + a), dAf=unit(a),
        TGe=polar(r, 90 + a), dGe=unit(a),
        TAe=polar(r, 90 - a), dAe=unit(-a),
    )


def standoff(r, clearance=None):
    """distance along the tangent from the tangent point to the liner end (clears the idler rim)."""
    ro = idler_rim(r) + P.LINER_OD / 2 + (0.35 if clearance is None else clearance)
    return math.sqrt(max(ro * ro - r * r, 1.0))


# ----------------------------------------------------------------------------- 2D primitives (XZ plane)
def _xz_extrude(wp2d, y0, y1):
    """extrude a closed XZ sketch to occupy y in [y0, y1]. (XZ workplane extrudes toward -Y.)"""
    return wp2d.extrude(y1 - y0).translate((0, y1, 0))


def pie(r_in, r_out, a0, a1, width):
    """Annular sector in the XZ plane (deg, CCW from +X toward +Z), symmetric in Y. True arcs."""
    if a1 < a0:
        a1 += 360
    am = (a0 + a1) / 2
    wp = cq.Workplane("XZ").moveTo(*polar(r_out, a0)).threePointArc(polar(r_out, am), polar(r_out, a1))
    if r_in <= 1e-6:
        wp = wp.lineTo(0, 0).close()
    else:
        wp = wp.lineTo(*polar(r_in, a1)).threePointArc(polar(r_in, am), polar(r_in, a0)).close()
    return _xz_extrude(wp, -width / 2, width / 2)


def side_profile(xa, xb, h, y0, y1, round_a=True, round_b=True):
    """Link side profile: x from xa to xb, height h (centred on z = 0), semicircular ends of
    radius h/2 centred ON xa / xb when round_*; extruded over y in [y0, y1]."""
    r = h / 2
    wp = cq.Workplane("XZ").moveTo(xa, -r).lineTo(xb, -r)
    wp = wp.threePointArc((xb + r, 0), (xb, r)) if round_b else wp.lineTo(xb, r)
    wp = wp.lineTo(xa, r)
    wp = wp.threePointArc((xa - r, 0), (xa, -r)) if round_a else wp.lineTo(xa, -r)
    return _xz_extrude(wp.close(), y0, y1)


def box(x0, x1, y0, y1, z0, z1):
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


# ----------------------------------------------------------------------------- idler
def joint_idler(r):
    """Free two-groove idler, pitch radius r for both grooves. Print flat."""
    ro = idler_rim(r)
    rg = r - P.TENDON_D / 2               # groove bottom
    w = P.IDLER_W
    body = cq.Workplane("XY").circle(ro).extrude(w).translate((0, 0, -w / 2))
    for s in (-1, 1):
        zc = s * P.IDLER_GROOVE_Y
        # V-ish groove: 1.0 wide at bottom opening to 1.7 (printable flat)
        ring = (cq.Workplane("XZ").polyline([(rg, zc - 0.5), (ro + 0.1, zc - 0.85), (ro + 0.1, zc + 0.85), (rg, zc + 0.5)])
                .close().revolve(360, (0, 0, 0), (0, 1, 0)))
        body = body.cut(ring)
    body = body.cut(cyl(P.PIN_HOLE_FREE, w + 2, "Z"))
    return body


# ----------------------------------------------------------------------------- shared joint features
def fork_cut(body, L, W, H, H_next, r_next, rng_next):
    """Cut the distal fork of a parent link whose distal pivot is at (L, 0, 0):
    lug slots for the child, the central idler pocket (keeping a guide web behind the idler),
    the palmar flexion-clearance sector, and the press-fit pin bore."""
    ih, li, lo, ci = joint_stack()
    # lug slots: the child's lugs swing in |y| in [ih, ci]. The lug is the full link profile out
    # to the child's body start (x0 = H/2 + 1), so clear its corner radius at every angle
    # (v1 cleared only H/2 + 0.6 -> lugs hit the parent at the end of the flexion range).
    r_slot = math.hypot(H_next / 2 + 1.0, H_next / 2) + 0.6
    for s in (-1, 1):
        y0, y1 = sorted((s * ih, s * ci))
        slot = side_profile(L, L + H, 2 * r_slot, y0, y1, round_a=True, round_b=False)
        body = body.cut(slot)
    # central pocket |y| < ih: everything except the guide web (angles 92..215) outside the idler
    ro_n = idler_rim(r_next)
    R1 = H_next / 2 + 3.0
    body = body.cut(pie(0, R1, 215, 92, 2 * ih).translate((L, 0, 0)))
    body = body.cut(cyl(2 * (ro_n + 0.4), 2 * ih, "Y", (L, 0, 0)))
    # palmar flexion clearance: the child's palmar corner sweeps this sector -> hard stop at range+2
    xc_child = H_next / 2 + 1.0
    corner_ang = -math.degrees(math.atan2(H_next / 2, xc_child))
    rho_c = math.hypot(xc_child, H_next / 2)
    a0 = corner_ang - rng_next - 2
    body = body.cut(pie(H / 2 + 0.2, rho_c + 1.5, a0, -60, W + 2).translate((L, 0, 0)))
    body = body.cut(cyl(P.PIN_HOLE_PRESS, W + 2, "Y", (L, 0, 0)))
    return body


def lug_end(body, H, W, r_here, x0):
    """Shape the proximal end of a child link (pivot at origin): two lugs at |y| in [li, lo],
    a guide bridge between them (angles -35..88, outside the idler), nothing outboard of the lugs."""
    ih, li, lo, ci = joint_stack()
    ro = idler_rim(r_here)
    for s in (-1, 1):                                  # outboard of the lugs: parent cheeks live here
        y0, y1 = sorted((s * lo, s * (W / 2 + 1)))
        body = body.cut(box(-H, x0, y0, y1, -H, H))
    # between the lugs: keep only the bridge sector out to x0 + 1
    keep = pie(0, x0 + 1.0, -35, 88, 2 * li + 2)
    centre = box(-H, x0, -li, li, -H, H).cut(keep)      # v1 stopped at x0 - 1: that strip hit the parent web at full flexion
    body = body.cut(centre)
    body = body.cut(cyl(2 * (ro + 0.4), 2 * li, "Y"))                # idler disc + side gaps
    body = body.cut(cyl(P.PIN_HOLE_FREE, W + 2, "Y"))
    return body


def check_clear(a, b_inflated, label, tol=0.005):
    """Raise if feature tool `a` (e.g. a liner channel) enters `b_inflated` - the other feature
    already grown by the wall it needs (e.g. a screw bore of diameter d + 2 * MIN_WALL).
    A boolean test on purpose: OCC's exact distance query on swept channels takes minutes and
    gigabytes."""
    v = a.intersect(b_inflated).val().Volume()
    if v > tol:
        raise GeometryError(f"{label}: wall thinner than required ({v:.3f} mm^3 inside the clearance zone)")


# ----------------------------------------------------------------------------- phalanx
def _channel(p_start, t_start, p_end, t_end, y, zlim=None):
    """liner channel in the XZ plane at lateral offset y (centreline kept within |z| <= zlim)."""
    ch = sweep_channel([p_start, p_end], tangents=(t_start, t_end), d=P.LINER_CHANNEL_D, zlim=zlim)
    return ch.translate((0, y, 0))


def _bare(T, S, y, dia=None):
    """bare-tendon slot from the idler tangent point T to the liner end S (XZ plane, offset y).
    The liner stops on the step from LINER_CHANNEL_D to this smaller bore. (Before this, a
    0.45-0.8 mm membrane was left here: every channel was blind toward its idler.)"""
    d = (S[0] - T[0], S[1] - T[1])
    n = math.hypot(*d)
    u = (d[0] / n, d[1] / n)
    a = (T[0] - u[0], T[1] - u[1])                  # start 1 mm inside the idler pocket
    return cq.Workplane().add(cq.Solid.makeCylinder((dia or P.BARE_CHANNEL_D) / 2, n + 1.5, cq.Vector(a[0], y, a[1]),
                                                    cq.Vector(u[0], 0, u[1])))


def link_spec(finger, seg, thumb=False):
    """Dimensions of one link and its distal neighbour."""
    if thumb:
        W0 = P.scaled(P.THUMB_WIDTH)
        Ws = [W0, W0 * 0.95]
        L = P.scaled(P.THUMB_LEN[seg])
        is_tip = seg == 1
        return dict(W=Ws[seg], H=Ws[seg] * P.THICK_RATIO, L=L, is_tip=is_tip,
                    r=P.R_MOMENT_THUMB[seg], w0=P.WRAP_W0_THUMB_DEG[seg],
                    r_next=None if is_tip else P.R_MOMENT_THUMB[seg + 1],
                    w0_next=None if is_tip else P.WRAP_W0_THUMB_DEG[seg + 1],
                    rng_next=None if is_tip else P.THUMB_RANGE_DEG[seg + 1],
                    H_next=None if is_tip else Ws[seg + 1] * P.THICK_RATIO,
                    spring_here=seg == 1, spring_next=seg == 0)
    d = P.finger_dims(finger)
    is_tip = seg == 2
    return dict(W=d["W"][seg], H=d["H"][seg], L=d["L"][seg], is_tip=is_tip,
                r=P.R_MOMENT[seg], w0=P.WRAP_W0_DEG[seg],
                r_next=None if is_tip else P.R_MOMENT[seg + 1],
                w0_next=None if is_tip else P.WRAP_W0_DEG[seg + 1],
                rng_next=None if is_tip else P.FINGER_RANGE_DEG[seg + 1],
                H_next=None if is_tip else d["H"][seg + 1],
                spring_here=seg > 0 and P.JOINT_SPRING_K[seg] > 0,
                spring_next=(not is_tip) and P.JOINT_SPRING_K[seg + 1] > 0)


def phalanx(finger, seg, dims=None, thumb=False):
    """Build one phalanx. seg 0 = proximal (has distal fork), 1 = middle, 2 = distal (tip).
    For the thumb pass thumb=True, seg 0/1 (0 has fork, 1 is tip)."""
    k = link_spec(finger, seg, thumb)
    W, H, L, is_tip = k["W"], k["H"], k["L"], k["is_tip"]
    ih, li, lo, ci = joint_stack()
    x0 = H / 2 + 1.0                       # full-width body starts here (clears the parent cheeks)
    x_end = L - H * 0.25 if is_tip else L  # tip: centre of the rounded fingertip

    # ---- body: one side profile, rounded on both pivots (or on the fingertip)
    body = side_profile(0, x_end, H, -W / 2, W / 2)
    if not is_tip:
        body = fork_cut(body, L, W, H, k["H_next"], k["r_next"], k["rng_next"])
    body = lug_end(body, H, W, k["r"], x0)

    # ---- tendon channels (flexor at -Y plane, extensor at +Y plane)
    gp = guide_points(k["r"], k["w0"])
    sp = standoff(k["r"])
    Sf = add(gp["TAf"], gp["dAf"], sp)
    Se = add(gp["TAe"], gp["dAe"], sp)
    yf, ye = -P.IDLER_GROOVE_Y, P.IDLER_GROOVE_Y
    # proximal end: liner-size bore into the idler pocket, so the PTFE liner can be pushed in from
    # here before the joint is pinned (with 1.4 mm bores at both ends no liner could be inserted);
    # it stops on the 1.4 mm step at the other end and gets a drop of CA
    if not is_tip:
        gn = guide_points(k["r_next"], k["w0_next"])
        sn = standoff(k["r_next"])
        Ef = add(add((L, 0), gn["TGf"]), gn["dGf"], -sn)
        Ee = add(add((L, 0), gn["TGe"]), gn["dGe"], -sn)
        zlim = H / 2 - P.LINER_CHANNEL_D / 2 - P.MIN_WALL
        for S_, tS, E_, tE, y_, T_ in ((Sf, gp["dAf"], Ef, gn["dGf"], yf, gp["TAf"]),
                                      (Se, gp["dAe"], Ee, gn["dGe"], ye, gp["TAe"])):
            pts2 = best_hermite(S_, tS, E_, tE, zlim=zlim)
            # liner where the bend allows it; otherwise an unlined bore (a 2x1 PTFE liner will not
            # push through the little middle phalanx's 3.6 mm-radius turn)
            dia = P.LINER_CHANNEL_D if min_bend_radius(pts2) >= P.LINER_MIN_BEND_R else P.UNLINED_CHANNEL_D
            body = body.cut(_bare(T_, S_, y_, dia))
            body = body.cut(tube([(x_, y_, z_) for x_, z_ in pts2], dia))
        body = body.cut(_bare(add((L, 0), gn["TGf"]), Ef, yf)).cut(_bare(add((L, 0), gn["TGe"]), Ee, ye))
    else:
        body = body.cut(_bare(gp["TAf"], Sf, yf, P.LINER_CHANNEL_D)).cut(_bare(gp["TAe"], Se, ye, P.LINER_CHANNEL_D))
        # tip: each tendon runs STRAIGHT on along its idler tangent and ends in a stopper-knot pocket
        # that opens on the -Y side face (flexor in the dorsal half, extensor in the palmar half).
        # Curving both up to a dorsal clamp screw needed < 2.6 mm bend radii on a 1.2 mm-radius channel:
        # the sweeps self-intersected and the boolean never finished.
        for S, dvec, y, zs in ((Sf, gp["dAf"], yf, 1.0), (Se, gp["dAe"], ye, -1.0)):
            if zs > 0:
                z_end = H / 2 - P.TIP_KNOT_SKIN - P.TIP_KNOT_POCKET[1] / 2
                t_end = (z_end - S[1]) / dvec[1]
            else:   # extensor: pocket must lie distal of the body start (else it opens under the parent's
                    # cheek) and keep >= 1.2 mm of backing over the FSR pocket
                t_end = (x0 + 1.0 + P.TIP_KNOT_POCKET[0] / 2 - S[0]) / dvec[0]
                z_min = -H / 2 + 0.9 + 1.2 + P.TIP_KNOT_POCKET[1] / 2
                if S[1] + t_end * dvec[1] < z_min:
                    raise GeometryError(f"{finger or 'thumb'} tip: extensor knot pocket would undercut the FSR")
            pe = add(S, dvec, t_end)
            if t_end > 3.0:                                  # liner as far as the pocket allows
                pl0 = add(S, dvec, -0.8)
                body = body.cut(cq.Workplane().add(cq.Solid.makeCylinder(
                    P.LINER_CHANNEL_D / 2, t_end - 1.6, cq.Vector(pl0[0], y, pl0[1]), cq.Vector(dvec[0], 0, dvec[1]))))
            body = body.cut(_bare(S, add(pe, dvec, 0.6), y))
            kx, kz = P.TIP_KNOT_POCKET
            body = body.cut(box(pe[0] - kx / 2, pe[0] + kx / 2, -W / 2 - 1.0, y + 1.2, pe[1] - kz / 2, pe[1] + kz / 2))
        # FSR pocket on the palmar pad (FSR 402: 18.3 mm disc, capped to the pad width) + tail slot
        xp = 0.60 * L
        d_fsr = min(19.0, W - 1.6)
        body = body.cut(cyl(d_fsr, 0.9, "Z", (xp, 0, -H / 2 + 0.45 - 0.01)))
        body = body.cut(box(x0 - 2, xp, -3.0, 3.0, -H / 2 - 0.01, -H / 2 + 0.9))
        # tail recess up the +Y side face to the dorsal wire groove (1 mm deep, no through-slot)
        body = body.cut(box(x0 + 1.0, x0 + 6.0, W / 2 - 1.0, W / 2 + 1.0, -H, H))

    # ---- dorsal FSR wire groove (1.6 wide, 1.4 deep) along the +Y side
    yw = W / 2 - 3.2
    body = body.cut(box(x0, x_end, yw - 0.8, yw + 0.8, H / 2 - 1.4, H))

    # ---- shaping spring: leash groove on the -Y lug rim + anchor hole; open dorsal pocket in parent
    yl = -(li + P.LUG_W / 2)
    if k["spring_here"]:
        lug_r = H / 2
        rs = min(lug_r - P.SPRING_DRUM_INSET, P.SPRING_DRUM_R)
        body = body.cut(pie(rs, lug_r + 0.5, 60, 210, 1.1).translate((0, yl, 0)))
        ax, az = polar(rs - 0.2, 75)
        body = body.cut(cyl(1.2, P.LUG_W + 1, "Y", (ax, yl, az)))
    if k["spring_next"]:
        rs_n = min(k["H_next"] / 2 - P.SPRING_DRUM_INSET, P.SPRING_DRUM_R)
        pocket_len = min(0.62 * L, L - x0 - 2)
        xp0 = L - pocket_len - 2
        # pocket keeps MIN_WALL to the flexor channel and >= 1.2 mm to the outer face
        y_in = -(P.IDLER_GROOVE_Y + P.LINER_CHANNEL_D / 2 + P.MIN_WALL)
        y_out = max(yl - 2.8, -(W / 2 - 1.2))
        body = body.cut(box(xp0, L - 2, y_out, y_in, rs_n - 2.4, H))
        # spring anchor cross-pin (1.5 mm): through the outer wall, 0.5 mm blind into the inner wall
        body = body.cut(box(xp0 + 2.0 - 0.75, xp0 + 2.0 + 0.75, -W / 2 - 1, y_in + 0.5,
                            rs_n - 0.75, rs_n + 0.75).edges("|Y").fillet(0.7))
        # leash path through the slot band toward the child's lug drum
        body = body.cut(box(L - 2.5, L + H, yl - 0.8, yl + 0.8, rs_n - 1.0, rs_n + 1.0))
    return body


# ----------------------------------------------------------------------------- MCP yoke
def yoke(finger):
    """Parent link of the MCP joint. Origin at MCP pivot. Abduction axis is vertical (Z) at
    x = -ABD_AXIS_SETBACK. Tendons converge to y = 0 on the abduction axis (zero spread coupling)."""
    d = P.finger_dims(finger)
    W, H = d["W"][0], d["H"][0]
    r, w0 = P.R_MOMENT[0], P.WRAP_W0_DEG[0]
    xa = -P.ABD_AXIS_SETBACK
    xb = xa - P.YOKE_TAIL
    body = side_profile(xb, 0, H, -W / 2, W / 2, round_a=False, round_b=True)
    try:
        body = body.faces("<X").edges("|Z").fillet(2.0)
    except Exception:
        pass
    body = fork_cut(body, 0, W, H, H, r, P.FINGER_RANGE_DEG[0])
    # abduction pivot bores top and bottom (free fit; pins pressed into palm frame / cover)
    for s in (-1, 1):
        z0, z1 = P.ABD_PIN_START, H / 2 + 0.01
        body = body.cut(cyl(P.PIN_HOLE_FREE, z1 - z0, "Z", (xa, 0, s * (z0 + z1) / 2)))
    # tendon channels: liner end E on the idler tangent -> circular bend to horizontal, reaching the
    # abduction axis (y = 0) at height z_h -> horizontal fan behind the axis for the spread swing.
    # (Before: the 50 deg tangent ran straight into the solid tail, a sharp kink for liner and tendon.)
    gp = guide_points(r, w0)
    phi = max(abs(v) for v in SPREAD_ANGLES_MAX.values()) + 5.0
    for key, y in (("f", -P.IDLER_GROOVE_Y), ("e", P.IDLER_GROOVE_Y)):
        pts, E, z_h = yoke_liner_path(key)
        body = body.cut(_bare(gp["TG" + key], E, y))
        n = len(pts) - 1
        path = [(px, y * (1 - 3 * (i / n) ** 2 + 2 * (i / n) ** 3), pz) for i, (px, pz) in enumerate(pts)]
        path.append((xa - 3.0, 0.0, z_h))                    # liner ends on the axis line, straight
        body = body.cut(tube(path, P.LINER_CHANNEL_D, ext=(0.8, 0.0)))
        reach = xa - xb + 1.0
        fan = (cq.Workplane("XY").polyline([(xa + 0.8, 0), polar_xy(reach, 180 - phi, xa), polar_xy(reach, 180 + phi, xa)])
               .close().extrude(P.LINER_CHANNEL_D + 0.3).translate((0, 0, z_h - (P.LINER_CHANNEL_D + 0.3) / 2)))
        body = body.cut(fan)
    # spread lever (on the dorsal face) or middle-finger lock pin hole
    lev = P.SPREAD_LEVER.get(finger)
    if lev is not None and finger != "middle":
        sgn = P.SPREAD_LEVER_SIGN[finger]
        # every lever sits on one plane above all MCP idlers (v1 put each lever on its own yoke top,
        # so the ring lever passed through the little finger's MCP idler)
        lt = P.SPREAD_LEVER_T
        z0, z1 = P.SPREAD_LEVER_Z0, P.SPREAD_LEVER_Z0 + lt
        hw = P.SPREAD_LEVER_W / 2
        arm = box(xa - hw, xa + hw, 0, lev + P.SPREAD_LEVER_TIP, z0, z1).edges("|Z").fillet(1.5)
        if sgn < 0:
            arm = arm.mirror("XZ")
        body = body.union(arm).union(cyl(7.0, z1 - (H / 2 - 0.5), "Z", (xa, 0, (z1 + H / 2 - 0.5) / 2)))
        body = body.cut(cyl(1.95, lt + 1, "Z", (xa, sgn * lev, (z0 + z1) / 2)))    # 2 mm pin, press
        body = body.cut(cyl(P.PIN_HOLE_FREE, z1 - P.ABD_PIN_START + 0.01, "Z", (xa, 0, (z1 + P.ABD_PIN_START) / 2)))
    else:
        # no lever: same boss up to the lever plane, so the cover boss captures this yoke axially too
        z1 = P.SPREAD_LEVER_Z0 + P.SPREAD_LEVER_T
        body = body.union(cyl(7.0, z1 - (H / 2 - 0.5), "Z", (xa, 0, (z1 + H / 2 - 0.5) / 2)))
        body = body.cut(cyl(P.PIN_HOLE_FREE, z1 - P.ABD_PIN_START + 0.01, "Z", (xa, 0, (z1 + P.ABD_PIN_START) / 2)))
        # lock pin -> no abduction; off the y = 0 tendon plane (it used to cut through both channels)
        body = body.cut(cyl(3.05, H + 2, "Z", lock_pin_xy(finger)))
    return body


def lock_pin_xy(finger):
    """(x, y, 0) of the abduction lock pin in yoke coords (the palm hole uses the same offset)."""
    W = P.finger_dims(finger)["W"][0]
    return (-P.ABD_AXIS_SETBACK - P.YOKE_TAIL + 3.0, W / 2 - 3.0, 0)


# ----------------------------------------------------------------------------- pads
def tip_pad(finger=None, thumb=False):
    """TPU 95A fingertip pad: shell over the palmar half of the distal phalanx, FSR sits under it.
    Print palmar face down, 3 walls, 15% gyroid."""
    if thumb:
        W = P.scaled(P.THUMB_WIDTH) * 0.95
        L = P.scaled(P.THUMB_LEN[1])
    else:
        d = P.finger_dims(finger)
        W, L = d["W"][2], d["L"][2]
    H = W * P.THICK_RATIO
    x0 = H / 2 + 3.0          # starts clear of the DIP flexion stop
    x_end = L - H * 0.25
    t = 1.6
    # follows the fingertip: straight to x_end, then the tip's round of radius H/2
    outer = side_profile(x0, x_end, H + 2 * t, -W / 2 - t, W / 2 + t, round_a=False, round_b=True) \
        .intersect(box(x0, x_end + H, -W, W, -H / 2 - t, 0))
    inner = side_profile(x0 - 1, x_end, H + 0.2, -W / 2 - 0.1, W / 2 + 0.1, round_a=False, round_b=True)
    pad = outer.cut(inner)
    # FSR puck: raised boss under the sensing area reaching up into the FSR pocket (FSR ~0.3 mm
    # thick, glued to the pocket ceiling at -H/2 + 0.9) -> concentrates the contact force on it
    z0, z1 = -H / 2 - 0.4, -H / 2 + 0.55
    pad = pad.union(cyl(min(12.0, W - 4), z1 - z0, "Z", (0.60 * L, 0, (z0 + z1) / 2)))
    return pad


def phalanx_pad(finger, seg):
    d = P.finger_dims(finger)
    W, L, H = d["W"][seg], d["L"][seg], d["H"][seg]
    # palmar face only, kept out of the wedge that closes between neighbouring links at full flexion
    xs = H / 2 + 1.0 + P.PAD_JOINT_CLEAR
    xe = L - d["H"][seg + 1] / 2 - P.PAD_JOINT_CLEAR
    pad = cq.Workplane("XY").box(xe - xs, W - 2.0, 2.0, centered=(False, True, False)).translate((xs, 0, 0))
    try:
        pad = pad.edges("|Z").fillet(2.0).faces(">Z").edges().fillet(0.8)
    except Exception:
        pass
    return pad


def phalanx_pad_loc(finger, seg):
    """where a phalanx pad sits in its link's frame (glued to the palmar face)."""
    H = P.finger_dims(finger)["H"][seg]
    return (0, 0, -H / 2 - 2.0)


def polar_xy(r, deg, x0=0.0):
    a = math.radians(deg)
    return (x0 + r * math.cos(a), r * math.sin(a))


def _spread_angles_max():
    out = {}
    for f, lev in P.SPREAD_LEVER.items():
        if f == "middle" and P.MIDDLE_FINGER_FIXED:
            continue
        out[f] = P.SPREAD_LEVER_SIGN[f] * math.degrees(math.asin(P.SPREAD_STROKE / lev))
    return out


SPREAD_ANGLES_MAX = _spread_angles_max()


def yoke_liner_path(key, n=12):
    """XZ points (yoke coords) of the yoke liner channel for 'f' / 'e': from the liner end E on
    the MCP idler tangent, a circular bend to horizontal ending on the abduction axis.
    Returns (points, E, z_h); z_h = height at which the tendon crosses the axis (relative to the
    finger centreline). The palm channels arrive horizontally at this height."""
    r, w0 = P.R_MOMENT[0], P.WRAP_W0_DEG[0]
    gp = guide_points(r, w0)
    T, dv = gp["TG" + key], gp["dG" + key]
    E = add(T, dv, -standoff(r))
    a = math.radians(w0 / 2)                         # tangent angle from horizontal
    xa = -P.ABD_AXIS_SETBACK
    R = (E[0] - xa) / math.sin(a)
    if R < 6.0:
        raise GeometryError(f"yoke liner bend radius {R:.1f} mm < 6: increase ABD_AXIS_SETBACK")
    s = 1.0 if key == "f" else -1.0                  # flexor rises going proximal, extensor falls
    cx, cz = E[0] - R * math.sin(a), E[1] - s * R * math.cos(a)
    pts = []
    for i in range(n + 1):
        psi = math.pi - a + a * i / n                # travel direction, (180 - a) -> 180 deg
        pts.append((cx + R * math.sin(psi), cz - s * R * math.cos(psi)))
    return pts, E, pts[-1][1]


def yoke_exit_z(finger=None):
    """{'f': z, 'e': z}: heights (relative to the finger centreline) at which the flexor / extensor
    cross the abduction axis, horizontally."""
    return {k: yoke_liner_path(k)[2] for k in ("f", "e")}
