"""
Build every part, repair, rotate into print orientation, export STL + a STEP of the assembly.
Usage:  python cad/build_all.py [--parts name1,name2] [--no-render]
Outputs: stl/*.stl, docs/print_settings.md, docs/parts.json, docs/img/*.png, cad_out/assembly.step
"""
import os, sys, json, math, time, argparse
import tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cadquery as cq
import params as P
import finger as F
import hand_parts as HP
import forearm_stand as FS
import mounts as M
import servo_mount as SM
import lib

ROOT = os.path.abspath(os.path.join(HERE, ".."))
STL = os.path.join(ROOT, "stl")
DOCS = os.path.join(ROOT, "docs")
IMG = os.path.join(DOCS, "img")
STEP_PARTS = os.path.join(ROOT, "cad_out", "parts")
for d in (STL, DOCS, IMG, STEP_PARTS):
    os.makedirs(d, exist_ok=True)

BED = (250.0, 220.0, 270.0)   # Prusa Core One


def orient(shape, how):
    """Rotate a solid into its print orientation and drop it onto z = 0."""
    s = shape
    if how == "side":          # lateral (Y) face on the bed: pivot holes vertical, channels horizontal
        s = s.rotate(cq.Vector(0, 0, 0), cq.Vector(1, 0, 0), 90)
    elif how == "flip":        # upside down (dorsal/top face on the bed)
        s = s.rotate(cq.Vector(0, 0, 0), cq.Vector(1, 0, 0), 180)
    elif how == "x_down":      # -X face on the bed
        s = s.rotate(cq.Vector(0, 0, 0), cq.Vector(0, 1, 0), -90)
    elif how == "x_up":
        s = s.rotate(cq.Vector(0, 0, 0), cq.Vector(0, 1, 0), 90)
    bb = s.BoundingBox()
    return s.translate(cq.Vector(-(bb.xmin + bb.xmax) / 2, -(bb.ymin + bb.ymax) / 2, -bb.zmin))


PETG = dict(mat="PETG", layer=0.2, walls=4, infill="25% gyroid", top_bottom="5/5")
PETG_STRONG = dict(mat="PETG", layer=0.15, walls=5, infill="40% gyroid", top_bottom="6/6")
TPU = dict(mat="TPU 95A", layer=0.2, walls=3, infill="15% gyroid", top_bottom="4/4")

# name: (builder, qty, orientation, supports, settings, note)
CATALOG = {}
CATALOG["horn_spacer"] = (FS.horn_spacer, 7, "flat", "none", PETG_STRONG, "3.4 mm spacer behind spool adaptor; four M3 clearance holes")
for f in HP.ORDER:
    # phalanges print palmar face down: lugs, slots and cheeks become vertical walls (printed 'on
    # the side' they had 400-1300 mm^2 of unsupported lug/cheek undersides)
    CATALOG[f"{f}_proximal"] = (lambda f=f: F.phalanx(f, 0), 1, "flat", "none", PETG_STRONG, "palmar face down; pivot bores horizontal (3 mm, print as-is)")
    CATALOG[f"{f}_middle"] = (lambda f=f: F.phalanx(f, 1), 1, "flat", "none", PETG_STRONG, "palmar face down")
    CATALOG[f"{f}_distal"] = (lambda f=f: F.phalanx(f, 2), 1, "flat", "none", PETG_STRONG, "palmar face down; FSR pocket ceiling bridges")
    CATALOG[f"{f}_yoke"] = (lambda f=f: F.yoke(f), 1, "flat", "under the boss overhang only" if f == "middle" else "under the spread lever (paint-on)", PETG_STRONG, "palmar face down")
    CATALOG[f"{f}_tip_pad"] = (lambda f=f: F.tip_pad(f), 1, "flat", "none", TPU, "open side up")
    CATALOG[f"{f}_pad_proximal"] = (lambda f=f: F.phalanx_pad(f, 0), 1, "flat", "none", TPU, "glue with CA gel")
    CATALOG[f"{f}_pad_middle"] = (lambda f=f: F.phalanx_pad(f, 1), 1, "flat", "none", TPU, "glue with CA gel")
CATALOG["idler_r9.0"] = (lambda: F.joint_idler(9.0), 5, "flat", "none", PETG_STRONG, "MCP x4 + thumb MCP")
CATALOG["idler_r6.5"] = (lambda: F.joint_idler(6.5), 5, "flat", "none", PETG_STRONG, "PIP x4 + thumb IP")
CATALOG["idler_r4.5"] = (lambda: F.joint_idler(4.5), 4, "flat", "none", PETG_STRONG, "DIP x4")
CATALOG["thumb_proximal"] = (lambda: F.phalanx(None, 0, thumb=True), 1, "flat", "none", PETG_STRONG, "palmar face down")
CATALOG["thumb_distal"] = (lambda: F.phalanx(None, 1, thumb=True), 1, "flat", "none", PETG_STRONG, "palmar face down")
CATALOG["thumb_tip_pad"] = (lambda: F.tip_pad(thumb=True), 1, "flat", "none", TPU, "open side up")
CATALOG["thumb_carrier"] = (HP.thumb_carrier, 1, "x_down", "tree supports under the arm and the spigot shoulder", PETG_STRONG, "spigot end down")
CATALOG["palm_frame"] = (HP.palm_frame, 1, "flat", "none", PETG, "palmar face down")
CATALOG["palm_cover"] = (HP.palm_cover, 1, "flip", "organic, under the ledge over the bar channel", PETG, "dorsal face down")
CATALOG["spread_bar"] = (HP.spread_bar, 1, "flat", "none", PETG_STRONG, "flat")
CATALOG["wrist_plate"] = (HP.wrist_plate, 1, "x_down", "none", PETG, "ferrule face down (pockets open to the bed side are bridged by 4.5 mm)")
CATALOG["palm_pad"] = (HP.palm_pad, 1, "flat", "none", TPU, "bonding face down, grooves up")
CATALOG["forearm_front"] = (FS.forearm_front, 1, "x_down", "paint-on (or tree) supports under all 13 seat bosses / nut collars (no print chins); keep supports out of the tendon slots and bearing pockets", PETG, "servo recess face down, redirect blocks up")
CATALOG["forearm_rear"] = (FS.forearm_rear, 1, "x_down", "none", PETG, "flat face down, columns up")
CATALOG["forearm_cap"] = (FS.forearm_cap, 1, "flip", "none", PETG, "top face down, gussets up")
CATALOG["housing_comb"] = (FS.housing_comb, 1, "flat", "none", PETG, "flat")
CATALOG["spool_finger_R9"] = (lambda: FS.spool(P.SPOOL_R_FINGER, 2), 4, "flat", "none", PETG_STRONG, "horn face down")
CATALOG["spool_thumb_R7"] = (lambda: FS.spool(P.SPOOL_R_THUMB, 2), 1, "flat", "none", PETG_STRONG, "horn face down")
CATALOG["spool_abd_R6"] = (lambda: FS.spool(P.SPOOL_R_ABD, 2), 1, "flat", "none", PETG_STRONG, "horn face down")
CATALOG["spool_spread_R5.5"] = (lambda: FS.spool(P.SPOOL_R_SPREAD, 1), 1, "flat", "none", PETG_STRONG, "single groove")
# v2.3: back flange = adaptor disc screwed to the horn (4x M3x8 countersunk through 3.4 mm spacer), spool body keyed on its hex boss
CATALOG["spool_adaptor_R9"] = (lambda: FS.spool_adaptor(P.SPOOL_R_FINGER, 2), 4, "flat", "none", PETG_STRONG, "horn face down")
CATALOG["spool_adaptor_R7"] = (lambda: FS.spool_adaptor(P.SPOOL_R_THUMB, 2), 1, "flat", "none", PETG_STRONG, "horn face down")
CATALOG["spool_adaptor_R6"] = (lambda: FS.spool_adaptor(P.SPOOL_R_ABD, 2), 1, "flat", "none", PETG_STRONG, "horn face down")
CATALOG["spool_adaptor_R5.5"] = (lambda: FS.spool_adaptor(P.SPOOL_R_SPREAD, 1), 1, "flat", "none", PETG_STRONG, "horn face down")
CATALOG["extensor_spring_sleeve"] = (FS.extensor_spring_sleeve, 6, "flat", "none", PETG_STRONG, "upright, knurl cup down (lip bridges the cup)")
CATALOG["spring_ferrule_seat"] = (FS.spring_ferrule_seat, 6, "flip", "none", PETG_STRONG, "ferrule face down; 6 mm Kit A spring pilot up")
CATALOG["tension_tool"] = (FS.tension_tool, 4, "flip", "none", PETG_STRONG, "upright, top end down; 3 stay parked (spread, little_flex, thumb_flex) + 1 loose")
CATALOG["tension_tool_sleeve"] = (FS.tension_tool_sleeve, 2, "flip", "none", PETG_STRONG, "upright, top end down; 1 stays parked (little_ext) + 1 loose")
CATALOG["stand_tray"] = (FS.stand_tray, 1, "flat", "none", PETG, "floor down; 3 walls OK")
CATALOG["stand_lid"] = (FS.stand_lid, 1, "flat", "none", PETG, "flat")
CATALOG["gopro_connector"] = (M.gopro_connector, 1, "flat", "bridge the M5 bore", PETG_STRONG, "base down; prototype fit to HERO5 Frame")
CATALOG["arm_base_plate"] = (M.arm_base_plate, 1, "flip", "none", PETG_STRONG, "counterbores up; add robot bolt pattern in Fusion")

DENS = {"PETG": 1.27, "TPU 95A": 1.21}


def fix(shape):
    if not shape.isValid():
        try:
            shape = shape.fix()
        except Exception:
            pass
    return shape


def export_print_mesh(shape, path):
    """Check the actual binary STL. Narrow channel seams may need a finer mesh."""
    import trimesh
    with tempfile.TemporaryDirectory(dir=os.path.dirname(path)) as folder:
        candidate = os.path.join(folder, 'part.stl')
        for relative, tol, angle in [(True, 0.02, 0.15), (False, 0.02, 0.15), (False, 0.01, 0.1),
                                     (False, 0.005, 0.07), (False, 0.002, 0.05)]:
            # Restart with a fresh copy for absolute meshing, then refine it.
            if not relative and tol == 0.02:
                shape = shape.copy()
            shape.exportStl(candidate, tolerance=tol, angularTolerance=angle, relative=relative)
            mesh = trimesh.load_mesh(candidate)
            if mesh.is_volume and mesh.body_count == 1:
                os.replace(candidate, path)
                return
    raise lib.GeometryError(f"{path}: failed to tessellate as one watertight volume")


def build(names=None):
    if names and (unknown := set(names) - CATALOG.keys()):
        raise ValueError(f"Unknown parts: {sorted(unknown)}")
    meta = []
    built = {}
    for name, (fn, qty, how, sup, st, note) in CATALOG.items():
        if names and name not in names:
            continue
        t = time.time()
        try:
            sol = fn()
        except lib.GeometryError as e:
            raise lib.GeometryError(f"{name}: {e}") from None
        shp = fix(sol.val())
        if not shp.isValid() or len(shp.Solids()) != 1:
            raise lib.GeometryError(f"{name}: expected one valid printable solid")
        built[name] = shp
        # Preserve analytic faces and original design coordinates for Fusion editing.
        cq.exporters.export(shp, os.path.join(STEP_PARTS, f"{name}.step"))
        o = orient(shp, how)
        path = os.path.join(STL, f"{name}.stl")
        export_print_mesh(o, path)
        bb = o.BoundingBox()
        dims = (bb.xlen, bb.ylen, bb.zlen)
        # either footprint orientation must fit the bed (v1 compared the sorted lists
        # lexicographically, so e.g. a 100 x 300 part passed)
        fits = max(dims[:2]) <= max(BED[:2]) and min(dims[:2]) <= min(BED[:2]) and dims[2] <= BED[2]
        vol = shp.Volume() / 1000.0
        grams = vol * DENS[st["mat"]] * (0.55 if st is PETG else 0.70 if st is PETG_STRONG else 0.6)
        meta.append(dict(part=name, qty=qty, material=st["mat"], orientation=note, supports=sup,
                         layer=st["layer"], walls=st["walls"], infill=st["infill"], top_bottom=st["top_bottom"],
                         bbox=[round(x, 1) for x in dims], fits_core_one=bool(fits), valid=shp.isValid(),
                         grams_each=round(grams, 1)))
        print(f"{name:24s} x{qty} {dims[0]:6.1f}x{dims[1]:6.1f}x{dims[2]:6.1f} {'OK ' if fits else 'BIG'} "
              f"valid={shp.isValid()} {grams:5.1f} g  {time.time()-t:4.1f}s", flush=True)
    return meta, built


def write_print_table(meta):
    lines = ["# Print settings and orientation (generated by cad/build_all.py)", "",
             "Printer: Prusa Core One, 0.4 mm nozzle. PETG 240/80 °C, TPU 95A 230/50 °C at 25 mm/s. "
             "Every STL is already exported in its print orientation. Pivot bores are modelled at "
             f"{P.PIN_HOLE_PRESS} mm (press, steel pin) and {P.PIN_HOLE_FREE} mm (running fit); if your printer "
             "prints holes tighter than ~0.1 mm under, edit PIN_HOLE_* in cad/params.py and rebuild rather than drilling.", "",
             "| Part | Qty | Material | Layer | Walls | Infill | Supports | Orientation | Bounding box (mm) | ≈g each |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for m in meta:
        lines.append(f"| {m['part']} | {m['qty']} | {m['material']} | {m['layer']} | {m['walls']} | {m['infill']} | "
                     f"{m['supports']} | {m['orientation']} | {m['bbox'][0]}×{m['bbox'][1]}×{m['bbox'][2]}"
                     f"{'' if m['fits_core_one'] else ' **(rotate on bed)**'} | {m['grams_each']} |")
    lines += ["", "Choose one mount. Both schedules include the loose tension tools. "
              "Allow about 15% extra for waste and confirm the total with your slicer.", ""]
    for label, omitted in [("Arm and camera connector", {"stand_tray", "stand_lid"}),
                           ("Battery stand", {"arm_base_plate", "gopro_connector"})]:
        selected = [m for m in meta if m["part"] not in omitted]
        grams = {mat: sum(m["grams_each"] * m["qty"] for m in selected if m["material"] == mat)
                 for mat in DENS}
        lines.append(f"- {label} ({sum(m['qty'] for m in selected)} pieces) uses approximately " +
                     " and ".join(f"{g:.0f} g {mat}" for mat, g in grams.items()) + ".")
    open(os.path.join(DOCS, "print_settings.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
    json.dump(meta, open(os.path.join(DOCS, "parts.json"), "w", encoding="utf-8"), indent=1)


# ----------------------------------------------------------------------------- assembly
def rotY(shape, deg, about=(0, 0, 0)):
    return shape.rotate(cq.Vector(*about), cq.Vector(about[0], about[1] + 1, about[2]), deg)


def finger_assembly(f, q=(0, 0, 0), built=None, pads=True):
    """finger in yoke frame (origin at MCP pivot): yoke, phalanges, idlers, pads."""
    parts = []
    d = P.finger_dims(f)
    get = lambda n, fn: (built[n] if built and n in built else fix(fn().val()))
    parts.append(("yoke", get(f"{f}_yoke", lambda: F.yoke(f))))
    cum = 0.0
    pos = [0.0, 0.0]
    for seg, name in enumerate(("proximal", "middle", "distal")):
        cum += q[seg]
        place = lambda s: rotY(s, cum).translate(cq.Vector(pos[0], 0, pos[1]))
        parts.append((name, place(get(f"{f}_{name}", lambda seg=seg: F.phalanx(f, seg)))))
        idl = get(f"idler_r{P.R_MOMENT[seg]:.1f}", lambda seg=seg: F.joint_idler(P.R_MOMENT[seg]))
        parts.append((f"idler{seg}", idl.rotate(cq.Vector(0, 0, 0), cq.Vector(1, 0, 0), 90)
                      .translate(cq.Vector(pos[0], 0, pos[1]))))
        if pads:
            if seg < 2:
                pd = get(f"{f}_pad_{name}", lambda seg=seg: F.phalanx_pad(f, seg))
                parts.append((f"pad_{name}", place(pd.translate(cq.Vector(*F.phalanx_pad_loc(f, seg))))))
            else:
                parts.append(("tip_pad", place(get(f"{f}_tip_pad", lambda: F.tip_pad(f)))))
        a = math.radians(cum)
        pos = [pos[0] + d["L"][seg] * math.cos(a), pos[1] - d["L"][seg] * math.sin(a)]
    return parts


def spread_angle(f, s):
    """yoke rotation (deg, about +Z) of finger f for spread fraction s in [0, 1] (0 = adducted rest)."""
    if f not in P.SPREAD_LEVER or (f == "middle" and P.MIDDLE_FINGER_FIXED):
        return 0.0
    d = s * P.SPREAD_STROKE
    return P.SPREAD_LEVER_SIGN[f] * math.degrees(math.asin(d / P.SPREAD_LEVER[f]))


def thumb_assembly(built, abd=40.0, q=(25, 30), pads=True):
    """thumb parts in palm coords at abduction angle abd and flexion q = (MCP, IP)."""
    get = lambda n, fn: (built[n] if built and n in built else fix(fn().val()))
    tl = HP.thumb_frame_loc()
    L0 = P.scaled(P.THUMB_LEN[0])
    a = math.radians(q[0])
    p1 = cq.Vector(L0 * math.cos(a), 0, -L0 * math.sin(a))
    loc_parts = [
        ("thumb_proximal", rotY(get("thumb_proximal", lambda: F.phalanx(None, 0, thumb=True)), q[0])),
        ("thumb_distal", rotY(get("thumb_distal", lambda: F.phalanx(None, 1, thumb=True)), q[0] + q[1]).translate(p1)),
        ("thumb_idler0", get("idler_r9.0", lambda: F.joint_idler(9.0)).rotate(cq.Vector(0, 0, 0), cq.Vector(1, 0, 0), 90)),
        ("thumb_idler1", get("idler_r6.5", lambda: F.joint_idler(6.5)).rotate(cq.Vector(0, 0, 0), cq.Vector(1, 0, 0), 90).translate(p1)),
    ]
    if pads:
        loc_parts.append(("thumb_tip_pad", rotY(get("thumb_tip_pad", lambda: F.tip_pad(thumb=True)), q[0] + q[1]).translate(p1)))
    parts = [("thumb_carrier", get("thumb_carrier", HP.thumb_carrier))] + [(n, s.moved(tl)) for n, s in loc_parts]
    out = []
    for nm, s in parts:
        s = s.rotate(cq.Vector(0, 0, 0), cq.Vector(1, 0, 0), -abd).translate(cq.Vector(HP.TH_HUB_X0, HP.TH_AXIS_Y, HP.TH_AXIS_Z))
        out.append((nm, s))
    return out


def hand_assembly(built, pose=(30, 35, 25), spread=0.0, thumb_abd=40.0, thumb_q=(25, 30), pads=True):
    """every hand part in palm coordinates."""
    get = lambda n, fn: (built[n] if built and n in built else fix(fn().val()))
    items = [(n, get(n, getattr(HP, n))) for n in ("palm_frame", "palm_cover", "wrist_plate")]
    if pads:
        items.append(("palm_pad", HP.place_palm_pad(get("palm_pad", HP.palm_pad))))
    items.append(("spread_bar", get("spread_bar", HP.spread_bar).translate(cq.Vector(-spread * P.SPREAD_STROKE, 0, 0))))
    for f, (yc, xa) in HP.LAYOUT.items():
        phi = spread_angle(f, spread)
        for nm, s in finger_assembly(f, pose, built, pads):
            s2 = s.translate(cq.Vector(P.ABD_AXIS_SETBACK, 0, 0)).rotate(cq.Vector(0, 0, 0), cq.Vector(0, 0, 1), phi)
            items.append((f"{f}_{nm}", s2.translate(cq.Vector(xa, yc, HP.Z_C))))
    items += thumb_assembly(built, thumb_abd, thumb_q, pads)
    return items


def palm_to_tower(shape):
    """palm (X,Y,Z) -> tower: rotate -90 about Y ((1,0,0)->(0,0,1), (0,0,1)->(-1,0,0)), lift onto the cap."""
    s = shape.rotate(cq.Vector(0, 0, 0), cq.Vector(0, 1, 0), -90)
    return s.translate(cq.Vector(FS.WRIST_X, 0, FS.TH + 6.0 + HP.WRIST_T))


def tower_hardware(built=None):
    """Tower hardware as named solids, placed exactly as the tower check places them: 623VV bearings,
    M3x12 axle screws, captive M5 nuts, barrel adjusters, spring sleeves (6 sleeved routes), the 13
    lined housings and the housing comb. Plain booleans only."""
    import housing_routes as HR
    items = []
    for lst in (HR.pulleys(), HR.axle_screw_solids(), HR.adjusters(), HR.housings(), HR.parked_tools()):
        items += list(lst)
    comb = built["housing_comb"] if built and "housing_comb" in built else fix(FS.housing_comb().val())
    for i, loc in enumerate(FS.housing_comb_locations()):
        items.append(("housing_comb" if i == 0 else f"housing_comb_{i}", comb.moved(loc)))
    return items


def full_assembly(built, pose=(30, 35, 25), robot_mount=False, **kw):
    items = [(n, palm_to_tower(s)) for n, s in hand_assembly(built, pose, **kw)]
    for n in ("forearm_front", "forearm_rear", "forearm_cap"):
        items.append((n, built[n]))
    items += tower_hardware(built)
    for name, y, zc in FS.SERVOS:
        R = FS.SPOOL_R[name]
        key = {9.0: "spool_finger_R9", 7.0: "spool_thumb_R7", 6.0: "spool_abd_R6", 5.5: "spool_spread_R5.5"}[R]
        sp = built[key].rotate(cq.Vector(0, 0, 0), cq.Vector(0, 1, 0), 90).translate(cq.Vector(FS.SPOOL_X0, y, FS.horn_z(zc)))
        items.append((f"spool_{name}", sp))
        akey = {9.0: "spool_adaptor_R9", 7.0: "spool_adaptor_R7", 6.0: "spool_adaptor_R6", 5.5: "spool_adaptor_R5.5"}[R]
        ad = built[akey] if akey in built else fix(FS.spool_adaptor(R, 1 if name == "spread" else 2).val())
        items.append((f"spool_adaptor_{name}", ad.rotate(cq.Vector(0, 0, 0), cq.Vector(0, 1, 0), 90)
                      .translate(cq.Vector(FS.SPOOL_X0, y, FS.horn_z(zc)))))
        hz = FS.horn_z(zc)
        items.append((f"servo_{name}", SM.place(SM.case_shape(), y, hz)))
        items.append((f"servo_horn_{name}", SM.place(SM.drive_horn(), y, hz)))
        items.append((f"servo_output_shaft_{name}", SM.place(SM.output_shaft(), y, hz)))
        spacer = built.get('horn_spacer')
        if spacer is None:
            spacer = FS.horn_spacer().val()
        items.append((f"horn_spacer_{name}", spacer.rotate((0,0,0),(0,1,0),90)
                      .translate((SM.HORN_FACE_X,y,hz))))
        items.extend((f'{nm}_{name}', sh) for nm, sh in SM.screws(y, hz))
    if robot_mount:
        items += [("arm_base_plate", built["arm_base_plate"]),
                  ("gopro_connector", palm_to_tower(built["gopro_connector"]))]
        return items
    dz = FS.BZ + 4.0
    tray = built["stand_tray"].translate(cq.Vector(-FS.TOWER_OFFSET_X, 0, -dz))
    lid = built["stand_lid"].translate(cq.Vector(-FS.TOWER_OFFSET_X, 0, -4.0))
    items += [("stand_tray", tray), ("stand_lid", lid)]
    return items


def render(items, path, elev=18, azim=-60, title=None, tol=0.6, size=(9, 9)):
    import numpy as np
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection
    fig = plt.figure(figsize=size, dpi=110)
    ax = fig.add_subplot(111, projection="3d")
    allv = []
    cmap = plt.get_cmap("tab20")
    for i, (nm, shp) in enumerate(items):
        try:
            v, t = shp.tessellate(tol, 0.5)
        except Exception:
            continue
        V = np.array([[p.x, p.y, p.z] for p in v])
        if len(t) == 0:
            continue
        tri = V[np.array(t)]
        n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        n /= (np.linalg.norm(n, axis=1)[:, None] + 1e-9)
        light = np.clip(0.35 + 0.65 * np.abs(n @ np.array([0.4, -0.5, 0.75])), 0, 1)
        base = np.array(cmap(i % 20)[:3])
        if nm.startswith("servo"):
            base = np.array([0.15, 0.15, 0.18])
        cols = np.clip(light[:, None] * base[None, :], 0, 1)
        pc = Poly3DCollection(tri, facecolors=cols, edgecolors="none", linewidths=0)
        ax.add_collection3d(pc)
        allv.append(V)
    A = np.vstack(allv)
    mn, mx = A.min(0), A.max(0)
    c = (mn + mx) / 2
    r = (mx - mn).max() / 2
    ax.set_xlim(c[0] - r, c[0] + r); ax.set_ylim(c[1] - r, c[1] + r); ax.set_zlim(c[2] - r, c[2] + r)
    ax.set_box_aspect((1, 1, 1))
    ax.view_init(elev=elev, azim=azim)
    ax.set_axis_off()
    if title:
        ax.set_title(title)
    plt.tight_layout()
    plt.savefig(path)
    plt.close(fig)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--parts", default="")
    ap.add_argument("--no-render", action="store_true")
    mounts = ap.add_mutually_exclusive_group()
    mounts.add_argument("--robot-mount", action="store_true", help="Use blank arm plate and GoPro connector instead of battery stand")
    mounts.add_argument("--both", action="store_true", help="Build stand and arm assemblies from the same printed parts")
    a = ap.parse_args()
    names = [n for n in a.parts.split(",") if n] or None
    meta, built = build(names)
    if not names:
        write_print_table(meta)
        from export_fusion import make_assembly, export_package
        from pathlib import Path
        for robot_mount in ([False, True] if a.both else [a.robot_mount]):
            items = full_assembly(built, robot_mount=robot_mount)
            path = Path(ROOT)/"cad_out"/("robot_assembly.step" if robot_mount else "assembly.step")
            make_assembly(items).save(str(path))
            print(f"{path.name} written", flush=True)
            if robot_mount:
                export_package(path, path.parent/'FusionFactoryMount')
    if not a.no_render and not names:
        from render_assembly import render_views
        render_views(items)
        for q, tag in (((0, 0, 0), "open"), ((60, 70, 50), "curled")):
            render(finger_assembly("index", q, built), os.path.join(IMG, f"index_{tag}.png"), elev=0, azim=-90,
                   title=f"Index finger, side view, q={q}", tol=0.15, size=(8, 6))
        print("renders written")
    print("booleans that needed the fuzzy retry:", len(lib.REPAIRED))
