"""
Interference audit for the TDH-7 hand over its range of motion.

    python cad/check_interference.py            # full sweep (~10 min)
    python cad/check_interference.py --quick    # 3 poses (~3 min)

Builds every hand part, assembles it at a set of finger / spread / thumb poses that cover the
corners of the joint space, and intersects every pair of parts whose bounding boxes overlap.
Each overlap is classified:

  MUST-FIX  parts that should never touch: links of one digit, a digit's root (yoke, proximal
            phalanx, MCP idler, proximal pad, thumb carrier/proximal) against the palm, static
            parts against each other. Exit code 1 if any.
  CONTACT   grasp / fist contact: two different digits, or a fingertip / thumb tip closing onto
            the palm. Allowed in CAD - the underactuated fingers stop on contact - but see the
            firmware spread interlock for the curled-and-spread case.

Every part must also be one valid solid (lib booleans raise instead of skipping features).
"""
import os, sys, time, itertools, argparse
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lib
import build_all as B

TOL = 0.05          # mm^3 reported
DIGITS = ("index", "middle", "ring", "little", "thumb")
PALM = ("palm_frame", "palm_cover", "wrist_plate", "spread_bar", "palm_pad")
OUTER = ("middle", "distal", "tip_pad", "pad_middle", "idler1", "idler2")

POSES = [  # (finger q deg MCP/PIP/DIP, spread 0..1, thumb abduction deg, thumb q MCP/IP)
    ((0, 0, 0), 0.0, 0, (0, 0)),
    ((0, 0, 0), 1.0, 60, (0, 0)),
    ((45, 50, 35), 0.0, 30, (35, 45)),
    ((45, 50, 35), 1.0, 60, (70, 85)),
    ((90, 100, 75), 0.0, 0, (70, 85)),
    ((90, 100, 75), 1.0, 60, (35, 45)),
    ((90, 0, 0), 0.5, 30, (70, 0)),
    ((0, 100, 75), 1.0, 0, (0, 85)),
]


def digit(n):
    for d in DIGITS:
        if n.startswith(d + "_"):
            return d
    return None


# knuckle mechanism: yoke + spread lever, MCP idler, thumb carrier. Two digits' phalanges meeting
# (e.g. the thumb wrapping over a curled index) is grasp contact; mechanism parts must never touch.
ROOT = ("yoke", "carrier", "idler0")


def part(n):
    d = digit(n)
    return n[len(d) + 1:] if d else n


def is_contact(a, b):
    da, db = digit(a), digit(b)
    if da and db and da != db:
        # two digits touching is grasp contact - unless a knuckle-mechanism part hits another digit's
        # mechanism part, or its proximal phalanx (a lever sweeping into a neighbour's proximal link)
        pa, pb = part(a), part(b)
        return not ((pa in ROOT and pb in ROOT + ("proximal",)) or (pb in ROOT and pa in ROOT + ("proximal",)))
    for x, y in ((a, b), (b, a)):
        if x in PALM and digit(y):
            p = part(y)
            if p in OUTER or (digit(y) == "thumb" and p in ("distal", "tip_pad", "idler1")):
                return True
    return False


def overlaps(items):
    out = []
    bbs = [(n, s, s.BoundingBox()) for n, s in items]
    for (na, sa, ba), (nb, sb, bb) in itertools.combinations(bbs, 2):
        if (ba.xmax < bb.xmin or bb.xmax < ba.xmin or ba.ymax < bb.ymin or bb.ymax < ba.ymin
                or ba.zmax < bb.zmin or bb.zmax < ba.zmin):
            continue
        x = sa.intersect(sb)
        v = x.Volume()
        if v > TOL:
            out.append((v, na, nb, x.Center()))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    a = ap.parse_args()
    t = time.time()
    names = [n for n in B.CATALOG if not n.startswith(("forearm", "stand", "spool", "housing", "extensor", "gopro", "arm_base", "spring_ferrule"))]
    built, bad = {}, []
    for n in names:
        try:
            s = B.fix(B.CATALOG[n][0]().val())
            built[n] = s
            if not s.isValid() or len(s.Solids()) != 1:
                bad.append(f"{n}: valid={s.isValid()} solids={len(s.Solids())}")
        except lib.GeometryError as e:
            bad.append(f"{n}: {e}")
    print(f"built {len(built)} hand parts in {time.time() - t:.0f} s; fuzzy-repaired booleans: {len(lib.REPAIRED)}")
    for b in bad:
        print("  BAD PART", b)
    worst = {}
    for q, s, abd, tq in (POSES[:3] if a.quick else POSES):
        hits = overlaps(B.hand_assembly(built, pose=q, spread=s, thumb_abd=abd, thumb_q=tq))
        fix = [h for h in hits if not is_contact(h[1], h[2])]
        print(f"pose q={q} spread={s} thumb abd={abd} q={tq}: {len(fix)} must-fix, {len(hits) - len(fix)} contact")
        for v, na, nb, c in sorted(fix, key=lambda h: -h[0]):
            print(f"    MUST-FIX {v:8.2f} mm3  {na} x {nb}  @ ({c.x:.1f}, {c.y:.1f}, {c.z:.1f}) palm coords")
        for v, na, nb, c in hits:
            worst[(na, nb)] = max(worst.get((na, nb), 0.0), v)
    fix = {k: v for k, v in worst.items() if not is_contact(*k)}
    con = {k: v for k, v in worst.items() if is_contact(*k)}
    print(f"\nRESULT: {len(fix)} must-fix pairs, {len(con)} contact pairs, {len(bad)} bad parts")
    if con:
        print("contact pairs (worst):", ", ".join(f"{a} x {b} {v:.0f}" for (a, b), v in sorted(con.items(), key=lambda kv: -kv[1])[:8]), "...")
    sys.exit(1 if fix or bad else 0)


if __name__ == "__main__":
    main()
