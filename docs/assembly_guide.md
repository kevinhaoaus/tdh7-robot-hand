# Assembly guide

Read `docs/design_review.md` first. Right hand; "palmar" = palm side, "dorsal" = back. Tools: soldering iron with heat-set tip, 2.5/3 mm drills (cleanup only), M3 tap optional, calipers, flush cutters, small file, CA glue, a 0.3 mm stainless wire loop or dental-floss threader for pulling tendon through liners.

## 0. Before printing everything
1. Print one `idler_r6.5`, one `index_middle` and one `index_distal`. Check: a 3 mm dowel presses into the cheek holes by hand-vice and the idler and lugs spin freely on it. If either is wrong, edit `PIN_HOLE_PRESS` / `PIN_HOLE_FREE` in `cad/params.py`, rebuild, reprint. Do not drill the running fits oversize.
2. Measure your servo horn's bolt circle and hole size; set `SERVO["horn_bolt_circle"]`, `horn_bolt_d` and rebuild the spools.
3. Check one sleeve, seat, spring, ferrule and both tension tools against the purchased adjuster. Check the spacer, adaptor and screws on one actual servo. Use the [print schedule](print_settings.md) for the remaining quantities and material estimates.

## 1. Pins and inserts
- Joint pins: 3 mm dowels, length = link width − 0–2 mm: 3×20 middle MCP/PIP, 3×18 index and ring MCP/PIP, 3×16 all DIPs and the little finger, 3×20 thumb MCP and IP. A pin must engage ≥ 1.5 mm of each cheek; chamfer the ends.
- Thumb carrier distal pivot: 3×12, pressed into the distal ear from its outer face after the carrier is seated (runs in the hub's 7 mm bore).
- Abduction pins: 3×8 pressed up from the palmar face into the palm floor (flush), running in the yoke's bottom bore; 3×13 from the yoke top through the lever boss, pressed 5 mm deep into the cover boss that reaches down through the spread-bar layer (the boss underside also stops the yoke lifting). Middle-finger lock pin: 3×20 through the yoke's off-centre rear hole (beside, not through, the tendon fan) into the floor.
- Heat-set M3 inserts: palm frame (6 cover screws + 4 in the wrist face), palm cover (2 in the wrist face), forearm front plate (4 edge), rear plate (4 edge + 6 columns), stand tray (4 bosses).

## 2. Fingers (repeat ×4, then thumb)
1. Seat the FSR in the distal phalanx pad pocket (active side palmar), tail around the 1 mm recess in the +Y side face to the dorsal wire groove. Solder 28 AWG twisted pair to the tail tabs quickly (or use a crimp clip), strain-relieve with CA gel. Glue the TPU tip pad over it **after the tendons are knotted (section 5)** - the extensor knot pocket sits under the pad's side wall with a ring of CA gel at the edges only, never over the sensing area.
1a. **Liners in the phalanges, before any joint is pinned** (the idler blocks the entry afterwards): push a PTFE 2×1 liner into each lined channel from the link's proximal end, along the channel's tangent through the open lug region (bend the extensor liners slightly past the lug bridge), until it stops on the 1.4 mm step at the distal end; trim flush at the proximal end. The **little finger's middle phalanx channels are unlined** (1.6 mm bores - their 3.6 mm bend radius would kink a liner): leave them bare. Leave a pull-loop of thin wire or floss through every channel of the finger so the tendons can be drawn through after assembly. (PTFE does not bond with CA; the steps hold the liners.)
2. DIP: place the `idler_r4.5` between the distal phalanx lugs, slide the lugs into the middle phalanx fork, press the pin. The idler and the distal phalanx must swing freely 0–75°.
3. PIP: same with `idler_r6.5` between the middle phalanx lugs and the proximal fork. MCP: `idler_r9.0` between the proximal lugs and the yoke fork.
4. Shaping springs: hook a 3 mm OD extension spring (≈1 N/mm, body ≤ 8 mm for the DIPs, ≤ 14 mm for the PIPs; the leash drum is r 3.75 mm, so the spring stretches ≈6.5 mm over the PIP range and ≈4.9 mm over the DIP range) on the 1.5 mm anchor pin in the open dorsal pocket of the proximal phalanx (PIP spring) and the middle phalanx (DIP spring). Tie a 0.6 mm leash from the spring to the anchor hole on the −Y lug of the next link, lay it in the lug groove, set length so the joint is straight with ~3–4 N·mm preload (spring just stretched 1–2 mm). With no tendon, each finger must spring back straight.
5. Glue the TPU phalanx pads to the proximal and middle phalanges.

## 3. Palm
1. Liners (PTFE 2×1 mm). Palm: push one into every palm channel from the wrist face until it stops on the 1.4 mm step at the far end (trough face, spigot, drum slot); trim flush with the wrist face and put a drop of thin CA at the wrist end. Yoke: push each liner in from the tail fan until it stops on the step near the MCP idler; CA. Bare tendon spans only from each liner end to its idler groove. thumb carrier liners go in from the spigot end and stop on the step near the MCP idler. (Phalanx liners went in at step 2.1a.)
2. Press the bottom abduction pins, drop the four finger assemblies (yokes) into the trough (after the thumb, step 3), fit the middle-finger lock pin. Press 2×5 mm pins into the index, ring and little levers (the levers all sit on one plane above the MCP idlers; the pins stand up into the spread-bar slots).
3. Thumb (**before** the index finger's yoke goes in - its distal pivot pin is pressed in past where the index sits): press the redirect pins beside the thumb recess - the adduct pin 3×5 down from the split face, the abduct pin 3×8 up from the palmar face, both flush (each hole only spans its own tendon level). Drop the carrier in from above: the hollow spigot sits in the open U-saddle of the proximal ear, the hub between the ears. Press the 3×12 distal pivot pin in from the distal ear's outer face. (The cover's tongue closes the saddle in step 5.) Thread both thumb flexion tendons through the hollow spigot before the cover goes on. Assemble the thumb phalanges with their idlers on the carrier's fork. **Before dropping the carrier in:** tie a stopper knot in each abduction-drum tendon, thread it from the knot counterbore on the hub's proximal face out through its bore into its groove (adduct: groove nearest the spigot, abduct: the other), wrap each the way the guide in section 5 states, and lead the tails toward the redirect pins - the tails are fed through the drum slots and palm channels to the wrist after the carrier is seated. Leave pull-loops through both thumb flexion paths (wrist → saddle → hollow spigot → carrier channels); the tendons themselves go in during section 5.
4. Route the FSR pairs along the dorsal finger grooves (leave a 15 mm slack loop across every joint), through the palm channel to the wrist pass.
5. Place the spread bar with its two return springs (Kit A 0.3 mm wire × 4 mm OD × 15 mm compression springs, estimated 0.153 N/mm; installed seat spacing 11 mm: lay each on its guide pin and in its groove in the frame plateau, then the cover's matching groove closes over it), lever pins in their slots. The springs hold the bar against the distal stop wall of its channel: that is the rest position, fingers parallel (adducted); the spread tendon pulls it proximally (0 → full spread). Fit the cover with the top abduction pins pressed into the roof; 6 screws - 4× M3×12 rear, 2× **M3×8** front (the front pair seat in the plateau) (the front two run through printed columns that pass through slots in the bar - check the bar still slides its full 3.2 mm with the screws tight). The spread tendon's M2 clamp on the bar is reached later through the access hole in the roof. While lowering the cover, hold the bar pulled fully proximal (a 2 mm pin through the roof slot into the clamp knot pocket works) so the springs stay seated in their frame grooves; release it once the cover is down.
6. Dry-fit the 56 × 70 mm TPU palm pad with grooves facing outward. Leave 6 mm at the wrist and 6 mm at the little-finger edge of the 100 mm palm. Check that pivot pins and the thumb redirect remain clear, then bond the flat face to the frame.

## 4. Forearm tower and stand
Tower layout (v2, 236 mm tall): seven servos in two staggered columns, horns facing forward through the front plate. Each tendon leaves its spool straight up into its own **redirect block** on the plate face. It wraps a 623VV V-groove bearing on an M3×12 axle screw and is tipped forward through a 5.5 mm hole and a **captive M5 nut** into the barrel adjuster. The adjuster is turned by hand through that nut; there is no tapped seat. The lined housing starts on the adjuster (or spring sleeve), runs up in front of the spools, passes the housing comb, and enters the wrist plate vertically through a guide hole in the cap.

| Position (bottom → top) | Servo | Bus ID | Column | Spool | Groove A (horn side) / groove B |
|---|---|---|---|---|---|
| 1 (horn z ≈ 19) | index | 2 | thumb side (+Y) | R9 | flexor / extensor |
| 2 (≈ 44) | ring | 4 | little side (−Y) | R9 | flexor / extensor |
| 3 (≈ 69) | thumb_abd | 7 | thumb side | R6 | adduct / abduct |
| 4 (≈ 94) | middle | 3 | little side | R9 | flexor / extensor |
| 5 (≈ 119) | thumb_flex | 1 | thumb side | R7 | flexor / extensor |
| 6 (≈ 144) | little | 5 | little side | R9 | flexor / extensor |
| 7 (≈ 169) | spread | 6 | thumb side | R5.5, single groove | spread |

1. **Set servo IDs before assembly**, one servo at a time on the bus: thumb_flex 1, index 2, middle 3, ring 4, little 5, spread 6, thumb_abd 7 (Waveshare web app "Set New ID", or Feetech FD software through the board's serial forwarding). The IDs are unchanged from v1 but **no longer follow the tower position** (table above). Label each servo with its name.
2. Flash the firmware (`docs/software_setup.md`). For each servo: `TORQUE OFF`, rotate the horn to mid-travel, `CAL CENTER <name>`.
3. **Bearings and axles first**, in the bare front plate before any servo, spool or housing goes on (the screw insertion paths cross where spools and housings will be; with the axles in, every spool slides straight onto its horn). For each of the 13 blocks:
   - Drop a 623VV into the slot from below. An M3 0.5 mm washer each side is optional: the slot is 0.6 mm wider than the bearing per side.
   - Drive the axle screw from the head side in the table, through the bearing, into the 2.5 mm hole in the far wall. It forms its own thread: snug it, don't strip it. There are no nuts; both walls carry the load.
   - **index_ext uses an M3×12 countersunk screw (DIN 7991)**, sunk flush in the cage face so it stays out of the ring spool's slide-on path. The other 12 are M3×12 socket heads.
   - Check that the bearing spins freely. The counterbores of thumb_ext, thumb_abduct, thumb_flex and spread are 9–17 mm deep: use a long 2.5 mm hex key.

   | Head side | Blocks |
   |---|---|
   | thumb side (+Y) | index_flex, middle_ext, ring_ext, little_flex, thumb_ext\*, thumb_abduct\*, spread |
   | little side (−Y) | index_ext (countersunk), middle_flex, ring_flex, little_ext, thumb_flex, thumb_adduct |

   \* thumb_ext and thumb_abduct have their axles almost along −X (heads toward the front plate): drive them from behind the front plate, before the servos go in.

   *Maintenance:* the thumb_adduct axle is only reachable with the middle spool removed.
4. Sit the servos in the front-plate recesses in the order of the table, horns through the plate. Use the factory-mount rear frame with four PA2 mounting holes per servo; see [servo retention](fusion_assembly.md). Lay the rear plate on and drive 6× M3×8 from the front (counterbored holes) into the column inserts. Do it now: the driver path of four of them (+Y z 118, −Y z 94.5, both z 230) is crossed later by the index_flex / ring_flex housings and adjusters and the comb (*maintenance:* remove those first).
   Remove the unused rear idler horn (keep the case closed). Secure each case with four PA2×5 panhead screws through the rear crossbars into its factory mounting pilots. The printed land is 2 mm thick, leaving 3 mm nominal engagement. No clamp bridges, silicone pads or extra heat-set inserts are used.
5. **Spools (v2.3: adaptor disc + keyed spool body).** For each servo, at centre (2048):
   - Screw the `spool_adaptor` disc for that spool size to the horn with **4× M3×8 countersunk**, through one 3.4 mm `horn_spacer` (flush) on the horn bolt circle. Groove A's tendon goes through the 1.2 mm hole in the disc and is knotted in the 2 mm slot on the disc's back face **before** the disc goes on.
   - Slide the grooved spool body onto the disc's 7 mm hex boss and clamp it with **one M3 socket-head screw through the centre into the servo shaft**, replacing the horn's centre screw: M3×18 on the dual-groove spools (R9 ×4, R7 thumb_flex, R6 thumb_abd), M3×16 on the single-groove R5.5 spread spool (its head stands 1.5 mm proud). No horn screw passes through a groove any more.
   - Groove B's tendon goes through the 1.2 mm hole in the front flange and is knotted on the front face.
6. Press an M5 hex nut (8 AF × 4 mm) into the hex pocket on each of the 13 adjuster bosses. The pocket stops it turning; the housing load presses it onto the pocket floor. Keep the plate face-up until the adjusters are in so the nuts can't drop out.
7. **Tendon path through each block, and the adjusters.** The path is: spool groove tangent → 3 mm vertical bore → over the bearing → out through the 5.5 mm hole and the captive nut.
   - Pull a wire loop (or a length of floss) along that path and leave it in place. The tendon is drawn through it later (section 5).
   - Screw a barrel adjuster in by hand through the captive nut until its tip is about 4 mm short of the bearing slot (look in from below; the tip must never touch the bearing). That is mid-travel: the CAD keeps clearance for ±4 mm (±5 turns at M5×0.8).
   - On the six sleeved routes (index, middle, ring and little extensors, thumb_ext and thumb_adduct), press an `extensor_spring_sleeve` over the barrel: its ribbed cup grips the top 6 mm of the knurl, so the sleeve turns the adjuster. Put a Kit A 0.5 mm wire × 6 mm OD × 20 mm compression spring inside, then the new `spring_ferrule_seat` with its pilot down into the spring and its shallow ferrule pocket up. The ferrule rests on this seat, not directly on the spring. Set the installed spring length to 12 mm (8 mm compression, estimated 2.16 N with 12 active coils). The seat changes ferrule insertion depth; dry-fit and adjust the housing cut lengths before crimping. The flexors, thumb_abduct and spread get a plain barrel.
   - **Tensioning tools.** `tension_tool` (11 mm AF flats, ribbed bore that grips the knurled barrel; 7 unsleeved routes) and `tension_tool_sleeve` (14 mm AF, align its internal tab with the sleeve window and slide it in from the top; 6 sleeved routes). Each slips onto the housing through its 4.4 mm side slot and slides down onto the adjuster; turn it by hand or with an 11 / 14 mm open-end spanner where fingers don't fit. Print them top end down.
   - **Parked tools:** on **spread, little_flex and thumb_flex** (`tension_tool`) and **little_ext** (`tension_tool_sleeve`) the tool stays on the adjuster for good. Fit it on the housing and push it onto the adjuster **before the comb goes on** (section 5, step 2): there is too little bare housing below the comb to fit it later, or too little room for fingers. The other routes use the loose tool of each type.
8. **Arm build** — customize the blank plate to the robot flange and check cable access. Use four M3×10 through the counterbores into the tower. For the camera bridge replace the two wrist-side cover screws with the longer screws and washers listed in the BOM. Verify engagement before tightening.
   **Stand build** — use four M3×8 through the lid into the tower bottom-edge inserts. Don't fit the cap yet (section 5).
   - **Cap (when it goes on, section 5):** 4× M3×8 down into the plate top-edge inserts (an M3×10 bottoms out). Before the housings are threaded, push the six M3×30 cap-to-palm bolts up into their cap holes from below (heads under the cap; a dab of tape holds them). They are tightened later from below with a **2.5 mm ball-end hex key**, tilted about 20° outward (away from the tower centre; at (25.5, +34) tilted 19° toward the front-outer corner) through the slots in the housing comb.
   - **FSR wires:** the 10 wires drop from the wrist plate through the slot in the cap, run back in the groove under the cap, out at the cap's rear edge, down the back of the rear plate and to the arm cable exit or stand lid slot.
9. **Power and signals.** Use the [arm signal map](../diagrams/wiring_diagram.png) and [software setup](software_setup.md) to identify ports. Select and validate the regulated supply, protection, disconnect, branch wiring and voltage monitor before energizing the assembly. The stand tray provides mounting locations only. The original direct-battery wiring is superseded. See the [C001 datasheet](https://files.seeedstudio.com/products/Feetech/108090023_STS3215-C001_Datasheet.pdf) and the design review for the variant used here.

## 5. Housings and tendons
1. **Cut the 13 housings** to the table below.
   - The table uses the paths in `cad/housing_routes.py`. Add 8 mm at the wrist and 4 mm at a barrel or 7.1 mm at a sleeve to reach the sliding seat at nominal preload. Round the unrounded total up to 5 mm. Check ferrule lengths on the actual hardware.
   - Square-cut, open the liner with an awl, and put a ferrule on the adjuster end only. Label each housing.

   | Housing | Servo (position) | Path (mm) | Min bend R (mm) | Lower end | **Cut (mm)** |
   |---|---|---|---|---|---|
   | index_flex | index (1) | 201 | 28 | barrel | **215** |
   | index_ext | index (1) | 221 | 26 | sleeve | **240** |
   | ring_flex | ring (2) | 156 | 28 | barrel | **170** |
   | ring_ext | ring (2) | 166 | 29 | sleeve | **185** |
   | thumb_adduct | thumb_abd (3) | 123 | 26 | sleeve | **140** |
   | thumb_abduct | thumb_abd (3) | 140 | 40 | barrel | **155** |
   | middle_flex | middle (4) | 116 | 26 | barrel | **130** |
   | middle_ext | middle (4) | 88 | 26 | sleeve | **105** |
   | thumb_flex | thumb_flex (5) | 79 | 26 | barrel | **95** |
   | thumb_ext | thumb_flex (5) | 56 | 26 | sleeve | **75** |
   | little_flex | little (6) | 48 | 26 | barrel | **65** |
   | little_ext | little (6) | 27 | 26 | sleeve | **45** |
   | spread | spread (7) | 26 | 26 | barrel | **40** |
   | **Total** | | | | | **≈ 1.66 m** |

   If unsure, cut up to 5 mm long and trim after the dry fit in step 2. A housing that is too long bows and raises friction. One that is too short pulls its ferrule out of the pocket under load.
2. **Housings, comb and cap.**
   - Seat each housing's lower ferrule in its barrel head (or on the sliding seat inside its sleeve). On spread, little_flex, thumb_flex and little_ext, fit the parked tension tool now (section 4, step 7).
   - Push the bare upper end up through its hole in the housing comb, held loose for now. The comb holes (4.4 mm) do not pass a ferrule. Then fit the wrist-end ferrule.
   - When all 13 are in, hold the cap over the tower and feed each wrist ferrule up through the cap guide hole directly under its wrist pocket (5.2 mm holes, which do pass a ferrule).
   - Fix the comb between the cap gussets with 2× M3×10 through the gussets into the comb ends. Set the cap down and bolt it to the tower with 4× M3×8 (heads on top) into the plate top-edge inserts.
   - Check that no housing touches a spool flange or a neighbouring adjuster and that none kinks. Every route keeps a bend radius of about 26 mm or more; a housing in the wrong comb hole shows up as a kink.
3. **FSR wires.** Feed the 5 FSR pairs from the wrist-plate FSR pass down through the slot in the cap, back along the groove on the cap's underside and out at the cap's rear edge. Route them as in section 4, step 8. Connect them to the ADS1115 inputs. For the stand only, fit the lid on the tray with 4× M3×10. Do this before the hand is bolted on, because the slot sits under the wrist plate.
4. **Bolt the hand on.** Lower the wrist plate and palm onto the cap, guiding each wrist ferrule into its pocket. The six **M3×30** bolts are already in their cap holes (pushed up from below before the housings went in, section 4 step 8). Tighten each from below with a **2.5 mm ball-end hex key**, tilted about 20° outward (away from the tower centre; at (25.5, +34) tilted 19° toward the front-outer corner) through its slot in the housing comb. They go through the cap and wrist plate into the palm inserts (4 in the frame, 2 in the cover). The grip is 25 mm (3 mm of cap under the counterbore plus the 22 mm wrist plate), so an M3×30 gives 5 mm of insert engagement; an M3×35 bottoms out.
5. Pre-stretch the tendon: hang 5 kg from it for 10 min, or give it a few hard pulls. This removes most of the bedding-in stretch. Each finger and the thumb use two separate lengths of about 0.8 m; the two thumb-abduction tendons and the spread tendon use about 0.6 m each (≈ 10 m in all).
6. Thread each finger's two tendons. The flexor and extensor are separate lengths, both anchored at the fingertip.
   - **Fingertip knot:** tie a double-overhand stopper knot, pull the free end from the fingertip's −Y side pocket through its bore (flexor: dorsal pocket, extensor: palmar pocket), and seat the knot in the pocket with a drop of CA.
   - **Flexor path:** distal phalanx → DIP idler −Y groove under the bottom → middle liner → PIP idler → proximal liner → MCP idler → yoke → palm liner → wrist pocket → housing → barrel adjuster → captive nut and 5.5 mm hole → over the 623VV → down the 3 mm bore → out above its spool groove.
   - **Extensor path:** the same way along the extensor side (+Y grooves over the top).
   - Use the pull-loops left in sections 2–4. The thumb flexor/extensor pair runs the same way through the hollow spigot. Glue the tip pads on afterwards.
7. At the spool, set the servo to its default open count (`CAL DEFAULTS`, `TORQUE ON`, `POSE open`) and hold the finger straight.
   - **Flexor:** through groove A's anchor hole, wrapped so that increasing counts winds it in, with 1 turn pre-wrap.
   - **Extensor:** through groove B, wrapped the opposite way, 1 turn plus 200°.
   - Tie stopper knots (double overhand) in the knot pockets, pull taut, and CA the knots.
8. Thumb flexion is the same, on the R7 spool.
   - **Thumb abduction drum:** the two tendons are anchored by their stopper knots in the hub's end-face counterbores (section 3, step 3). With the thumb adducted (0°), each tendon runs from its knot round the **outer (+Y, thumb-edge) side** of the drum, about 215° of wrap. The adduct tendon (groove nearest the spigot) leaves over the dorsal top of the drum; the abduct tendon leaves under the palmar bottom. Each then goes straight to its 3 mm redirect pin and along its palm channel to the wrist. Wrapped the other way, the tendon cannot leave tangentially toward its pin. Over the 60° range each wrap stays at 155° or more.
   - **Thumb abduction spool:** adduct on groove A (sleeved), abduct on groove B, R6 spool.
   - **Spread:** a single tendon on the single-groove R5.5 spool, no sleeve. At the bar, feed it through the 1.6 mm cross-hole past the set screw and tie a stopper knot in the small pocket just distal of the screw. Then pinch the tendon with an M2×3 set screw driven into the blind hole from above, through the roof access slot, with the bar at rest against its stop. The slot lets the screw head travel with the bar's full stroke.
9. Go to `docs/tensioning_calibration.md`.
