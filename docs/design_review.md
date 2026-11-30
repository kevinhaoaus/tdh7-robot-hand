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

## 5. Force and speed budget (revised 25% nominal hold)

See `analysis/force_budget_results.md` for the regenerated calculation. At 7.4 V,
25% of 19.5 kg·cm stall is 4.875 kg·cm (0.478 N·m), below the published 5 kg·cm
rated load. The previous 35% setting exceeded that rating. Register percentage is
not a calibrated torque measurement; verify temperature and force on the actual servo.

| Quantity | Model estimate |
|---|---|
| Finger free close | 0.87 s, 31.4 mm pull, 200° spool rotation |
| Thumb free close | 0.74 s, 20.6 mm pull, 169° spool rotation |
| Finger tension, nominal hold / peak | 53 / 117 N |
| Index pad force, nominal hold / peak | 5.1 / 11.7 N |
| Two-pad tangential grip, μ=0.6 | 6.2 N nominal hold; insufficient evidence for a particular RJ45 connector |
| Thumb tip force, nominal hold | 8.7 N |
| Five servos holding, approximate | 4.1 A |

The firmware's 55% peak setting and 10-second timeout are not a validated thermal duty
cycle. Neither theoretical slip loads nor the arm's 2 kg payload establishes structural
capacity or Ethernet-removal capability.

## 6. Cost

`bom/TDH7_BOM.xlsx`: **$462.19, $37.81 under the $500 cap**, with the 2S LiPo battery and balance charger user-supplied (spec in the BOM: 2S only, ≥ 2200 mAh, ≥ 20C, XT60, fits the 138×47×25 mm bay). Buying the reference pack and charger would add ≈$58 (≈$520). The v2 tower added 13 redirect bearings, axle screws and micro springs; v1 was $491.21 but its tower routing could not be built. Excluding shipping and tax.

## 7. Spec items flagged / changed

1. **Two-finger pinch has little modeled margin:** about 1.26× against the old 500 g target at nominal hold. Do not substitute a 12 V servo/battery without rechecking torque, power, tendon loads and firmware limits.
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

## 10. Arm mounting, Fusion exchange, and UMI review (2026-11-30)

The requested direction remains a five-finger tendon hand. Seven independent actuators
are the current cost/complexity baseline; the many passive finger joints are not
independently controlled DOFs. This review adds mounting interfaces and corrects
exchange/audit issues; it does not certify a working Ethernet-unplugging hand.

### What was verified and corrected

- The original STEP reviewed before the Kit A changes had 152 components. Its forearm front, rear and cap have no
  intersections above 0.05 mm³ with any other component in the exported pose.
  This does not verify screw insertion/tool access, clearances under load, or all motion.
  The two supplied screenshots cannot be conclusively matched to named component pairs.
- Thirteen bearing/axle pairs each falsely overlapped by about 18.096 mm³ because the
  bearing models were solid discs. Added the 3 mm bores to the 12 × 4 mm bearing models
  and refreshed those components in the assembly. No printable hand geometry was removed.
- Small overlaps at housing/adjuster and housing/tool transitions also occur in the
  simplified hardware envelopes; they remain review items, not proof of a printable-part
  collision. `audit_step.py` reports overlaps without silently accepting them.
- The original hand checker samples eight poses (three with `--quick`), excludes the
  tower hardware, and treats some penetrations as grasp contact. It is not a continuous
  collision or physical tendon simulation. Earlier “full range” claims are too strong.
- Full builds now export STEP independently of rendering. Previously `--no-render`
  could leave an old STEP next to newly generated STLs.

### Mounts and Fusion workflow

`cad/mounts.py` defines two optional parts, with dimensions in `cad/params.py`:

- **GoPro connector:** a three-prong fork with a 5.3 mm M5 clearance bore, nominal
  3.0 mm tabs and 3.2 mm gaps. These are editable prototype fit assumptions, not a
  measured guarantee for the user's Frame. Use a loose M5 nut and appropriate
  thumbscrew. Check mating clearance, clamping and camera angular stability with the
  actual hardware before recording. The bridge uses the existing rear cover screws
  at palm (10, −45) and (10, +45) mm. Its 5 mm thickness requires screws 5 mm longer
  than the existing selection, while retaining the original insert engagement and
  avoiding bottoming. Other cover screw positions remain accessible in plan view.
- **Arm base plate:** 90 × 110 × 8 mm, with the four existing tower mounting holes,
  underside head counterbores and a 24 × 32 mm cable opening. The robot bolt pattern
  is deliberately blank for editing in Fusion. Choose screw lengths from the actual
  stack/insert engagement; the old stand screw length is not automatically correct.
  The plate has not undergone structural or fatigue validation.

The HERO5 Black uses its existing Frame to connect to this fork; no camera case is
included. See the [official HERO5 mounting instructions](https://gopro.com/content/dam/help/hero5-black/manuals/HERO5Black_UM_ENG_REVB_Web.pdf).
The camera itself, its sweep envelope, connector cables and optical field of view are
not modeled or clearance-validated.

`cad_out/parts/` holds newly built parts in their source coordinates; `cad_out/fusion/`
holds the split robot assembly in assembled coordinates. Import the latter at the
origin to preserve placement. In Fusion, add sketches/hole features or use direct
solid editing; create joints explicitly. Neither STEP form contains an F3D timeline.
`robot_assembly.step` removes the battery stand, so electronics and power must be
relocated on the robot. The user's 2 kg payload is a design constraint, not a measured
mass or load rating: weigh the full tool including camera, servos, wiring and adapters,
then check the selected arm's wrist moment and inertia limits as well as mass.

### Thumb and Ethernet task

The thumb carrier rotates about its base axis over 0–60°; thumb flexion has a separate
actuator. There is no independent axial twist joint, and its flexion-plane tilt is fixed
at 35°. CAD applies the rotation directly; it does not demonstrate tendon transmission,
return motion, friction, backlash or stiffness. Validate the carrier and its two drum
tendons as an isolated mechanism before claiming opposition works on hardware.

Ethernet removal requires latch depression, a stable pinch on the plug, a controlled
pull and release detection. A small latch-contact feature and measured fingertip
position/force performance need a fixture trial. Servo/spool position alone does not
measure the pose of an underactuated tendon finger under contact. Current FSR estimates
and seven normalized actuator commands do not establish this precision. More DOFs alone
would not establish it either. No Ethernet-unplugging capability is claimed here.

### UMI compatibility boundary

The [UMI paper](https://umi-gripper.github.io/umi.pdf) uses matching handheld and robot
parallel-jaw fingers/camera placement, continuous gripper width, wrist images, visual-inertial
pose tracking, and latency alignment. It includes fisheye optics and side mirrors.
Its actions are end-effector pose plus opening width; they do not label five independent
finger motions. A five-finger implementation therefore needs a measured grasp mapping
and new demonstrations or suitable additional hand-state supervision. This is an
adaptation, not an exact reproduction or a claim that existing policies transfer.

The [reference implementation](https://github.com/real-stanford/universal_manipulation_interface)
provides SLAM processing, replay-buffer generation, policy training and robot deployment.
The HERO5 connector is mechanical only: HERO5 recording/IMU extraction, live video,
lens calibration and compatibility with that software have not been tested. The paper's
robot camera setup uses HERO9; substituting HERO5 needs validation before data collection.

## 11. Actuation, controller and the supplied CREEYA Kit A

**Servo baseline:** seven STS3215-C001 7.4 V TTL bus servos. Keep one per finger
flexion (four), one thumb flexion, one thumb base swing and one spread actuator.
Each body is 45.2 × 24.7 × 35 mm and about 55 g (385 g for seven, excluding wiring
and horns). Manufacturer rated torque is 5 kg·cm versus 19.5 kg·cm stall at 7.4 V.
The 12-bit encoder measures the servo shaft; it does not measure fingertip position.
See the [manufacturer's specification](https://files.seeedstudio.com/products/Feetech/108090023_STS3215-C001_Datasheet.pdf).
No servo purchase or motor substitution was made.

**Spools:** retain radii 9 mm for the four fingers, 7 mm for thumb flexion, 6 mm for
thumb base motion and 5.5 mm for spread. Finger travel is 31.4 mm (200° at 9 mm),
so a typical 180° hobby servo is not a direct substitute. Smaller spools increase
line force but need more rotation and do not remove tendon hysteresis. At the revised
nominal hold torque the ideal finger tension is 53 N; the force model estimates
4.3 N at the index pad after its assumed routing losses and return preload.
Measure actual latch depression and unplug force on the specific cable/switch before
sizing for that task; the friction and contact geometry are not established by CAD.

**Controller:** retain the ESP32 bus controller and existing firmware for the simplest
path. Arduino IDE can program that ESP32. An Uno/Mega would need a firmware port
and a compatible half-duplex TTL bus interface; the servo signal is not hobby PWM.
A Raspberry Pi can run the host/ROS layer over USB serial to the ESP32. Do not assume
the Pi can run the reference UMI policy at the required inference rate; measure it or
use a separate GPU host. Keep the servo power supply separate from the Pi/Arduino
logic supply and share the required reference ground through the controller interface.

For a bench/arm build, use regulated 7.4 V within the selected servo's specification.
Seven servos at published 2.5 A stall total 17.5 A; a current-limited supply with around
20 A capacity is a planning allowance, not permission to pass that current through a
single servo cable or controller connector. Size fused power branches/distribution for
their actual ratings. A fully charged 2S pack is 8.4 V, above the cited rated input
range; the old direct-battery setup must not be assumed valid for this exact variant.
The existing firmware/BOM battery circuit has not been converted to a regulated system.

**Fishing line:** use low-stretch braided UHMWPE, nominal 0.6 mm / approximately
100 lb class as the existing model assumes. Verify the actual diameter, knot strength,
creep and abrasion at guides; fishing-line labels alone do not establish those values.
The existing 1.0 mm liner ID constrains line choice. Nylon monofilament's stretch would
need a different compliance/calibration budget. Pre-stretch and test the chosen knots.

**Kit A revision:** the initial fit objections below have been resolved for the
spread and series-return applications. See section 12 and the generated spring report.
The rest of section 11's controller and tendon recommendations remain applicable.

## 12. Kit A calculation and redesigned seats

The supplied dimensions support an engineering force estimate; active-coil count is
still an explicit assumption. `cad/spring_specs.py` uses the standard equation
k = G d⁴ / [8 (OD−d)³ Na], with G = 69,000 N/mm² for stainless spring wire.
[MISUMI spring design reference](https://in.misumi-ec.com/pdf/tech/mech/p2813.pdf).
The full 15-size table is in `analysis/kit_a_spring_results.md` and JSON alongside it.
Metric sizes in the user's image take precedence over the coarsely rounded inch listing.

For a 0.5 × 6 × 20 mm spring, 10–14 active coils give k = 0.231–0.324 N/mm:
1.85–2.59 N at 8 mm compression. The nominal 12-coil assumption gives 2.16 N.
This can provide a light tendon return; it cannot be called the old 8 N preload.
The model and firmware fallback preload now use the revised estimate. Positive
calculated remaining preload is not a guarantee against friction, hysteresis or derailment.

The physical changes are:

- **Spread:** two 0.3 × 4 × 15 mm springs. The existing outer palm thickness is
  preserved. Local reliefs in the frame and cover surround the larger springs and
  integral 4.8 mm slider seats. Fixed-to-moving seat spacing is 11 mm at rest and
  7.8 mm at full spread. With 9 assumed active coils, force is 0.61–1.10 N per spring.
  Estimated solid height is 3.3 mm, leaving 4.5 mm geometric margin at full stroke.
  The cover still opens to install the spring and slider together. Check return force
  against printed-guide friction; this is weaker than the former 3 N-per-spring assumption.
- **Series return:** six 0.5 × 6 × 20 mm springs inside the existing 6.4 mm sleeve bore.
  Each new sliding seat is 6.1 mm OD with a 4.6 mm spring pilot and a shallow 5.1 mm
  ferrule pocket. It bridges the 5 mm spring bore so the 4.9 mm ferrule cannot fall through.
  A 2.2 mm central hole passes the tendon. Start with a 12 mm installed spring length;
  at 4.1 mm modeled take-up the spring length becomes 16.1 mm and predicted force is
  about 1.05 N. Recheck housing insertion/cut lengths for the added seat thickness.
- **Assembly representation:** the six sleeves now use their actual hollow printed
  geometry instead of solid-cylinder envelopes, and the six new seats are included.
  Spring rates and physical strength remain estimates, not certified supplier ratings.

Both selected spring types are available in the user's kit (15 of each size; eight
springs total used). No changes to overall finger widths are required for these two
applications. The nine finger-joint shaping springs remain extension springs: a
compression-only finger mechanism has not been substituted or claimed in this revision.

Tests sweep the spread slider and spring envelopes over five positions and the series
seat over three take-up positions. Tests check solid validity, separation, coil-bind
margin, known analytical rates and agreement between the firmware and model preload.
The complete exported assembly is also re-audited separately. No physical force,
wear, buckling or cycle-life test has been performed.
