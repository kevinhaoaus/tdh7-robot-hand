"""Audit the actual exported STEP, including tower hardware (CadQuery >= 2.8).

This is a single-pose intersection report, not a motion/fastener-access certification.
Hardware envelopes and intentional grasp contacts remain reported for review.
Exit 1 means overlaps or invalid solids were found; 0 means none were found.
"""
import argparse
import hashlib
import itertools
import json
from pathlib import Path

import cadquery as cq

ROOT = Path(__file__).resolve().parents[1]


def assembly_parts(assembly):
    parts = [(name.split('/')[-1], shape.moved(loc))
             for shape, name, loc, color in assembly]
    names = [n for n, _ in parts]
    if not names or len(set(names)) != len(names):
        raise ValueError('Expected a nonempty assembly with unique component names')
    return parts


def load_parts(path):
    return assembly_parts(cq.Assembly.load(str(path)))


def intersections(parts, prefix='', tolerance=0.05):
    bounded = [(n, s, s.BoundingBox()) for n, s in parts]
    for (na, sa, a), (nb, sb, b) in itertools.combinations(bounded, 2):
        if prefix and not (na.startswith(prefix) or nb.startswith(prefix)):
            continue
        if (a.xmax < b.xmin or b.xmax < a.xmin or
                a.ymax < b.ymin or b.ymax < a.ymin or
                a.zmax < b.zmin or b.zmax < a.zmin):
            continue
        # Exact contact between large plates can make a costly OCCT common.
        # The common volume cannot exceed the overlap of their bounding boxes.
        # Skip only pairs that cannot meet the requested reporting threshold.
        overlap_bound = ((min(a.xmax, b.xmax)-max(a.xmin, b.xmin)) *
                         (min(a.ymax, b.ymax)-max(a.ymin, b.ymin)) *
                         (min(a.zmax, b.zmax)-max(a.zmin, b.zmin)))
        if overlap_bound <= tolerance:
            continue
        common = sa.intersect(sb)
        volume = common.Volume()
        if volume > tolerance:
            yield dict(a=na, b=nb, volume_mm3=volume,
                       center_mm=list(common.Center().toTuple()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('step', nargs='?', type=Path, default=ROOT/'cad_out/assembly.step')
    parser.add_argument('--prefix', default='', help='Only pairs with at least one matching component')
    parser.add_argument('--json', type=Path)
    args = parser.parse_args()
    parts = load_parts(args.step)
    invalid = [n for n, s in parts if not s.isValid() or not s.Solids()]
    print(f'Loaded {len(parts)} components; {len(invalid)} invalid', flush=True)
    hits = []
    for hit in intersections(parts, args.prefix):
        hits.append(hit)
        print(f"REVIEW {hit['volume_mm3']:.3f} mm3: {hit['a']} x {hit['b']}", flush=True)
    report = dict(source=str(args.step), sha256=hashlib.sha256(args.step.read_bytes()).hexdigest(),
                  components=len(parts), tolerance_mm3=0.05, scope_prefix=args.prefix,
                  note='Single exported pose; all overlaps require review, including hardware envelopes.',
                  invalid=invalid, overlaps=hits)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, indent=2) + '\n')
    print(f'{len(hits)} overlap pairs requiring review; {len(invalid)} invalid components')
    return int(bool(hits or invalid))


if __name__ == '__main__':
    raise SystemExit(main())
