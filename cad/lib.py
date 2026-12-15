"""Shared CadQuery helpers for the TDH-7 hand."""
import math
import cadquery as cq
import params as P

# ---- booleans: retry once with a fuzzy tolerance, then FAIL LOUDLY -------------------------
# (v1 silently returned the un-cut part when a boolean failed, so STLs could be missing pin
#  holes or channels without any warning.)
FUZZY_TOL = 1e-4
REPAIRED = []          # booleans that only succeeded with the fuzzy retry (informational)
_orig_cut, _orig_union = cq.Workplane.cut, cq.Workplane.union


class GeometryError(RuntimeError):
    pass


def _ok(r):
    v = r.val()
    return not v.isNull() and v.isValid()


def _guard(op, label):
    def f(self, other=None, *a, **k):
        err = None
        try:
            r = op(self, other, *a, **k)
            if _ok(r):
                return r
        except Exception as e:
            err = e
        try:
            r = op(self, other, *a, tol=FUZZY_TOL, **k)
            if _ok(r):
                REPAIRED.append(label)
                return r
        except Exception as e:
            err = e
        raise GeometryError(f"{label} failed ({err or 'result invalid'})")
    return f


cq.Workplane.cut = _guard(_orig_cut, "cut")
cq.Workplane.union = _guard(_orig_union, "union")


def rbox(lx, ly, lz, r=1.0, center=(True, True, True)):
    """Box with vertical-edge fillet r (safe fallback if fillet fails)."""
    b = cq.Workplane("XY").box(lx, ly, lz, centered=center)
    if r > 0:
        try:
            b = b.edges("|Z").fillet(min(r, lx / 2 - 0.01, ly / 2 - 0.01))
        except Exception:
            pass
    return b


def cyl(d, h, axis="Z", center=(0, 0, 0), centered=True):
    """Cylinder of diameter d, length h along axis, centred on `center`."""
    wp = {"Z": "XY", "Y": "XZ", "X": "YZ"}[axis]
    c = cq.Workplane(wp).circle(d / 2).extrude(h)
    if centered:
        shift = {"Z": (0, 0, -h / 2), "Y": (0, h / 2, 0), "X": (-h / 2, 0, 0)}[axis]
        c = c.translate(shift)
    return c.translate(center)


def pin_hole(d, length, axis="Y", center=(0, 0, 0)):
    return cyl(d, length, axis, center)


def sweep_channel(points, tangents=None, d=P.LINER_CHANNEL_D, plane="XZ", n=10, zlim=None):
    """Channel in the XZ plane through 2D points [(x,z)...] with end tangents (Hermite segments)."""
    p0, p1 = points[0], points[-1]
    t0, t1 = tangents if tangents else ((p1[0]-p0[0], p1[1]-p0[1]),) * 2
    # pick the Hermite tangent scale that maximises the smallest bend radius (the default chord
    # length gave a 2.7 mm radius in the little middle phalanx)
    # zlim: the curve must stay within |z| <= zlim (a bulging high-k curve broke out of the middle
    # proximal phalanx's faces by 0.13 mm)
    pts2 = best_hermite(p0, t0, p1, t1, zlim=zlim, n=max(n, 24))
    pts = [(x, 0.0, z) for x, z in pts2] if plane == "XZ" else [(x, y, 0.0) for x, y in pts2]
    return tube(pts, d)


def best_hermite(p0, t0, p1, t1, zlim=None, n=24):
    """Hermite curve (2D or 3D) whose tangent scale maximises the smallest bend radius; with zlim
    (2D only) the curve must also stay within |second coordinate| <= zlim."""
    chord = math.dist(p0, p1)
    cands = [hermite(p0, t0, p1, t1, n=n, scale=k * chord) for k in (0.6, 0.7, 0.85, 1.0, 1.2, 1.45, 1.7, 2.0)]
    if zlim is not None:
        ok = [c for c in cands if max(abs(q[1]) for q in c) <= zlim]
        cands = ok or [min(cands, key=lambda c: max(abs(q[1]) for q in c))]
    return max(cands, key=min_bend_radius)


def min_bend_radius(pts):
    """smallest circumradius of consecutive point triples of a sampled 2D/3D curve."""
    r = float("inf")
    for a, b, c in zip(pts, pts[1:], pts[2:]):
        ab, bc, ca = math.dist(a, b), math.dist(b, c), math.dist(c, a)
        u = [b[i] - a[i] for i in range(len(a))]
        v = [c[i] - a[i] for i in range(len(a))]
        if len(a) == 2:
            area2 = abs(u[0] * v[1] - u[1] * v[0])
        else:
            cx = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
            area2 = math.sqrt(sum(q * q for q in cx))
        if area2 > 1e-12:
            r = min(r, ab * bc * ca / (2 * area2))
    return r


def sweep_channel_3d(points, tangents, d=P.LINER_CHANNEL_D, n=10):
    p0, p1 = points[0], points[-1]
    return tube(hermite(p0, tangents[0], p1, tangents[1], n=n), d)


def hermite(p0, t0, p1, t1, n=10, scale=None):
    """Sample a cubic Hermite curve between p0 and p1 (tuples, 2D or 3D) with end tangents t0, t1."""
    dim = len(p0)
    dist = math.sqrt(sum((p1[i] - p0[i]) ** 2 for i in range(dim)))
    k = scale if scale is not None else dist
    def nrm(t):
        m = math.sqrt(sum(c * c for c in t)); return [c / m for c in t]
    t0, t1 = nrm(t0), nrm(t1)
    pts = []
    for j in range(n + 1):
        s = j / n
        h00, h10, h01, h11 = 2*s**3 - 3*s**2 + 1, s**3 - 2*s**2 + s, -2*s**3 + 3*s**2, s**3 - s**2
        pts.append(tuple(h00*p0[i] + h10*k*t0[i] + h01*p1[i] + h11*k*t1[i] for i in range(dim)))
    return pts


def tube(points, d, ext=(0.8, 0.8), *, start_tangent=None):
    """Liner channel: a circle swept along a smooth spline through `points` (x,y,z).
    One clean swept solid instead of v1's dozens of fused cylinders + spheres.
    `ext` extends both ends straight along their tangents, so the end caps never sit exactly
    on (or tangent to) a face of the part being cut - that was a major source of invalid cuts."""
    vs = [cq.Vector(*p) for p in points]
    vs = [v for i, v in enumerate(vs) if i == 0 or (v - vs[i - 1]).Length > 1e-3]
    if ext[0] > 0:
        vs.insert(0, vs[0] - (vs[1] - vs[0]).normalized() * ext[0])
    if ext[1] > 0:
        vs.append(vs[-1] + (vs[-1] - vs[-2]).normalized() * ext[1])
    if len(vs) == 2:
        return cq.Workplane().add(cq.Solid.makeCylinder(d / 2, (vs[1] - vs[0]).Length, vs[0], (vs[1] - vs[0]).normalized()))
    t0 = (cq.Vector(*start_tangent) if start_tangent is not None else vs[1] - vs[0]).normalized()
    t1 = (vs[-1] - vs[-2]).normalized()
    path = cq.Wire.assembleEdges([cq.Edge.makeSpline(vs, tangents=[t0, t1])])
    prof = cq.Wire.makeCircle(d / 2, vs[0], t0)
    sol = cq.Solid.sweep(prof, [], path, makeSolid=True, isFrenet=False)
    if sol.isValid() and sol.Volume() > 0:
        return cq.Workplane().add(sol)
    # fallback: chained cylinders with spheres at the vertices
    solid = None
    for a, b in zip(vs[:-1], vs[1:]):
        c = cq.Solid.makeCylinder(d / 2, (b - a).Length, a, (b - a).normalized())
        solid = c if solid is None else solid.fuse(c)
    for p in vs[1:-1]:
        solid = solid.fuse(cq.Solid.makeSphere(d / 2, p, angleDegrees1=-90, angleDegrees2=90))
    return cq.Workplane().add(solid.clean())


def polar(r, deg):
    a = math.radians(deg)
    return (r * math.cos(a), r * math.sin(a))


def unit(deg):
    a = math.radians(deg)
    return (math.cos(a), math.sin(a))


def add(a, b, s=1.0):
    return (a[0] + s * b[0], a[1] + s * b[1])


def text_label(wp_solid, txt, size=3.0, depth=0.4, pos=(0, 0, 0), plane="XY"):
    try:
        t = cq.Workplane(plane).text(txt, size, -depth, combine=False).translate(pos)
        return wp_solid.cut(t)
    except Exception:
        return wp_solid
