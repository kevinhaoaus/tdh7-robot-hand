# Tensioning and calibration

Firmware commands are in `HELP`; all values here are also in `cad/params.py` / firmware constants.

## 1. Pretension (per pair, torque OFF unless stated)
| Item | Value | How to check |
|---|---|---|
| Extensor series spring pre-compression | **8 mm** (12 mm installed length; ≈2.16 N using estimated 0.270 N/mm Kit A rate), starting range 7–9 mm | read the spring length through the sleeve window (2 mm graduations) |
| Flexor | balanced against the extensor: finger rests straight, no visible slack anywhere, ~2.16 N (estimated) | turn the flexor barrel out until the finger is just held straight and the extensor spring sits at 8 mm |
| Thumb abduction | adduct side has the spring sleeve, 8 mm | thumb rests against the adduction stop |
| Spread | tendon just taut with the bar against the return springs (bar at its distal stop) | fingers adducted, no slack |
| Joint shaping springs | 1–2 mm stretch at full extension | finger springs back straight with tendons slack |

Barrel adjusters are M5×0.8: one full turn = 0.8 mm of tendon. Lock the nuts after setting.

## 2. Zeroing joint positions
1. `TORQUE OFF`, `CAL DEFAULTS`, then for each actuator at mid-travel `CAL CENTER <name>` (done once at assembly; repeat only if a spool is removed).
2. `TORQUE ON`, `CAL AUTO all`. `CAL AUTO` is refused while torque is OFF or while a grasp is active (`RELEASE` first). Each actuator creeps toward open at 22% torque until the load rises (finger straight on its extension stop), then toward closed (full curl or object-free closure). It stores both with a 2% margin and returns to open before the next actuator starts.
   - **Spread**: before index, ring or little is calibrated, the spread is pulled in automatically (fingers curl fully during CAL). `CAL AUTO spread` on its own needs index, ring and little open (≤ 600).
   - **Rejected spans**: a span under 300 counts (≈ 26°), or one in the wrong direction, is rejected (`ERR CAL <name>: span ... implausible`) and not stored. A failed actuator keeps its old values.
   - **Output**: the run ends with `OK CAL AUTO n/n` or `ERR CAL AUTO k/n ok`. Send `x` to abort.
   - **Expected spans**: fingers ≈ 200° of spool, thumb ≈ 169°, abduction ≈ 80°, spread ≈ 67°. A span near 360° means the spool was not centred: redo `CAL CENTER`.
   - **`JOG` during setup**: `JOG` follows the spread interlock too. If a finger `JOG` is refused, `JOG spread` toward open first.
3. `CAL SHOW`, try `POSE open`, `POSE fist`, `POSE point`, `POSE count3`, then `CAL SAVE`.
4. Optional manual trim: `CAL SET <name> <open> <closed>` then `CAL SAVE`.

## 3. Force thresholds
1. No contact: `FSR TARE`.
2. Scale each pad (`FSR SCALE <0-4> <N>`, 0 = thumb … 4 = little): rest a known weight centred on the pad (e.g. 200 g = 1.96 N, hand turned so the pad faces up), run the command while loaded, `CAL SAVE`. Expect ±25% after scaling; FSRs are a threshold signal, not a load cell.
3. Grasp force: `GRASP power 4`, `GRASP pinch 3`, `GRASP tripod 4` (N per pad, 0.5–12). Start low. Contact is detected by FSR > 0.3 N or servo load > 18%; the finger then squeezes slowly until the pad force or the tension-equivalent target is reached and holds at the 25% torque cap. Over-squeeze (pad > 1.6× target) backs off automatically.
4. Built-in protections (firmware constants):
   - **Torque caps**: 25% continuous, 55% peak for ≤ 10 s. The servo EEPROM max torque is also set to 55%, so a servo that power-cycles comes back capped.
   - **Thermal**: torque derated to 25% at 60 °C until the servo is below 55 °C. At 68 °C torque goes off and the fault is latched: once the servo is below 60 °C, send `CLEAR FAULT`, then `TORQUE ON`.
   - **Current**: derated to 25% after > 1.8 A for 1 s; restored after 5 s below 1.8 A.
   - **Battery**: warning at 7.0 V, grasp released at 6.8 V, hardware latch off below 6.4 V. There is no re-arm: press START after charging.

## 4. Re-tensioning after wear-in
UHMWPE beds in and knots creep. Check after the first 2 h of cycling, after 10 h, then monthly:
1. Torque OFF, finger straight. Read the extensor spring: if < 6 mm (slack appearing on the extensor side), turn that pair's **flexor** barrel out ½ turn (0.4 mm) at a time back to 8 mm.
2. If the barrel runs out of travel (< 1 turn left), retie at the spool with one fewer wrap.
3. After any change: `TORQUE ON`, `CAL AUTO <name>`, `CAL SAVE`.
4. Inspect tendon at the idlers and the fingertip knot pockets for fuzzing; replace a tendon (~$1) at the first broken strand.
