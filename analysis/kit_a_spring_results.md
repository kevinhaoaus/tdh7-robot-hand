# Kit A spring estimates

Metric wire/OD/free lengths come from the supplied product image. The inch values are rounded.
G = 69,000 N/mm²; k = G d⁴ / [8 (OD−d)³ Na]; force F = k × compression.
Source: https://in.misumi-ec.com/pdf/tech/mech/p2813.pdf

**Active-coil counts below are illustrative estimates, not manufacturer specifications.**
Free lengths do not determine coil count. The estimates use 6/9/12/15/18 active coils for
10/15/20/25/30 mm lengths, and two inactive end coils for estimated solid height.
Elastic rate calculations do not certify wire stress, fatigue life, buckling or friction.

| Wire × OD × free length (mm) | Assumed active coils | k (N/mm) | F at 5 mm (N) | Estimated solid height (mm) |
|---|---:|---:|---:|---:|
| 0.3 × 4 × 10 | 6 | 0.230 | 1.15 | 2.4 |
| 0.3 × 4 × 15 | 9 | 0.153 | 0.77 | 3.3 |
| 0.3 × 4 × 20 | 12 | 0.115 | 0.57 | 4.2 |
| 0.3 × 4 × 25 | 15 | 0.092 | 0.46 | 5.1 |
| 0.3 × 4 × 30 | 18 | 0.077 | 0.38 | 6.0 |
| 0.4 × 5 × 10 | 6 | 0.378 | 1.89 | 3.2 |
| 0.4 × 5 × 15 | 9 | 0.252 | 1.26 | 4.4 |
| 0.4 × 5 × 20 | 12 | 0.189 | 0.95 | 5.6 |
| 0.4 × 5 × 25 | 15 | 0.151 | 0.76 | 6.8 |
| 0.4 × 5 × 30 | 18 | 0.126 | 0.63 | 8.0 |
| 0.5 × 6 × 10 | 6 | 0.540 | 2.70 | 4.0 |
| 0.5 × 6 × 15 | 9 | 0.360 | 1.80 | 5.5 |
| 0.5 × 6 × 20 | 12 | 0.270 | 1.35 | 7.0 |
| 0.5 × 6 × 25 | 15 | 0.216 | 1.08 | 8.5 |
| 0.5 × 6 × 30 | 18 | 0.180 | 0.90 | 10.0 |

## Selected interfaces

- Spread: two 0.3 × 4 × 15 mm springs, 11 mm installed seat spacing, 4 mm preload compression.
  At full 3.2 mm spread, spring length is 7.8 mm. Estimated force per spring: 0.61–1.10 N.
  Estimated solid height 3.3 mm; 4.5 mm geometric margin at full stroke.
- Series return: six 0.5 × 6 × 20 mm springs, 12 mm installed length (8 mm compression).
  Estimated preload 2.16 N, falling to 1.05 N after 4.1 mm modeled take-up.
  A separate flanged seat supports the 4.9 mm ferrule on the 5 mm spring bore.
  This intentionally replaces the old arbitrary 8 N preload assumption; it is not an 8 N spring.
- The nine finger joint shaping springs remain extension springs in this revision.
  The spread/series redesign does not claim a compression-only hand.

## Sensitivity: 0.5 × 6 × 20 mm

| Active coils | k (N/mm) | Force at 8 mm (N) |
|---:|---:|---:|
| 10 | 0.324 | 2.59 |
| 12 | 0.270 | 2.16 |
| 14 | 0.231 | 1.85 |

Coil count can be obtained by counting a sample; two closed end turns are typically inactive.
Measure force at two compressions to validate k. The new spread return is weaker than the old
3 N-per-spring assumption: verify return through the full slider stroke against real friction.
The series spring also supplies less return tension: confirm no slack across motion and contact.
