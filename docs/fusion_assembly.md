# Fusion assembly and factory servo mounts

Open [START_HERE.step](../cad_out/FusionFactoryMount/START_HERE.step) for the current arm assembly. The top-level STEP matches the audited robot assembly byte for byte. The earlier native Fusion archive predates the grooved palm pad, flared tools and spring and ferrule models. For a current native copy, import the STEP in Fusion and save a new design.

The STEP has nested components and matching folders:

```
TDH7
├── 01_Hand
│   ├── 01_Palm
│   ├── 02_Index
│   ├── 03_Middle
│   ├── 04_Ring
│   ├── 05_Little
│   └── 06_Thumb
├── 02_Forearm
│   ├── 01_Frame
│   ├── 02_Actuators
│   │   └── index, middle, ring, little, thumb_flex, thumb_abd, spread
│   └── 03_Tendon_routes
│       └── one subassembly per tendon route
└── 03_Mounts
```

Every subassembly folder has `_assembly.step`, with individual solids in `parts/`. Files retain their assembled positions in millimetres. Open the main assembly or a subassembly; inserting both duplicates geometry. Isolate and activate a component to edit it in Fusion. These are analytic imported B-reps, not native sketch history or configured motion joints. Changes made in Fusion do not feed back into the Python builders.

![Factory case mounts and rear access](img/servo_factory_mounts.png)

## Factory mounting revision

Seven ST3215 **7.4 V / 19.5 kg.cm** servos are retained. Each mounts through four factory PA2 self-tapping pilots at the rear: 20.5 mm across the case and 24.45 mm along it. Two integral crossbars per bay carry the screws. They are fastened to the case's mounting pads; no clamp bridges or silicone pads are used. Remove the unused rear idler horn, not the case-closing screws. The front recess retains a structural shoulder supporting the redirect blocks. It is an intentional solid face, not a stray surface body.

The manufacturer's shaped case replaces the rectangular envelope. `Reference_only` now contains this supplier-derived case, while the drive horn is a separate component. The exposed output spline is a separate `servo_output_shaft_<name>` component. The motor, electronics, internal gear train and unused rear horn are omitted. The linked supplier drawing is labelled SCS215; compare the delivered C001 case and accessories before printing all seven mounts. Source files and the small internal topology repair are recorded in `cad/vendor/README.txt`.

| Part / fastener | Qty | Geometry / purpose |
|---|---:|---|
| Revised front and rear frames | 1 each | Case centres corrected 1.4 mm; horn axes and tendon routes preserved |
| PA2 × 5 panhead screws | 28 | 2 mm thread diameter; 2 mm printed land, 3 mm nominal engagement in factory pilots |
| `horn_spacer` | 7 | 19.2 mm OD, 3.4 mm thick; bridges supplier horn face to adaptor |
| Revised spool adaptors | 7 | Four M3 clearance/countersunk holes on 14 mm circle |
| M3 × 8 countersunk screws | 28 | Through 2.5 mm adaptor + 3.4 mm spacer; nominal 2.1 mm horn engagement |
| M3 × 18 socket-head centre screws | 6 | Dual spools; calculated 4.15 mm shaft engagement |
| M3 × 16 socket-head centre screw | 1 | Spread spool; calculated 4.65 mm shaft engagement |

Use PA2 screws compatible with the servo manufacturer's pilots, not M2 machine screws or the small screws holding the case together. The CAD shows the PA2 screw core (1.5 mm) without its 2 mm major thread. Verify actual pilot depth, head dimensions and engagement; do not bottom a screw in the servo. Horn screws and case screws are distinct interfaces.

Install the bearing axles first, then the drive horns and cases, rear frame and PA2 screws. Route the groove-A tendon and tie its knot before attaching each adaptor and spacer. Fit the spool onto the hex boss, then its centre screw. The neutral horn angle shown is for hole alignment; calibrate servo zero after assembly. Rear screw access does not make the whole servo a slide-out cartridge: removing a servo can require opening the frame and taking off its spool.

## Shaft correction

The previous export omitted the rotating output shaft. The horn was on the supplier's drive side, but the missing spline made the assembly visually incomplete. The current STEP includes all seven exposed splines, rotated together with their horns. The shaft correction alone left the printed parts and servo orientation unchanged.

![Section through spread servo and drive connection](img/servo_shaft_section.png)

The source STEP itself contains about 1.84 mm³ overlap at each spline/horn interface. That purchased-part reference overlap is retained and reported separately; it is not evidence that printed parts interfere. Tests compare the connection to the original supplier assembly and check the shaft bore axis against the spool axis. Physical spline fit remains a supplier/bench check.

## Verification

Both [arm](../analysis/robot_step_audit.json) and [stand](../analysis/stand_step_audit.json) reports cover 240 components in a single pose. Each found zero invalid components and 16 intersections above 0.05 mm³. The raw audit exits 1 so every overlap stays visible. The release tests compare the report hashes, exact pairs and volumes within 0.01 mm³.

| Pairs | Interface | Overlap per pair | Check before assembly |
|---:|---|---:|---|
| 6 | Ribbed sleeve cup against an 8 mm barrel | 5.024 mm³ | Test the intended press fit on one actual knurl. |
| 3 | Parked barrel tools against the same knurl | 6.782 mm³ | Check grip and removal with one loose tool. |
| 7 | Servo drive horn against supplier spline | About 1.84 mm³ | Verify the supplied horn on its matching shaft. |

The 7.7 mm rib diameter represents 0.15 mm nominal radial interference with a smooth 8 mm barrel envelope. The model omits the knurl texture. Reject a fit that cracks, slips or jams. The keyed tool on the little finger extensor has clearance at its tab and at the bent housing exit. The annular series spring models represent the installed envelope. Ferrule solids show only the seated portions. Test the real sliding seat, spring travel and cable bend before crimping.

The 94 installed prints plus two loose tools account for the arm print schedule. Eight sampled hand poses found 49 distinct contact pairs and zero overlaps classified as mechanical faults. In closed poses fingers and pads can contact the palm and other digits before their commanded limits. These poses do not demonstrate achievable travel under load.

Use the top-level STEP for measurement. Standalone subassemblies and split solids undergo a further exchange conversion. A trial re-export changed the calculated housing comb volume by 0.664 mm³. For manufacturing, use the source-coordinate STEP parts or the print-oriented STLs. The checks do not establish cable access, fatigue life, load ratings or connector handling.

Rebuild with `python cad/build_all.py --robot-mount --no-render`. Reorganize an existing named assembly with `python cad/export_fusion.py --input cad_out/robot_assembly.step`.

Sources: [Waveshare supplier CAD](https://docs.waveshare.com/ST3215_Servo/Resources-And-Documents), [Feetech C001 datasheet](https://files.seeedstudio.com/products/Feetech/108090023_STS3215-C001_Datasheet.pdf).
