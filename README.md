# TDH-7 — tendon-driven robotic hand (7 actuators)

Parametric CadQuery design, STLs, routing and wiring diagrams, costed BOM, ESP32 firmware and a ROS 2 driver for a 1.2×-scale tendon hand with four underactuated fingers, an opposed thumb with palmar abduction, and finger spread — all motors in a forearm tower with a choice of arm plate or stand.

<img src="docs/img/hand_iso.png" height="430" alt="Hand with grooved TPU palm pad"> <img src="docs/img/assembly_iso.png" height="430" alt="Arm-mounted hand and tendon tower">

## Build from the current release

Open the [nested arm assembly](cad_out/FusionFactoryMount/START_HERE.step) or the [stand assembly](cad_out/assembly.step). Use the [print schedule](docs/print_settings.md) and [BOM](bom/TDH7_BOM.xlsx) for your chosen mount. Each build needs 96 prints including two loose tensioning tools. The arm plate needs your robot's flange pattern. The battery stand is a mechanical option with an unfinished power design.

The updated palm pad leaves the thumb and finger pivots accessible. Both tension tools have flared exits and the parked sleeve tool engages its window. The assembly includes the seven factory servo mounts and shafts, six series spring envelopes and 26 ferrule ends. See the [fit checks and remaining risks](docs/fusion_assembly.md#verification) before printing the full set.

| Deliverable | Where |
|---|---|
| Design review, decisions, flagged spec items (v2 changes: section 9) | `docs/design_review.md` |
| 1. Parametric CAD (all key dimensions in one file; tower routing in `cad/housing_routes.py`) | `cad/params.py` → `python cad/build_all.py` |
| Sampled hand pose audit (excludes tower and fasteners) | `python cad/check_interference.py` (exit code 1 on any must-fix overlap) |
| Exported assembly audit, including tower hardware | `python cad/audit_step.py cad_out/robot_assembly.step --json analysis/robot_step_audit.json` (single pose; overlaps require review) |
| Hierarchical Fusion assembly + finger/actuator subassemblies | `cad_out/FusionFactoryMount/START_HERE.step`; [editing guide](docs/fusion_assembly.md) |
| GoPro connector + blank arm adapter | `cad_out/parts/gopro_connector.step`, `cad_out/parts/arm_base_plate.step`; assembled in `cad_out/robot_assembly.step` |
| 2. STLs (already in print orientation) + print settings | `stl/`, `docs/print_settings.md` |
| Assembly STEP for inspection | `cad_out/assembly.step` |
| 3. Updated purchase BOM + printed-parts schedule | `bom/TDH7_BOM.xlsx` (formulas), `bom/TDH7_BOM.csv`; missing quotes are marked |
| 4. Tendon routing diagrams, every pair | `diagrams/routing_*.png/.svg` |
| 5. Assembly guide (incl. housing cut table and redirect-block axle/nut steps) | `docs/assembly_guide.md` |
| 6. Firmware (ESP32) + ROS 2 node, setup | `firmware/`, `ros2/tdh7_driver/`, `docs/software_setup.md` |
| 7. Tensioning and calibration procedure | `docs/tensioning_calibration.md` |
| 8. Arm power plan and firmware signal map | `diagrams/wiring_diagram.png/.svg` |
| Force / speed / tendon budget | `analysis/force_budget_results.md` |

Model estimates at the revised 25% hold setting: finger close 0.87 s · index pad normal force 5.1 N · two-pad friction capacity about 6.2 N at μ=0.6 · palm 100 mm wide · forearm tower 236 mm. These are not measured task or structural ratings. See the budget below for the arm build.

**What changed in version 2** (details and the v1 → v2 interference table: `docs/design_review.md` section 9):
- CAD robustness: failed booleans now raise instead of being skipped silently, every STL is one valid solid, and `cad/check_interference.py` samples eight hand poses.
- Hand: palm 92 → 100 mm. The abduction axis moved behind the MCP idlers. Idlers are 6.8 mm wide. Spread is now one-sided (rest = adducted against a stop) with 2.5 mm return springs. Cover screws are placed clear of every channel. The fingertip M2 clamp screws are gone: flexor and extensor are two separate tendons, each ending in a stopper-knot pocket in the fingertip.
- Forearm tower: 210 → 236 mm, new servo order (bottom to top: index, ring, thumb_abd, middle, thumb_flex, little, spread; bus IDs unchanged). The M5 brackets are replaced by one redirect block per tendon: a 623VV bearing on a thread-formed M3×12 axle, and a captive M5 nut that the barrel adjuster is turned through by hand (no tapped seats, no M3 nuts). The cap is 104 mm wide with one guide hole per housing and an FSR cable slot. A single housing comb has access holes for the six M3×30 hand bolts, and the wrist plate is 100 mm wide.

Rebuild everything after editing parameters. On Windows, set `PYTHONUTF8=1` first (PowerShell `$env:PYTHONUTF8=1`, cmd `set PYTHONUTF8=1`): the scripts print and write non-ASCII text (×, ≈, °) and fail under the default code page.
```
pip install "cadquery==2.8.0" trimesh scipy matplotlib pillow numba
python analysis/force_budget.py
python cad/build_all.py --both       # both assemblies, STLs, print table and previews
python cad/check_interference.py     # full sweep ~10 min; --quick = 3 poses ~3 min
python diagrams/make_diagrams.py
python bom/make_bom.py
# Each raw audit exits 1 on any overlap, including the 16 documented contacts.
python cad/audit_step.py cad_out/robot_assembly.step --json analysis/robot_step_audit.json
python cad/audit_step.py cad_out/assembly.step --json analysis/stand_step_audit.json
python -m unittest discover -s tests -v
```

For an arm-mounted build use `python cad/build_all.py --robot-mount --no-render`.
This exports `cad_out/robot_assembly.step`, replacing the battery stand with a blank
robot adapter plate and adding a three-prong GoPro connector. It does not overwrite
the stand assembly. Full builds export STEP even with `--no-render`.
The arm build also writes `cad_out/FusionFactoryMount/START_HERE.step`, with nested
hand/finger/thumb, actuator, tendon-route and mount components. Each subfolder
contains a subassembly STEP and individual parts. To reorganize an existing STEP,
run `python cad/export_fusion.py --input cad_out/robot_assembly.step`.
See [the Fusion guide](docs/fusion_assembly.md) for editing and the four factory mounting screws per servo. Imported solids do not include native sketches or motion joints.
See `docs/design_review.md` section 10 for fit assumptions and unresolved limits.

Kit A spring revision: the spread frame/cover/bar now accept two 0.3 × 4 × 15 mm
compression springs. Six 0.5 × 6 × 20 mm series springs use new sliding ferrule seats.
See [calculated rates and assumptions](analysis/kit_a_spring_results.md). The nine
finger shaping springs remain extension springs. Reprint the revised palm frame,
cover, spread bar, six spring seats and six corrected spring sleeves together.
The BOM now includes one supplied Kit A at the screenshot price of $11.91.
It includes factory servo screws, horn spacers, camera/base hardware and a printed-parts schedule. Budget scope excludes GoPro and filament. Priced estimates total $357.17. Ten unquoted lines have $176 in allowances. With the $40 shipping and tax reserve, **planned spend is $573.17**, leaving $26.83 under the $600 cap. This is a planning estimate, not a complete vendor quote. Optional stand parts default to quantity zero.

Enter unit prices in column F. A numeric price, including zero, replaces the fallback in K. Column L shows the allowance still applied. The cost plan shows INCOMPLETE if a required item has neither a price nor an allowance.

### Shopping on Taobao

Open column I of the [workbook](bom/TDH7_BOM.xlsx) or the Link column of the [CSV](bom/TDH7_BOM.csv). Each row identifies a Taobao item or a Chinese search. The **Taobao** tab groups components by BOM number and includes backup searches, selection notes and sources. For bundled rows, enter the combined cost once on the BOM. The CSV includes the primary link and selection note for each purchase row.

The links were researched on 17 December 2026 using published parts lists and indexed product catalogs. Item pages may offer several variants. Check stock, pack size, shipping and price before ordering. Confirm the 7.4 V C001 servo, the 3 × 12 × 4 mm V-groove bearing and the servo connector pinout. Power distribution and the robot flange still need design decisions. The USD figures above remain historical estimates.

The main links live in `bom/bom_items.json`. In `bom/taobao.json`, the first entry for each item gives its search terms and selection notes. Later entries cover individual components or alternatives. Keep the primary search URL in sync when editing search-only rows.

For persistent edits use `bom/bom_items.json` and `bom/budget_allowances.json` (USD per purchase unit). Regenerating overwrites workbook edits. Printed quantities and mass estimates come from `docs/parts.json` via the CAD catalog. `python bom/make_bom.py` rebuilds the CSV and workbook
using Artifact Tool (available in the Codex runtime; outside it, set
`TDH7_NODE_MODULES` to a node_modules directory containing `@oai/artifact-tool`).
The delivered XLSX works directly in Excel without that build dependency.
