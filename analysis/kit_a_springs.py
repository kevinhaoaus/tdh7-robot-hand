"""Estimate Kit A rates/forces; active-coil counts are assumptions, not measurements."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'cad'))
from spring_specs import KIT_A, CompressionSpring, SPREAD, SERIES
import params as P


def main():
    lines = ['# Kit A spring estimates', '',
             'Metric wire/OD/free lengths come from the supplied product image. The inch values are rounded.',
             'G = 69,000 N/mm²; k = G d⁴ / [8 (OD−d)³ Na]; force F = k × compression.',
             'Source: https://in.misumi-ec.com/pdf/tech/mech/p2813.pdf', '',
             '**Active-coil counts below are illustrative estimates, not manufacturer specifications.**',
             'Free lengths do not determine coil count. The estimates use 6/9/12/15/18 active coils for',
             '10/15/20/25/30 mm lengths, and two inactive end coils for estimated solid height.',
             'Elastic rate calculations do not certify wire stress, fatigue life, buckling or friction.', '',
             '| Wire × OD × free length (mm) | Assumed active coils | k (N/mm) | F at 5 mm (N) | Estimated solid height (mm) |',
             '|---|---:|---:|---:|---:|']
    data = []
    for s in KIT_A:
        row = dict(wire_mm=s.wire, od_mm=s.od, free_length_mm=s.free_length,
                   assumed_active_coils=s.active_coils, estimated_rate_n_mm=s.rate,
                   force_at_5mm_n=s.force(5), estimated_solid_height_mm=s.estimated_solid_length)
        data.append(row)
        lines.append(f'| {s.wire:g} × {s.od:g} × {s.free_length:g} | {s.active_coils:g} | {s.rate:.3f} | {s.force(5):.2f} | {s.estimated_solid_length:.1f} |')
    lines += ['', '## Selected interfaces', '',
              f'- Spread: two 0.3 × 4 × 15 mm springs, 11 mm installed seat spacing, 4 mm preload compression.',
              f'  At full 3.2 mm spread, spring length is 7.8 mm. Estimated force per spring: {SPREAD.force(4):.2f}–{SPREAD.force(7.2):.2f} N.',
              f'  Estimated solid height {SPREAD.estimated_solid_length:.1f} mm; {15-7.2-SPREAD.estimated_solid_length:.1f} mm geometric margin at full stroke.',
              f'- Series return: six 0.5 × 6 × 20 mm springs, 12 mm installed length (8 mm compression).',
              f'  Estimated preload {SERIES.force(8):.2f} N, falling to {SERIES.force(8-4.1):.2f} N after 4.1 mm modeled take-up.',
              '  A separate flanged seat supports the 4.9 mm ferrule on the 5 mm spring bore.',
              '  This intentionally replaces the old arbitrary 8 N preload assumption; it is not an 8 N spring.',
              '- The nine finger joint shaping springs remain extension springs in this revision.',
              '  The spread/series redesign does not claim a compression-only hand.', '',
              '## Sensitivity: 0.5 × 6 × 20 mm', '',
              '| Active coils | k (N/mm) | Force at 8 mm (N) |', '|---:|---:|---:|']
    for n in (10, 12, 14):
        s = CompressionSpring(.5, 6, 20, n)
        lines.append(f'| {n} | {s.rate:.3f} | {s.force(8):.2f} |')
    lines += ['', 'Coil count can be obtained by counting a sample; two closed end turns are typically inactive.',
              'Measure force at two compressions to validate k. The new spread return is weaker than the old',
              '3 N-per-spring assumption: verify return through the full slider stroke against real friction.',
              'The series spring also supplies less return tension: confirm no slack across motion and contact.', '']
    (ROOT/'analysis/kit_a_spring_results.md').write_text('\n'.join(lines))
    (ROOT/'analysis/kit_a_spring_results.json').write_text(json.dumps(data, indent=2)+'\n')
    print('\n'.join(lines))


if __name__ == '__main__':
    main()
