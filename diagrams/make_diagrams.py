"""Generate routing + wiring diagrams. Run: python diagrams/make_diagrams.py  -> diagrams/*.png/.svg"""
import os, sys, math
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "cad"))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyBboxPatch, Rectangle, Arc
import params as P
import finger as F
import hand_parts as HP
import forearm_stand as FS
from lib import hermite

RED, BLUE, GREY, GREEN, ORANGE = "#d62728", "#1f5fbf", "#888888", "#2ca02c", "#ff7f0e"


def save(fig, name):
    for ext in ("png", "svg"):
        fig.savefig(os.path.join(HERE, f"{name}.{ext}"), dpi=130, bbox_inches="tight")
    plt.close(fig)


def rot(p, a, c=(0, 0)):
    x, y = p[0] - c[0], p[1] - c[1]
    ca, sa = math.cos(a), math.sin(a)
    return (c[0] + x * ca + y * sa, c[1] - x * sa + y * ca)   # +a = flexion (clockwise in XZ view)


def arc_pts(c, r, a0, a1, n=30):
    return [(c[0] + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             c[1] + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def finger_path(L, rs, ws, q, H_tip=None):
    """Return pivots, flexor and extensor polylines (XZ) and the two tip knot-pocket centres for a chain
    with deep-U idlers. q in deg (flexion). v2: flexor and extensor are separate tendons; each runs
    straight on along its last idler tangent to a stopper-knot pocket in the distal phalanx
    (flexor pocket in the dorsal half, extensor pocket in the palmar half), as finger.py cuts them."""
    piv = [(0.0, 0.0)]
    cum = 0.0
    for i in range(len(L)):
        cum += q[i]
        a = math.radians(cum)
        piv.append((piv[-1][0] + L[i] * math.cos(a), piv[-1][1] - L[i] * math.sin(a)))
    flex, ext = [], []
    cum_prev = 0.0
    for i, (r, w) in enumerate(zip(rs, ws)):
        c = piv[i]
        a_par = cum_prev                       # parent orientation
        a_ch = cum_prev + q[i]                 # child orientation
        half = w / 2
        # flexor: arrives at -90-half (parent frame), wraps CCW to -90+half (child frame)
        a0 = -90 - half - a_par
        a1 = -90 + half - a_ch
        flex += arc_pts(c, r, a0, a1)
        e0 = 90 + half - a_par
        e1 = 90 - half - a_ch
        ext += arc_pts(c, r, e0, e1)
        cum_prev = a_ch
    a = cum_prev                             # distal phalanx orientation (deg, flexion +)
    c0 = piv[-2]
    H = H_tip if H_tip is not None else 9.5
    z_pk = H / 2 - P.TIP_KNOT_SKIN - P.TIP_KNOT_POCKET[1] / 2
    pockets = []
    for pts, zs in ((flex, 1.0), (ext, -1.0)):
        # straight continuation along the last tangent, in the distal frame, to local z = +-z_pk
        l1 = rot((pts[-1][0] - c0[0], pts[-1][1] - c0[1]), -math.radians(a))
        l0 = rot((pts[-2][0] - c0[0], pts[-2][1] - c0[1]), -math.radians(a))
        dx, dz = l1[0] - l0[0], l1[1] - l0[1]
        tz = (zs * z_pk - l1[1]) / dz if abs(dz) > 1e-9 else -1
        if not (0 < tz * math.hypot(dx, dz) < 0.9 * L[-1]):
            tz = 0.45 * L[-1] / max(math.hypot(dx, dz), 1e-9)
        pl = (l1[0] + dx * tz, l1[1] + dz * tz)
        pw = rot(pl, math.radians(a))
        pk = (c0[0] + pw[0], c0[1] + pw[1])
        pts.append(pk)
        pockets.append(pk)
    return piv, flex, ext, pockets


def draw_finger(ax, name, L, W, rs, ws, rng, q, title):
    piv, fl, ex, pockets = finger_path(L, rs, ws, q, W[-1] * P.THICK_RATIO)
    cum = 0.0
    for i in range(len(L)):
        cum += q[i]
        a = math.radians(cum)
        c = piv[i]
        Hh = W[i] * P.THICK_RATIO / 2
        corners = [(0, -Hh), (L[i], -Hh), (L[i], Hh), (0, Hh)]
        pts = [rot(p, a) for p in corners]
        pts = [(c[0] + p[0], c[1] + p[1]) for p in pts]
        ax.fill(*zip(*pts), color="#e8e8e8", ec=GREY, lw=0.8, zorder=0)
        ax.add_patch(Circle(c, F.idler_rim(rs[i]), fc="white", ec="k", lw=0.8, zorder=1))
        ax.add_patch(Circle(c, 1.5, fc="k", zorder=3))
        ax.annotate(f"r={rs[i]:g}", (c[0], c[1] + F.idler_rim(rs[i]) + 1.5), ha="center", fontsize=7)
    ax.plot(*zip(*fl), color=RED, lw=1.6, label="flexor (idler groove −Y)", zorder=2)
    ax.plot(*zip(*ex), color=BLUE, lw=1.6, label="extensor (groove +Y)", zorder=2)
    a_tip = math.radians(sum(q))
    kx, kz = P.TIP_KNOT_POCKET
    for pk, col in zip(pockets, (RED, BLUE)):
        corners = [rot(p, a_tip) for p in ((-kx / 2, -kz / 2), (kx / 2, -kz / 2), (kx / 2, kz / 2), (-kx / 2, kz / 2))]
        ax.fill([pk[0] + c[0] for c in corners], [pk[1] + c[1] for c in corners], fc="white", ec=col, lw=1.2, zorder=4)
        ax.plot([pk[0]], [pk[1]], "o", color=col, ms=3, zorder=5)
    if q[0] == 0:
        ax.annotate("stopper-knot pockets (open on the −Y face):\nflexor dorsal half, extensor palmar half",
                    (pockets[0][0], pockets[0][1]), xytext=(pockets[0][0] - 30, pockets[0][1] + 14), fontsize=6.5,
                    arrowprops=dict(arrowstyle="->", lw=0.6))
    ax.set_aspect("equal"); ax.set_title(title, fontsize=9); ax.axis("off")


def finger_sheets():
    for f in HP.ORDER:
        d = P.finger_dims(f)
        fig, axs = plt.subplots(1, 2, figsize=(12, 4.5))
        for ax, q, t in ((axs[0], (0, 0, 0), "extended"), (axs[1], (60, 70, 50), "flexed 60/70/50°")):
            draw_finger(ax, f, d["L"], d["W"], P.R_MOMENT, P.WRAP_W0_DEG, P.FINGER_RANGE_DEG, q, f"{f}: {t}")
        axs[0].legend(loc="upper left", fontsize=7)
        fig.suptitle(f"{f.upper()} flexor/extensor pair — palm liner → MCP idler → proximal liner → PIP idler → middle liner → "
                     f"DIP idler → stopper-knot pocket in the distal phalanx\n"
                     f"two separate tendons per finger (flexor + extensor), each ending in its own knot pocket on the −Y side "
                     f"(flexor dorsal half, extensor palmar half) — no clamp screw\n"
                     f"pre-wrap w0 = {P.WRAP_W0_DEG}°, ΔL_flexor = −Σr·θ, ΔL_extensor = +Σr·θ → loop length constant",
                     fontsize=8)
        save(fig, f"routing_finger_{f}")
    # thumb
    L = [P.scaled(x) for x in P.THUMB_LEN]
    W = [P.scaled(P.THUMB_WIDTH), P.scaled(P.THUMB_WIDTH) * 0.95]
    fig, axs = plt.subplots(1, 2, figsize=(11, 4.5))
    for ax, q, t in ((axs[0], (0, 0), "extended"), (axs[1], (50, 60), "flexed 50/60°")):
        draw_finger(ax, "thumb", L, W, P.R_MOMENT_THUMB, P.WRAP_W0_THUMB_DEG, P.THUMB_RANGE_DEG, q, f"thumb: {t}")
    axs[0].legend(loc="upper left", fontsize=7)
    fig.suptitle("THUMB flexion pair — wrist → palm liner → hollow spigot (along the abduction axis: zero coupling) → carrier → "
                 "MCP idler (r=9) → IP idler (r=6.5) → stopper-knot pockets\n"
                 "two separate tendons, each knotted in its own pocket on the −Y side of the distal phalanx "
                 "(flexor dorsal half, extensor palmar half) — no clamp screw", fontsize=8)
    save(fig, "routing_finger_thumb")


def palm_sheet():
    fig, axs = plt.subplots(1, 2, figsize=(14, 7))
    LP = HP.liner_paths()          # the palm's own channel centrelines (fingers arrive horizontally at the yoke exit height)
    for ax, view in ((axs[0], "top"), (axs[1], "side")):
        ax.add_patch(Rectangle((0, -P.PALM_W / 2) if view == "top" else (0, HP.Z_BOT), P.PALM_LEN,
                               P.PALM_W if view == "top" else HP.Z_TOP - HP.Z_BOT, fc="#f3f3f3", ec=GREY))
        for f, (yc, xa) in HP.LAYOUT.items():
            for key, col in (("f", RED), ("e", BLUE)):
                name = f + ("_flex" if key == "f" else "_ext")
                ey, ez = HP.ENTRIES[name]
                pts = [(-HP.WRIST_T, ey, ez)] + list(LP[name]) + [(xa, yc, LP[name][-1][2])]
                xs = [p[0] for p in pts]; ys = [p[1] if view == "top" else p[2] for p in pts]
                ax.plot(xs, ys, color=col, lw=1.2)
            if view == "top":
                ax.plot(xa, yc, "ko", ms=4); ax.annotate(f"{f}\nabd axis", (xa + 2, yc), fontsize=7)
        for key, col, dz in (("thumb_flex", RED, 2), ("thumb_ext", BLUE, -2)):
            ey, ez = HP.ENTRIES[key]
            pts = hermite((-HP.WRIST_T, ey, ez), (1, 0, 0), (HP.TH_HUB_X0 - 6.6, HP.TH_AXIS_Y, HP.TH_AXIS_Z + dz), (1, 0, 0), n=30)
            pts += [(HP.TH_HUB_X0 + 10, HP.TH_AXIS_Y, HP.TH_AXIS_Z + dz)]
            ax.plot([p[0] for p in pts], [p[1] if view == "top" else p[2] for p in pts], color=col, lw=1.2, ls="--")
        for key, gx, zt in (("thumb_adduct", HP.TH_GROOVE_X[0], HP.TH_AXIS_Z + P.THUMB_ABD_PULLEY_R),
                            ("thumb_abduct", HP.TH_GROOVE_X[1], HP.TH_AXIS_Z - P.THUMB_ABD_PULLEY_R)):
            ey, ez = HP.ENTRIES[key]
            xc = gx - 1.5 - P.TENDON_D / 2
            pts = hermite((-HP.WRIST_T, ey, ez), (1, 0, 0), (xc, HP.TH_PIN_Y - 1.8, zt), (1, 0, 0), n=20)
            pts += [(gx, HP.TH_PIN_Y, zt), (gx, HP.TH_AXIS_Y, zt)]
            ax.plot([p[0] for p in pts], [p[1] if view == "top" else p[2] for p in pts], color=GREEN, lw=1.2)
        ey, ez = HP.ENTRIES["spread"]
        ax.plot([-HP.WRIST_T, 60], [ey, ey] if view == "top" else [ez, ez], color=ORANGE, lw=1.4)
        if view == "top":
            ax.add_patch(Circle((HP.TH_HUB_X0 + 13, HP.TH_AXIS_Y), 0.1))
            ax.add_patch(Rectangle((HP.TH_HUB_X0, HP.TH_AXIS_Y - HP.TH_HUB_R), HP.TH_HUB_L, 2 * HP.TH_HUB_R, fc="none", ec="k", ls=":"))
            ax.annotate("thumb carrier hub\n(abduction axis ∥ X)", (HP.TH_HUB_X0, HP.TH_AXIS_Y + HP.TH_HUB_R + 2), fontsize=7)
            ax.annotate("spread tendon → bar (cover layer)", (5, 2), fontsize=7, color=ORANGE)
        ax.axvline(-HP.WRIST_T, color="k", lw=0.6); ax.axvline(0, color="k", lw=0.6)
        ax.annotate("wrist plate\n(ferrule stops)", (-HP.WRIST_T + 1, (P.PALM_W / 2 if view == "top" else HP.Z_TOP) - 6), fontsize=7)
        ax.set_aspect("equal"); ax.set_title(f"Palm liner routing — {view} view (red flexors, blue extensors, green thumb abduction, orange spread)", fontsize=9)
        ax.set_xlabel("palm X (mm)"); ax.set_ylabel("Y (mm)" if view == "top" else "Z (mm, dorsal +)")
    save(fig, "routing_palm")


def _route_colour(e):
    if e in ("thumb_adduct", "thumb_abduct"):
        return GREEN
    if e == "spread":
        return ORANGE
    return BLUE if e.endswith("_ext") else RED


def system_sheet():
    """Forearm tower routing from housing_routes (front view Y-Z and side view X-Z)."""
    import housing_routes as HR
    L = HR.layout()
    fig, axs = plt.subplots(1, 2, figsize=(16, 13), gridspec_kw=dict(width_ratios=[1.25, 1]))
    wz0, wz1 = FS.TH + 6.0, FS.TH + 6.0 + HP.WRIST_T
    for ax, view in ((axs[0], "front"), (axs[1], "side")):
        H = (lambda p: p[1]) if view == "front" else (lambda p: p[0])
        if view == "front":
            ax.add_patch(Rectangle((-FS.TW / 2, 0), FS.TW, FS.TH, fc="#f2f2f2", ec=GREY))
            ax.add_patch(Rectangle((-FS.CAP_W / 2, FS.TH), FS.CAP_W, 6.0, fc="#cfcfcf", ec="k", lw=0.6))
            ax.add_patch(Rectangle((-HP.WRIST_W / 2, wz0), HP.WRIST_W, HP.WRIST_T, fc="#555", ec="k", lw=0.6))
            ax.add_patch(Rectangle((-(FS.GUSSET_IN - 0.4), FS.COMB_Z), 2 * (FS.GUSSET_IN - 0.4), FS.COMB_T, fc="#b5c7e3", ec="k", lw=0.5, alpha=0.6))
            for sy in (-1, 1):
                ax.add_patch(Rectangle((sy * FS.GUSSET_IN if sy > 0 else -FS.CAP_W / 2, FS.TH - 40), FS.GUSSET_T, 40, fc="#cfcfcf", ec="k", lw=0.5))
            for name, y, zc in FS.SERVOS:
                zh = FS.horn_z(zc)
                R = FS.SPOOL_R[name]
                ax.add_patch(Rectangle((y - 12.5, zh - R - P.SPOOL_FLANGE), 25, 2 * (R + P.SPOOL_FLANGE), fc="none", ec=GREY, ls=":"))
                ax.add_patch(Circle((y, zh), R + P.SPOOL_FLANGE, fc="#ddd", ec="k", lw=0.6))
                ax.annotate(f"ID{P.SERVO_IDS[name]} {name}\nspool R{R:g}", (y, zh - R - 10), ha="center", fontsize=6.5)
        else:
            ax.add_patch(Rectangle((-FS.FRONT_T, 0), FS.FRONT_T, FS.TH, fc="#f2f2f2", ec=GREY))
            ax.add_patch(Rectangle((FS.X_REAR_BACK, FS.TH), FS.WRIST_X + 20.0 - FS.X_REAR_BACK, 6.0, fc="#cfcfcf", ec="k", lw=0.6))
            ax.add_patch(Rectangle((FS.WRIST_X + HP.Z_BOT * -1 - (HP.Z_TOP - HP.Z_BOT), wz0), HP.Z_TOP - HP.Z_BOT, HP.WRIST_T, fc="#555", ec="k", lw=0.6))
            ax.add_patch(Rectangle((FS.COMB_X[0], FS.COMB_Z), FS.COMB_X[1] - FS.COMB_X[0], FS.COMB_T, fc="#b5c7e3", ec="k", lw=0.5, alpha=0.6))
            ax.add_patch(plt.Polygon([(0, FS.TH), (FS.WRIST_X + 15, FS.TH), (0, FS.TH - 40)], fc="#e3e3e3", ec="k", lw=0.5))
            for name, y, zc in FS.SERVOS:
                zh = FS.horn_z(zc)
                R = FS.SPOOL_R[name]
                ax.add_patch(Rectangle((FS.SPOOL_X0, zh - R - P.SPOOL_FLANGE), 9.4 if name != "spread" else 5.2,
                                       2 * (R + P.SPOOL_FLANGE), fc="#ddd", ec="k", lw=0.6))
                ax.add_patch(Rectangle((FS.X_SERVO_BOT, zc - P.SERVO["body_l"] / 2), P.SERVO["body_h"], P.SERVO["body_l"],
                                       fc="none", ec=GREY, ls="--", lw=0.6))
                ax.annotate(name, (FS.X_SERVO_BOT + 1, zc), fontsize=6.5, color=GREY)
        for r in L:
            e, col = r["entry"], _route_colour(r["entry"])
            lo, hi = HR.block_box(r)
            if view == "front":
                ax.add_patch(Rectangle((lo[1], lo[2]), hi[1] - lo[1], hi[2] - lo[2], fc=col, alpha=0.12, ec=col, lw=0.6))
            else:
                ax.add_patch(Rectangle((lo[0], lo[2]), hi[0] - lo[0], hi[2] - lo[2], fc=col, alpha=0.10, ec=col, lw=0.6))
            tp = HR.tendon_points(r)
            ax.plot([H(p) for p in tp], [p[2] for p in tp], color=col, lw=1.0)
            C = r["C"]
            if view == "front":
                ax.add_patch(Circle((C[1], C[2]), HR.PULLEY_OD / 2, fc="white", ec=col, lw=0.8, alpha=0.9))
            else:
                ax.add_patch(Circle((C[0], C[2]), HR.PULLEY_OD / 2, fc="white", ec=col, lw=0.8, alpha=0.9))
            a0, a1 = r["seat"], r["adj_end"]
            ax.plot([H(a0), H(a1)], [a0[2], a1[2]], color=col, lw=4.5, alpha=0.55, solid_capstyle="butt")
            if r["sleeved"]:
                ax.plot([H(a1), H(r["S"])], [a1[2], r["S"][2]], color=col, lw=5.5, alpha=0.3, solid_capstyle="butt")
            hp = HR.housing_points(r)
            ax.plot([H(p) for p in hp], [p[2] for p in hp], color=col, lw=1.3)
            if view == "front":
                ax.annotate(e, (H(r["E"]), wz1 + 1.5), rotation=90, fontsize=6, ha="center", va="bottom")
        ax.set_aspect("equal")
        ax.set_xlabel("tower Y (mm)" if view == "front" else "tower X (mm, palm faces +X)")
        ax.set_ylabel("tower Z (mm)")
        ax.set_title(f"{view} view", fontsize=9)
    axs[0].annotate("each tendon: spool groove → straight up through the block's Ø3 bore → 623VV bearing tips it forward\n"
                    "   (bearing on an M3x12 SHCS axle: head in a Ø6.4 counterbore, thread-formed into the 4 mm far wall, no nut; fit before the spools)\n"
                    "→ M5 barrel adjuster through the Ø5.5 hole in the seat boss, through a steel M5 nut held captive in a hex pocket on the boss face (turn the barrel with the printed tension tool: hex flats; parked on spread, little_flex, thumb_flex, little_ext)\n"
                    "   (tensioning screw; extensor side + 1 N/mm spring sleeve)\n"
                    "→ lined 4 mm housing curves back to vertical in front of the spools (R ≥ 25 mm) → housing comb → cap guide hole\n"
                    "→ ferrule pocket in the wrist plate → bare tendon into the palm liners\n"
                    "cap: 6 × M3x30 palm bolts from below (Ø7 access holes in the comb); FSR wires drop through the cap slot into an underside groove → tower",
                    (-FS.CAP_W / 2, -62), fontsize=7.5, annotation_clip=False)
    fig.suptitle("System routing (forearm tower): spool → redirect block (623 bearing) → M5 barrel adjuster → lined housing → wrist plate\n"
                 "red flexors, blue extensors, green thumb abduction pair, orange spread; shaded boxes = redirect blocks, thick bars = adjusters / spring sleeves",
                 fontsize=10)
    save(fig, "routing_system")


def thumb_spread_sheet():
    fig, axs = plt.subplots(1, 2, figsize=(12, 5))
    ax = axs[0]
    c = (0, 0); R = P.THUMB_ABD_PULLEY_R
    ax.add_patch(Circle(c, R + 1.6, fc="#eee", ec="k")); ax.add_patch(Circle(c, R, fc="none", ec="k", ls=":"))
    ax.plot(*zip(*arc_pts(c, R, 90, -30)), color=GREEN, lw=2); ax.plot([-14, 0], [R, R], color=GREEN, lw=2)
    ax.plot(*zip(*arc_pts(c, R, -90, 30)), color="#0a6", lw=2, ls="--"); ax.plot([-14, 0], [-R, -R], color="#0a6", lw=2, ls="--")
    ax.add_patch(Circle((-15.5, R + 1.5), 1.5, fc="k")); ax.add_patch(Circle((-15.5, -R - 1.5), 1.5, fc="k"))
    ax.annotate("adduct tendon (top groove)\npull → thumb toward palm plane", (-30, R + 5), fontsize=7)
    ax.annotate("abduct tendon (bottom groove)\npull → thumb swings palmar (opposition)", (-30, -R - 9), fontsize=7)
    ax.annotate("Ø3 redirect pins\n(tendons arrive along palm X)", (-34, 0), fontsize=7)
    ax.annotate(f"drum r={R:g} mm on carrier hub\nboth ends knot-anchored in the hub: closed loop,\nlength-exact for any angle", (2, 3), fontsize=7)
    ax.set_aspect("equal"); ax.axis("off"); ax.set_title("Thumb abduction pair (section perpendicular to the abduction axis)", fontsize=9)
    ax = axs[1]
    for f, (yc, xa) in HP.LAYOUT.items():
        ax.add_patch(Rectangle((xa - 15, yc - 9), 34, 18, fc="#eee", ec=GREY))
        ax.plot(xa, yc, "ko")
        if f != "middle":
            xt, yt = HP.lever_tip(f)
            ax.plot([xa, xt], [yc, yt], color="k", lw=3); ax.plot(xt, yt, "o", color=ORANGE)
        ax.annotate(f, (xa + 4, yc + 3), fontsize=8)
    x0 = 57
    ax.add_patch(Rectangle((x0, -41.5), 32, 83, fc=ORANGE, alpha=0.15, ec=ORANGE))
    ax.annotate("spread bar (slides along X)", (x0, 43), fontsize=7, color=ORANGE)
    ax.annotate("", xy=(x0 - 20, 0), xytext=(x0, 0), arrowprops=dict(arrowstyle="->", color=ORANGE, lw=2))
    ax.annotate("tendon pull (−X) = SPREAD\n2 return springs = ADDUCT", (x0 - 45, -10), fontsize=7, color=ORANGE)
    ax.set_aspect("equal"); ax.set_xlim(10, 110); ax.set_title("Finger spread linkage (top view, middle finger pinned)", fontsize=9)
    save(fig, "routing_thumb_abd_spread")


def box(ax, x, y, w, h, txt, fc="#eef3fb", fs=7):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.15", fc=fc, ec="k", lw=0.8))
    ax.text(x + w / 2, y + h / 2, txt, ha="center", va="center", fontsize=fs)


def wire(ax, pts, col="k", lw=1.2, ls="-"):
    ax.plot([p[0] for p in pts], [p[1] for p in pts], color=col, lw=lw, ls=ls)


def wiring_sheet():
    fig, ax = plt.subplots(figsize=(15, 10))
    ax.set_xlim(0, 30); ax.set_ylim(0, 20); ax.axis("off")
    R, B, Y, G, PU = "#c00000", "#000000", "#c08000", "#2a7a2a", "#6a3d9a"
    box(ax, 0.3, 15.5, 3.2, 2.0, "2S LiPo 7.4 V\n5000 mAh\nXT60", "#fde9d9")
    box(ax, 0.3, 11.8, 3.2, 2.0, "Wall PSU 7.5 V\n6.67 A (GST60A07)\n5.5×2.5 jack", "#fde9d9")
    box(ax, 5.0, 13.6, 3.0, 2.2, "Rocker SPDT\nON-OFF-ON 20 A\nBAT | OFF | DC", "#fff2cc")
    box(ax, 9.3, 13.9, 2.4, 1.6, "Fuse 10 A\nATC slow-blow", "#fff2cc")
    box(ax, 12.8, 13.2, 4.6, 3.0, "Low-voltage latch\nQ1 IRF4905 (P-FET, high side)\nQ2 2N3904, R 10k/1k/10k\nSTART button bypass", "#e2efda")
    box(ax, 19.0, 13.6, 3.6, 2.2, "V_BUS rail 16 AWG\n(7.0–8.4 V)", "#fde9d9")
    box(ax, 23.8, 12.6, 5.6, 4.6, "Servo hub perfboard\n7 × 3-pin (Molex 5264)\nV+ / GND star, 18 AWG pigtails\nDATA bussed\n→ ID1 thumb_flex  ID2 index\nID3 middle  ID4 ring  ID5 little\nID6 spread  ID7 thumb_abd", "#ddebf7")
    box(ax, 12.0, 4.5, 6.0, 5.6, "Waveshare Servo Driver with ESP32\nDC 5.5×2.1 in (V_BUS)\nGPIO18 = S_RXD, GPIO19 = S_TXD\n→ servo port (DATA + GND only; V+ pin\nNOT connected to hub)\nGPIO21 SDA / GPIO22 SCL (OLED header)\nUSB-C → host PC (serial 115200)", "#ddebf7")
    box(ax, 21.0, 6.8, 4.0, 2.4, "ADS1115 #1  (ADDR→GND, 0x48)\nA0 FSR thumb  A1 FSR index\nA2 FSR middle  A3 FSR ring", "#e4dfec")
    box(ax, 21.0, 3.6, 4.0, 2.6, "ADS1115 #2 (ADDR→VDD, 0x49): A0 FSR little, A1-3 spare\nADS1115 #3 (ADDR→SDA, 0x4A): A0 V_BAT div\n(continuous; comparator)\nALERT → latch EN", "#e4dfec")
    box(ax, 26.4, 4.0, 3.3, 5.0, "5 × FSR 402\neach: 3V3 ─ FSR ─┬─ ADC\n               10 k\n                ┴ GND\n(+100 nF at ADC pin)\n28 AWG twisted pairs\nfinger groove → palm channel\n→ wrist → cap FSR slot\n→ cap groove → tower", "#e4dfec", fs=6.5)
    box(ax, 4.8, 4.8, 5.2, 4.4, "V_BAT divider (on perfboard)\nV_BUS ─ 100 k ─┬─ ADS#3 A0\n                    22 k ── GND\n             1 µF ∥ 22 k\n8.4 V → 1.51 V (PGA ±2.048 V)\nLatch threshold (firmware-set):\noff < 6.4 V (restart: press START)", "#e2efda", fs=6.5)
    box(ax, 0.3, 4.8, 3.6, 3.4, "Host PC / ROS 2\nUSB-C cable\n/dev/ttyUSB* 115200", "#f2f2f2")
    wire(ax, [(3.5, 16.5), (5.0, 15.2)], R, 2.4); wire(ax, [(3.5, 12.8), (5.0, 14.2)], R, 2.4)
    wire(ax, [(8.0, 14.7), (9.3, 14.7)], R, 2.4); wire(ax, [(11.7, 14.7), (12.8, 14.7)], R, 2.4)
    wire(ax, [(17.4, 14.7), (19.0, 14.7)], R, 2.4); wire(ax, [(22.6, 14.7), (23.8, 14.7)], R, 2.4)
    wire(ax, [(20.8, 13.6), (20.8, 11.2), (15.0, 11.2), (15.0, 10.1)], R, 1.6)
    ax.text(15.2, 11.4, "V_BUS → driver DC jack (pigtail 5.5×2.1)", fontsize=6.5, color=R)
    wire(ax, [(18.0, 8.6), (23.0, 8.6), (23.0, 12.6)], Y, 1.4)
    ax.text(18.2, 8.8, "servo DATA (half-duplex 1 Mbps) + GND", fontsize=6.5, color=Y)
    wire(ax, [(18.0, 7.6), (21.0, 7.6)], PU, 1.2); wire(ax, [(18.0, 5.0), (21.0, 5.0)], PU, 1.2)
    ax.text(18.1, 6.2, "I²C 3V3/GND/SDA/SCL", fontsize=6.5, color=PU)
    wire(ax, [(25.0, 8.0), (26.4, 8.0)], PU, 1.0); wire(ax, [(25.0, 4.8), (26.4, 4.8)], PU, 1.0)
    wire(ax, [(23.0, 3.6), (23.0, 2.6), (15.1, 2.6), (15.1, 13.2)], G, 1.2, "--")
    ax.text(15.3, 2.8, "ALERT (open-drain) → latch EN: low = power off", fontsize=6.5, color=G)
    wire(ax, [(10.0, 6.6), (21.0, 4.4)], G, 1.0, ":")
    wire(ax, [(3.9, 6.5), (12.0, 6.5)], B, 1.2); ax.text(4.3, 6.7, "USB", fontsize=6.5)
    ax.text(0.3, 1.6, "Latch: V_in→Q1 source, Q1 drain→V_BUS. Q1 gate–source 10 k (default OFF). Gate → 1 k → Q2 collector, Q2 emitter GND, Q2 base ← 10 k ← EN.\n"
                      "EN = 3V3 via 10 k AND ADS#3 ALERT (open-drain). START momentary button: Q1 gate → 1 k → GND (powers the ESP32, which then holds EN high).\n"
                      "Firmware programs ADS#3 window comparator, COMP_POL active-low (ALERT released = on), Hi = 0x7FFF, Lo = 6.4 V, 2-conversion queue at 8 SPS: "
                      "below 6.4 V ALERT pulls EN low and the latch drops (ADS unpowered too, so no re-arm). Command POWEROFF does the same on purpose.", fontsize=7)
    ax.set_title("TDH-7 wiring: power path, servo bus and sensors", fontsize=12)
    save(fig, "wiring_diagram")


if __name__ == "__main__":
    finger_sheets(); palm_sheet(); system_sheet(); thumb_spread_sheet(); wiring_sheet()
    print("diagrams written:", sorted(os.listdir(HERE)))
