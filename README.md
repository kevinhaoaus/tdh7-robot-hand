# TDH-7 — tendon-driven robotic hand (7 DOF, < $500)

Parametric CadQuery design, STLs, routing and wiring diagrams, costed BOM, ESP32 firmware and a ROS 2 driver for a 1.2×-scale tendon hand with four underactuated fingers, an opposed thumb with palmar abduction, and finger spread — all motors in a forearm tower on a battery stand.

![hand](docs/img/hand_iso.png)

| Deliverable | Where |
|---|---|
| Design review, decisions, flagged spec items (v2 changes: section 9) | `docs/design_review.md` |
| 1. Parametric CAD (all key dimensions in one file; tower routing in `cad/housing_routes.py`) | `cad/params.py` → `python cad/build_all.py` |
| Sampled hand pose audit (excludes tower and fasteners) | `python cad/check_interference.py` (exit code 1 on any must-fix overlap) |
| Exported assembly audit, including tower hardware | `python cad/audit_step.py cad_out/robot_assembly.step --json analysis/robot_step_audit.json` (single pose; overlaps require review) |
| Fusion-editable individual STEP solids | `cad_out/fusion/`; new source builds also write `cad_out/parts/` |
| GoPro connector + blank arm adapter | `cad_out/parts/gopro_connector.step`, `cad_out/parts/arm_base_plate.step`; assembled in `cad_out/robot_assembly.step` |
| 2. STLs (already in print orientation) + print settings | `stl/`, `docs/print_settings.md` |
| Assembly STEP for inspection | `cad_out/assembly.step` |
| 3. BOM with part numbers, links, unit/total costs | `bom/TDH7_BOM.xlsx` (formulas), `bom/TDH7_BOM.csv` |
| 4. Tendon routing diagrams, every pair | `diagrams/routing_*.png/.svg` |
| 5. Assembly guide (incl. housing cut table and redirect-block axle/nut steps) | `docs/assembly_guide.md` |
| 6. Firmware (ESP32) + ROS 2 node, setup | `firmware/`, `ros2/tdh7_driver/`, `docs/software_setup.md` |
| 7. Tensioning and calibration procedure | `docs/tensioning_calibration.md` |
| 8. Wiring diagram | `diagrams/wiring_diagram.png/.svg` |
| Force / speed / tendon budget | `analysis/force_budget_results.md` |

Model estimates at the revised 25% hold setting: finger close 0.87 s · index pad normal force 5.1 N · two-pad friction capacity about 6.2 N at μ=0.6 · palm 100 mm wide · forearm tower 236 mm. These are not measured task or structural ratings. The historical BOM estimate was $462.19, excluding user-supplied battery/charger; new mounts, power arrangements and current prices require re-costing.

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

For an arm-mounted build use `python cad/build_all.py --robot-mount --no-render`.
This exports `cad_out/robot_assembly.step`, replacing the battery stand with a blank
robot adapter plate and adding a three-prong GoPro connector. It does not overwrite
the stand assembly. Full builds export STEP even with `--no-render`.
Use `python cad/export_fusion.py --input cad_out/robot_assembly.step` to split the
assembly into named STEP files at their assembled positions. Import as solids in
Fusion; STEP does not include native sketches, joints, or a Fusion feature timeline.
See `docs/design_review.md` section 10 for fit assumptions and unresolved limits.

Kit A spring revision: the spread frame/cover/bar now accept two 0.3 × 4 × 15 mm
compression springs. Six 0.5 × 6 × 20 mm series springs use new sliding ferrule seats.
See [calculated rates and assumptions](analysis/kit_a_spring_results.md). The nine
finger shaping springs remain extension springs. Reprint the revised palm frame,
cover, spread bar, six spring seats and six corrected spring sleeves together.
The old spring lines in the historical BOM are superseded by one supplied Kit A;
its screenshot price is $11.91, not a fresh supplier quotation.
