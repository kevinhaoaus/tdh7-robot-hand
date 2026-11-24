# TDH-7 design review (final, as built in this package)

This is the review the spec asked for before CAD, updated with everything the build itself revealed. Numbers come from `analysis/force_budget.py` (re-run it after editing `cad/params.py`).

## 1. Architecture at a glance

7 actuated DOF, all motors in the forearm tower: 4 finger flexion pairs, 1 thumb flexion pair, 1 thumb palmar abduction pair (the optional 7th DOF fits the budget), 1 finger-spread tendon. Feetech STS3215-C001 servos with dual-groove spools drive closed tendon loops through lined 4 mm housings into a fixed wrist, PTFE liners through the palm, and joint idlers in the fingers. Scale 1.2× human.

![assembly](img/assembly_iso.png)

## 2. Kinematics

| Digit | Joints | Link lengths (mm, pivot–pivot, 1.2×) | Moment arms r (mm) | Range (°) |
|---|---|---|---|---|
| Index | MCP, PIP, DIP | 50.4 / 30.0 / 25.2 | 9.0 / 6.5 / 4.5 | 90 / 100 / 75 |
| Middle | MCP, PIP, DIP | 54.0 / 33.6 / 26.4 | same | same |
| Ring | MCP, PIP, DIP | 50.4 / 32.4 / 25.2 | same | same |
| Little | MCP, PIP, DIP | 40.8 / 25.2 / 22.8 | same | same |
| Thumb | MCP, IP (+ abduction 0–60°) | 38.4 / 32.4, carrier 36 | 9.0 / 6.5; drum 8.0 | 70 / 85 |

Moment arms are identical across fingers, so all four finger spools, excursions and calibrations are the same. MCP has the largest arm (pinch force), DIP the smallest (keeps wrap grasps stable). Finger spread: one bar in the palm drives levers on the index (±15°), ring (±13°) and little (±20°) MCP yokes; the middle finger is pinned. The thumb flexion plane is fixed at 35° toward the fingers (opposed, no rotation); palmar abduction swings it from alongside the index (key pinch) to opposite the index/middle pads.

## 3. Tendon routing

Spool → redirect block (623VV bearing) → M5 barrel adjuster (tensioning screw, turned by hand through a steel M5 nut held captive in the block) → lined 4 mm housing routed up the tower front (every bend ≥ 25 mm radius, see `cad/housing_routes.py`) → ferrule pocket in the wrist plate → PTFE liner in the palm → MCP yoke → joint idlers → stopper-knot pocket in the distal phalanx. Flexor and extensor are **two separate tendon lengths** per digit, each ending in its own knot pocket on the −Y side of the fingertip (flexor in the dorsal half, extensor in the palmar half), so each has one termination at the tip and one at the spool. See `diagrams/routing_system.png`, `routing_palm.png`, `routing_finger_*.png`, `routing_thumb_abd_spread.png`.

Why housings and not bare PTFE across the wrist: the sheath ends are Bowden stops carrying the full tendon force (up to 117 N). A bare 1×2 mm PTFE tube compresses ~2% and creeps at that load, which is itself a length error; lined compressionless housing does not. PTFE stays as the liner inside every printed channel.

## 4. Antagonistic length mismatch — the chosen solution

**Primary: matched constant moment arms ("deep-U idler routing").** Each joint carries a free two-groove idler on its pivot pin. The flexor wraps the palmar side and the extensor the dorsal side at the same pitch radius r_i. The flexor is pre-wrapped w0 = range + 10° so it never loses contact through the full range, and every guide channel is aligned with its tangent line so the tendon never kinks at a guide. Result: flexor ΔL = −Σ r_i θ_i, extensor ΔL = +Σ r_i θ_i for *any* distribution of the three underactuated joints, so the loop on the dual-groove spool (equal groove radii) is length-invariant. Geometric mismatch: **0 mm** (plain guide holes would leave up to ~21 mm of slack at full curl). Because both tendons move at the same tangential speed on the idler, one rigid idler rolls without slip for both — low friction.

Supporting choices that keep it exact: tendons cross every abduction axis on the axis (y = 0, vertically separated), so finger spread does not change flexion lengths; the thumb's tendons run along its abduction axis through a hollow printed spigot; the wrist is fixed and the housings clamped, so nothing changes across the wrist.

**Secondary: series spring on the extensor branch only** (1 N/mm, pre-compressed 8 mm = 8 N, inside a windowed sleeve on the barrel adjuster). It absorbs the non-geometric residuals — flexor stretch at hold (2.6 mm), housing compression (0.5 mm), print/knot tolerance (±1 mm) — and still leaves ≥ 3.9 N on the extensor at worst case. It is on the extensor, not the flexor, so grip stiffness and position accuracy under load are not compromised. It also gives the compliance in the flexion direction (finger pushed closed while the servo holds).

**Passive shaping springs (added; not in the spec).** A closed antagonistic loop on three underactuated joints has no defined free-space posture: the motor fixes Σ r_iθ_i only. Small extension springs on dorsal leash drums at PIP and DIP fix the curl shape (rates in `params.JOINT_SPRING_K`). MCP has no spring, so it leads the closing motion and PIP/DIP follow — a good enveloping sequence.

## 5. Force and speed budget (hold cap 35% of stall, peak cap 55% for ≤ 10 s)

| Quantity | Value |
|---|---|
| Finger close time, free space | **0.89 s** (spool 200° of the 360° single-turn range) |
| Thumb close time | 0.75 s |
| Flexor tension hold / peak | 74 N / 117 N; tendon SF 2.9 / 1.8 (servo torque limit written at every boot) |
| Two-finger pad pinch | 6.5 N tip → **1.59× continuous, 2.66× peak** vs 500 g (μ = 0.6) |
| Tripod pinch | **3.2×** continuous |
| Power / cylindrical grasp | **17×** (middle phalanx unloads — normal for underactuated wraps; carried by proximal + distal contacts) |
| Thumb tip force | 11.3 N (> index 6.5 N, thumb is not the limit) |
| Current | 1.06 A/servo at hold, 5.3 A for five digits, 10 A fuse |

The pinch model is deliberately conservative (only MCP torque reacts the tip load).

## 6. Cost

`bom/TDH7_BOM.xlsx`: **$462.19, $37.81 under the $500 cap**, with the 2S LiPo battery and balance charger user-supplied (spec in the BOM: 2S only, ≥ 2200 mAh, ≥ 20C, XT60, fits the 138×47×25 mm bay). Buying the reference pack and charger would add ≈$58 (≈$520). The v2 tower added 13 redirect bearings, axle screws and micro springs; v1 was $491.21 but its tower routing could not be built. Excluding shipping and tax.

## 7. Spec items flagged / changed

1. **Two-finger pinch meets 2× only for short holds** (≤ 10 s at the peak cap); continuously 1.59×. Tripod and power meet 2× continuously. Upgrade path: STS3215 12 V (30 kg·cm, same price) + 3S battery → ≈2.6× continuous.
2. **Backdrivability**: a 1:345 gearbox is not backdrivable. Delivered instead: extensor series spring (flexion direction), servo torque limit plus firmware yield-on-load (extension direction), thermal and current derating.
3. **Shaping springs at PIP/DIP added** (Section 4).
4. **Lined housings across the wrist** instead of bare PTFE (Section 3).
5. **Spread uses one tendon + two return springs** (the spec's "linkage" option): proximal pull = spread, springs = adduct (rest state). A two-tendon version needed a redirect in the palm that collided with the bar.
6. **Third ADS1115** added: the low-voltage comparator must convert the battery channel continuously, so it cannot share a chip with an FSR.
7. **Overvoltage register**: some STS3215 lots ship with an 8.0 V input limit; firmware writes 8.5 V at boot (full 2S = 8.4 V). Verify on your units.
8. **Hardware low-voltage cutoff**: P-MOSFET latch dropped by ADS1115 #3's comparator below 6.4 V (≈ zero drain afterwards); START button to power up; `POWEROFF` command uses the same path.
9. **Fingertip FSRs** are the Alpha MF01A (FSR 402 form factor) to stay under budget; treat FSR force as a threshold/relative signal (±25% after `FSR SCALE`).
10. **Horn bolt pattern** (`SERVO["horn_bolt_circle"]`) is unverified — measure your horn and rebuild the spools.
11. **Budget: $462.19** with a user-supplied 2S LiPo and charger (see section 6).

## 8. Verification done in this package / not done

Done: every part builds and exports; parts fit the Core One bed in their print orientation; liner channels checked with boolean wall tests (≥ 0.6 mm to every other channel, insert, pin and screw in the palm; 0.85 mm between the converging thumb pair; ≥ 0.87 mm to the lug slots); hand interference audit over 8 range-of-motion poses: 0 must-fix overlaps (`cad/check_interference.py`); firmware passes a strict C++ syntax check against stub headers; the ROS 2 node compiles and its state-line parser round-trips firmware output; BOM formulas recalculated with zero errors.

Not done (needs hardware): print-fit of pins and pockets, knot/clamp holding, real friction coefficients, FSR curves, servo register behaviour on your firmware version, and the low-voltage latch on the bench. v2: the firmware spread interlock was reviewed by hand but not compiled (no toolchain on the revision machine) — compile it in PlatformIO before flashing.

## 9. v2 CAD revision (geometry robustness, interference, buildability)

**v1 problems:**
- 6 parts exported as invalid solids.
- Failed booleans were **silently skipped**, so STLs could be missing pin holes or channels with no warning.
- v1 checked only two easy poses. Across the full range of motion it had 85 overlapping part pairs.
- An independent review then found 8 defects no interference check can see: the hand could not be threaded or assembled as modelled.
- The tower's housings ran straight into the spools above them.

All of these are fixed. `python cad/check_interference.py` re-verifies the hand and exits with code 1 on any must-fix overlap. The tower has its own boolean clearance check: 0 interferences at 0.5 mm clearance.

**Robustness**
- `lib.py`: a failed boolean retries once with a fuzzy tolerance, then raises `GeometryError` naming the part. Channels are a single swept solid, with their ends extended past the faces they open into.
- `finger.py`: links are 2D side profiles with true arcs, so there are no tangent box+cylinder unions or faceted sectors. One shared `fork_cut` / `lug_end` serves every joint.
- Wall checks are boolean (feature against an inflated zone) on purpose. OCC's exact distance query on swept channels takes minutes and more than 20 GB of memory.

**Interference fixes (all digits, full range)**
| Problem in v1 | v2 change |
|---|---|
| Abduction axis 9 mm behind the MCP, inside the 10.2 mm idler rim: pin bores hit the idler pocket and tendons crossed the axis in their free span | `ABD_AXIS_SETBACK` 18 mm; pin stubs only at \|z\| ≥ 4.8; MCP positions unchanged (`MCP_X`) |
| Lug corners hit the parent at the end of flexion | lug slot radius clears the lug's full corner radius |
| Liner channels 0.08 mm from the lug-slot faces | idler 6.8 mm wide with grooves at ±1.35 mm, lugs 2.4 mm: 0.87 mm walls, cheeks unchanged |
| Palm floor in the path of the proximal phalanges, pads and MCP idlers | palm carved with each finger's swept envelope (flexion × spread, +0.6 mm) |
| Thumb carrier buried 1850–2100 mm³ in its mount | arm root moved; palm carved with the carrier's 0–60° swept envelope; bearing ears keep ≥ 97 % of a 2.5 mm ring |
| Index spread lever outside the palm wall; ring lever through the little MCP idler | palm 92 → 100 mm; all levers on one plane above the idlers, 5 mm wide |
| Phalanx pads collided at full flexion | pads stop 4 mm short of each joint zone |
| Spread could push the fingers past neutral into each other | rest = adducted against a hard stop; one-sided stroke 0–3.2 mm (0–15/13/20°) |
| Cover screws on tendon channels and through the sliding bar | screws auto-placed clear of every channel; front pair on columns through slots in the bar |
| Little flexor crossed the FSR wire channel; spread channel stopped 6 mm short of the bar | FSR channel moved into the cover; spread channel runs into the bar channel |

**Buildability fixes (from the independent CAD review)**
| Problem | v2 change |
|---|---|
| Palm liner channels overshot out of the palm: flexors up into the cover, extensors through the palmar face | channels are horizontal at both ends and arrive at the yoke's axis-crossing height |
| Yoke liner kinked 50° straight into the solid tail | circular bend (≈8.4 mm radius) from the idler tangent to horizontal, crossing the abduction axis on its line; horizontal fan behind it for the spread swing |
| Every liner channel was blind toward its idler (0.45–0.8 mm membrane) | bare-tendon bore from each liner end into the idler pocket; the liner stops on the step |
| Flexor channel broke into the PIP/DIP spring pockets | pockets keep 0.8 mm to the channel and ≥ 1.2 mm to the outer face |
| Middle lock pin went through both middle tendon paths | lock pin moved off the tendon plane |
| Fingertip clamp screw 0.0–0.16 mm from the extensor channel; curving both tendons to it self-intersected | screw removed: each tendon runs straight to its own stopper-knot pocket |
| Thumb drum grooves filled in by the carrier arm; thumb carrier could not be installed | grooves moved to the proximal end of the hub and cut after the arm; open U-saddle closed by a tongue on the cover, so the carrier drops in from above |
| Thumb flexion pair crossed the axis 2 mm off-centre after a tight S-bend | the pair enters on the abduction axis line (wrist plate widened to 100 mm) and runs straight through a hollow spigot |
| Spread return springs could not reach the bar; bar clamp sealed; front screws squeezed the bar | 2.5 mm springs in the bar plane on guide pins; roof access hole; screw columns; blind set-screw clamp |
| Top abduction pins: 2.7 mm press depth, 3.3 mm free span; yokes not captured axially | cover bosses through the bar layer: 5.6 mm press, 0.4 mm span; boss underside captures the yoke |
| Phalanges printed on their side needed supports that the print settings didn't list | phalanges print flat, palmar face down; the supports actually needed are listed |
| Verification rounds 1-2: bar could not be installed; thumb liners/drum tendons blind; drum screw heads hit the palm; DIP springs could not provide their stroke; little middle channel too tight for a liner | springs drop in with the bar (frame plateau + U-grooves); stop steps everywhere; drum tendons anchored by knots through the hub end face; leash drum r 3.75 mm; channels below a 6 mm bend radius are cut unlined |

**Tower.** The redirect blocks route every housing clear of the spools and blocks above it, with bend radius ≥ 25 mm; bearings ride on M3×12 axle screws thread-formed into the block, and each adjuster turns through a captive M5 nut; see `cad/forearm_stand.py`, `cad/housing_routes.py` and the cut-length table in the assembly guide.

**Contact, not interference.** Fingertips closing onto the palm in a fist, and digits meeting in opposition, are grasp contacts: the underactuated fingers stop on contact. Spreading curled fingers is a real collision, because past ~60 % curl the distal links sit behind the abduction axis. The firmware therefore caps spread (full up to 600 curl, zero by 750) and holds finger curl at 600 until the spread has retracted.
