# TDH-7 — tendon-driven robotic hand (7 DOF, < $500)

Parametric CadQuery design, STLs, routing and wiring diagrams, costed BOM, ESP32 firmware and a ROS 2 driver for a 1.2×-scale tendon hand with four underactuated fingers, an opposed thumb with palmar abduction, and finger spread — all motors in a forearm tower on a battery stand.

![hand](docs/img/hand_iso.png)

| Deliverable | Where |
|---|---|
| Design review, decisions, flagged spec items (v2 changes: section 9) | `docs/design_review.md` |
| 1. Parametric CAD (all key dimensions in one file; tower routing in `cad/housing_routes.py`) | `cad/params.py` → `python cad/build_all.py` |
| Interference / validity audit over the full range of motion | `python cad/check_interference.py` (exit code 1 on any must-fix overlap) |
| 2. STLs (already in print orientation) + print settings | `stl/`, `docs/print_settings.md` |
| Assembly STEP for inspection | `cad_out/assembly.step` |
| 3. BOM with part numbers, links, unit/total costs | `bom/TDH7_BOM.xlsx` (formulas), `bom/TDH7_BOM.csv` |
| 4. Tendon routing diagrams, every pair | `diagrams/routing_*.png/.svg` |
| 5. Assembly guide (incl. housing cut table and redirect-block axle/nut steps) | `docs/assembly_guide.md` |
| 6. Firmware (ESP32) + ROS 2 node, setup | `firmware/`, `ros2/tdh7_driver/`, `docs/software_setup.md` |
| 7. Tensioning and calibration procedure | `docs/tensioning_calibration.md` |
| 8. Wiring diagram | `diagrams/wiring_diagram.png/.svg` |
| Force / speed / tendon budget | `analysis/force_budget_results.md` |

Key numbers: finger close 0.89 s · grip margin vs 500 g: power 17×, tripod 3.2×, two-finger pinch 1.59× continuous / 2.66× peak · tendon safety factor 2.9 at hold · spread 0–3.2 mm one-sided stroke (0–15/13/20°) · palm 100 mm wide · forearm tower 236 mm, 13 lined housings (≈ 1.6 m, bend radius ≥ 26 mm) · **BOM $462.19, $37.81 under the $500 cap** (battery and charger user-supplied; v1: $491.21)

**What changed in version 2** (details and the v1 → v2 interference table: `docs/design_review.md` section 9):
- CAD robustness: failed booleans now raise instead of being skipped silently, every STL is one valid solid, and `cad/check_interference.py` sweeps the full range of motion.
- Hand: palm 92 → 100 mm. The abduction axis moved behind the MCP idlers. Idlers are 6.8 mm wide. Spread is now one-sided (rest = adducted against a stop) with 2.5 mm return springs. Cover screws are placed clear of every channel. The fingertip M2 clamp screws are gone: flexor and extensor are two separate tendons, each ending in a stopper-knot pocket in the fingertip.
- Forearm tower: 210 → 236 mm, new servo order (bottom to top: index, ring, thumb_abd, middle, thumb_flex, little, spread; bus IDs unchanged). The M5 brackets are replaced by one redirect block per tendon: a 623VV bearing on a thread-formed M3×12 axle, and a captive M5 nut that the barrel adjuster is turned through by hand (no tapped seats, no M3 nuts). The cap is 104 mm wide with one guide hole per housing and an FSR cable slot. A single housing comb has access holes for the six M3×30 hand bolts, and the wrist plate is 100 mm wide.

Rebuild everything after editing parameters. On Windows, set `PYTHONUTF8=1` first (PowerShell `$env:PYTHONUTF8=1`, cmd `set PYTHONUTF8=1`): the scripts print and write non-ASCII text (×, ≈, °) and fail under the default code page.
```
pip install cadquery openpyxl matplotlib
python analysis/force_budget.py
python cad/build_all.py              # STLs, print table, renders, STEP
python cad/check_interference.py     # full sweep ~10 min; --quick = 3 poses ~3 min
python diagrams/make_diagrams.py
python bom/make_bom.py
```
