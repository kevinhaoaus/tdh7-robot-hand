"""
TOP-LEVEL PARAMETERS — Tendon-driven hand ("TDH-7")
====================================================
Every CAD part, the force budget and the routing diagrams read from this file.
Units: mm, degrees, N unless stated. Edit here, then run `python cad/build_all.py`.

Conventions
-----------
Finger local frame: +X distal along the finger, +Z dorsal (back of hand), +Y lateral.
Joint angles: 0 = straight, positive = flexion (toward palm).
"""

# ---------------------------------------------------------------- global scale
SCALE = 1.20                 # x human hand. 1.2 gives room for 2 mm liners and 3 mm pins

# ---------------------------------------------------------------- printing / fits (0.4 mm nozzle, PETG)
NOZZLE = 0.40
LAYER = 0.20
PIN_D = 3.0                  # steel dowel pins, h6/m6 3 mm
PIN_HOLE_PRESS = 2.95        # holes the pin is pressed into (cheeks)  - FDM prints ~0.1 under
PIN_HOLE_FREE = 3.35         # holes that rotate on the pin (lugs, idlers)
SLIDE_GAP = 0.30             # per-face gap between parts that slide past each other
FIT_GAP = 0.20               # per-face gap for snug assembly fits (servo pockets, inserts)
M3_CLEAR = 3.4
M3_TAP = 2.5                 # tap drill for M3 thread-forming into PETG
M3_INSERT_D = 4.0            # heat-set insert bore (M3 x 5.7 short inserts, OD ~4.6)
M3_INSERT_L = 5.0
M2_CLEAR = 2.4
M2_TAP = 1.7

# ---------------------------------------------------------------- tendons / liners / housings
TENDON_D = 0.60              # 8-strand UHMWPE braid, ~100 lb class
TENDON_RATED_N = 445.0       # nominal rating (100 lb)
TENDON_KNOT_EFF = 0.60       # knots / wraps
TENDON_DERATE = 0.80         # braided-line ratings run optimistic
TENDON_STRAIN_AT_HOLD = 0.005   # after pre-stretch (see calibration doc)
LINER_OD, LINER_ID = 2.0, 1.0   # PTFE tube used inside printed parts
LINER_CHANNEL_D = 2.35          # printed channel that receives the liner
BARE_CHANNEL_D = 1.4            # channel for bare tendon (short runs)
HOUSING_OD = 4.0             # 4 mm lined shift/brake cable housing (forearm -> wrist)
HOUSING_FERRULE_OD = 4.9
HOUSING_TOTAL_BEND_DEG = 135 # cumulative bend of the worst housing run (v2 tower: ring_ext 134 deg, from housing_routes)
HOUSING_COMPRESSION = 0.5    # mm at hold tension over ~300 mm
PALM_BEND_DEG = 60           # liner bends inside palm, worst finger
FLEXOR_PATH_LEN = 520.0      # spool -> fingertip, longest finger
ROUTING_TOL = 1.0            # +- mm, print + knot placement

# ---------------------------------------------------------------- finger kinematics
# Phalanx pivot-to-pivot lengths at SCALE 1.0 (proximal, middle, distal pivot-to-tip)
FINGER_LEN = {
    "index":  (42.0, 25.0, 21.0),
    "middle": (45.0, 28.0, 22.0),
    "ring":   (42.0, 27.0, 21.0),
    "little": (34.0, 21.0, 19.0),
}
FINGER_WIDTH = {"index": 16.5, "middle": 17.0, "ring": 16.5, "little": 14.5}   # at scale 1.0
THICK_RATIO = 0.95           # phalanx thickness / width
DIST_TAPER = (1.00, 0.95, 0.90)

# Constant moment arms (tendon centreline radius on the joint idler). SAME for flexor and
# extensor at each joint -> loop length is invariant for ANY joint distribution.
R_MOMENT = (9.0, 6.5, 4.5)          # MCP, PIP, DIP (MCP largest: pinch force; DIP smallest: grasp stability)
FINGER_RANGE_DEG = (90, 100, 75)    # flexion range
WRAP_W0_DEG = tuple(a + 10 for a in FINGER_RANGE_DEG)  # deep-U pre-wrap = range + 10 deg
IDLER_FLANGE = 0.9           # groove wall height above tendon centre
LUG_W = 2.4                  # lug thickness of the distal link (each side of idler)
JOINT_SIDE_GAP = 0.25        # per-face side gap idler/lug/cheek
GUIDE_STANDOFF = 1.6         # liner end sits this far outside the idler flange
PAD_JOINT_CLEAR = 4.0        # phalanx pads stop this far from the joint clearance zones
TIP_KNOT_SKIN = 1.8          # fingertip: material between a stopper-knot pocket and the dorsal face / FSR pocket
TIP_KNOT_POCKET = (3.0, 2.8) # knot pocket size (x, z); opens on the -Y side face
MIN_WALL = 0.8               # minimum wall between internal features (2 perimeters, 0.4 nozzle)
YOKE_TAIL = 6.5              # yoke length behind the abduction axis
SPREAD_LEVER_T = 2.4         # spread lever thickness
SPREAD_LEVER_W = 5.0          # lever width (v1: 7.0 - the ring lever swept into the little lever boss)
SPREAD_LEVER_TIP = 2.5       # lever material beyond the pin centre
SPREAD_LEVER_Z0 = 10.8       # lever underside above the finger centreline (clears the MCP idler rim 10.2)

# Free-space shaping springs (dorsal leash + extension spring), torque rate N*mm/rad.
# Ratio r_i/k_i sets the closing sequence; all joints reach full flexion at ~FREE_CLOSE_DT_N.
FREE_CLOSE_DT_N = 5.0
# MCP has no spring (it leads the closing motion); PIP/DIP springs make the curl repeatable.
JOINT_SPRING_K = (0.0,) + tuple(round(r * FREE_CLOSE_DT_N * 0.8 / (a * 3.14159 / 180), 1)
                                for r, a in zip(R_MOMENT[1:], FINGER_RANGE_DEG[1:]))
JOINT_SPRING_PRELOAD_NMM = (0.0, 4.0, 3.0)
SPRING_DRUM_INSET = 1.2              # leash groove sits at least this far inside the lug rim
SPRING_DRUM_R = 3.75                 # ...and at most this radius: keeps the leash stroke (r * range) within
                                     # what a short 3 mm OD extension spring in the dorsal pocket can stretch
LINER_MIN_BEND_R = 6.0               # PTFE 2x1 liner kinks below this; tighter channels are cut unlined
UNLINED_CHANNEL_D = 1.6              # unlined tendon channel (bare UHMWPE on PETG)
IDLER_GROOVE_Y = 1.35                # flexor groove at -Y, extensor groove at +Y
IDLER_W = 6.8                        # two-groove idler. v2: 5.4 -> 6.8 with grooves at +-1.35 so the liner
                                     # channels keep 0.87 mm (2 perimeters) to the lug slots (v1: breakout)

# ---------------------------------------------------------------- thumb
THUMB_LEN = (32.0, 27.0)            # proximal, distal (scale 1.0)
THUMB_MC_LEN = 30.0                 # fixed "metacarpal" carrier length, abduction axis -> MCP
THUMB_WIDTH = 18.0
R_MOMENT_THUMB = (9.0, 6.5)
THUMB_RANGE_DEG = (70, 85)
WRAP_W0_THUMB_DEG = tuple(a + 10 for a in THUMB_RANGE_DEG)
THUMB_ABD_PULLEY_R = 8.0
THUMB_ABD_RANGE_DEG = 60            # 0 = alongside index (lateral key pinch), 60 = opposed
THUMB_FLEX_PLANE_TILT = 35          # deg the thumb flexion plane is rotated toward the fingers
THUMB_ENABLE_ABDUCTION = True       # False -> fixed thumb at THUMB_FIXED_ABD_DEG (6-DOF build)
THUMB_FIXED_ABD_DEG = 45

# ---------------------------------------------------------------- spread (abduction of fingers)
from spring_specs import SPREAD as KIT_SPREAD, SERIES as KIT_SERIES
SPREAD_STROKE = 3.2                 # +- slider stroke from neutral
SPREAD_LEVER = {"index": 12.0, "ring": 14.5, "little": 9.5}   # lever lengths -> ~15/13/20 deg
SPREAD_LEVER_SIGN = {"index": 1, "ring": -1, "little": -1}  # proximal bar pull = spread
SPREAD_SPRING_PRECOMP = 4.0         # Kit A 0.3 x 4 x 15, installed seat spacing 11 mm
SPREAD_RETURN_SPRING_N = KIT_SPREAD.force(SPREAD_SPRING_PRECOMP)  # estimate, 9 active coils
SPREAD_SPRING_Y = 20.0              # return springs at y = +-this
SPREAD_SPRING_OD = KIT_SPREAD.od
SPREAD_SPRING_FREE_L = KIT_SPREAD.free_length
SPREAD_SPRING_SEAT_D = SPREAD_SPRING_OD + 0.8
ROOF_BOSS_D = 6.4                   # cover bosses through the bar layer around each top abduction pin
SCREW_COLUMN_D = 7.0                # cover columns through the bar layer at screws that pass the bar
MIDDLE_FINGER_FIXED = True

# ---------------------------------------------------------------- palm
PALM_LEN = 88.0                     # wrist face -> MCP pivots (scaled value, mm)
PALM_W = 100.0                      # v2: 92 -> 100 (1.2 x an 84 mm palm); 92 left the index spread lever outside the palm wall
PALM_WALL = 2.5                     # side wall beside the knuckle trough
PALM_T = 26.0
MCP_X_OFFSETS = {"index": 0.0, "middle": 3.0, "ring": 0.0, "little": -7.0}   # MCP stagger
FINGER_GAP = 1.6
ABD_AXIS_SETBACK = 18.0             # abduction axis lies this far proximal of the MCP pivot. v2: was 9.0,
                                    # i.e. inside the 10.2 mm MCP idler rim - the abduction pin bores hit
                                    # the idler pocket and the tendons crossed the axis in their free span.
                                    # 18 leaves room for the yoke liner to bend from the 50 deg idler tangent
                                    # to horizontal (radius ~8.4 mm) before it crosses the axis
ABD_PIN_START = 4.8                 # abduction pin stubs occupy |z| >= this in the yoke (clear of liners)
MCP_X = 91.0                        # index MCP pivot, palm coords (wrist face = 0)

# ---------------------------------------------------------------- actuation
SERVO = dict(body_l=45.224, body_w=24.724, body_h=35.0,   # supplier STEP case envelope, nominal height
             horn_offset=10.112,    # supplier drawing 10.11; gives 12.5 mm body-centre offset
             horn_d=20.0, horn_t=3.0,
             horn_bolt_circle=14.0, horn_bolt_d=3.0, horn_bolt_n=4)   # M3 horn threads; verify supplied accessory
SPOOL_R_FINGER = 9.0
SPOOL_R_THUMB = 7.0
SPOOL_R_ABD = 6.0
SPOOL_R_SPREAD = 5.5
SPOOL_GROOVE_W = 2.2
SPOOL_FLANGE = 3.5
SERVO_HOLD_TORQUE_FRAC = 0.25       # nominal 4.875 kg.cm, below the 5 kg.cm rated torque at 7.4 V
SERVO_PEAK_TORQUE_FRAC = 0.55       # short peak cap, <= 10 s
EXT_SPRING_K = KIT_SERIES.rate       # estimated 0.270 N/mm, Kit A 0.5 x 6 x 20, 12 active coils
EXT_SPRING_PRECOMP = 8.0            # mm at installation -> preload
EXT_PRETENSION_N = EXT_SPRING_K * EXT_SPRING_PRECOMP
SERVO_IDS = {"thumb_flex": 1, "index": 2, "middle": 3, "ring": 4, "little": 5,
             "spread": 6, "thumb_abd": 7}

# ---------------------------------------------------------------- grasp model
MU_PAD = 0.6                        # TPU 95A pad on dry plastic/cardboard/glass (0.5-0.9 measured range)
PINCH_POSE_DEG = (35, 45, 20)
POWER_POSE_DEG = (45, 60, 45)
POWER_CYL_D = 55.0

# ---------------------------------------------------------------- forearm / stand
FOREARM_W = 74.0
FOREARM_D = 70.0
FOREARM_H = 236.0                   # v2 tower (was 210): room for the redirect blocks to turn the housings vertical
SERVO_PITCH_Z = 50.0                # vertical pitch inside a servo column
WRIST_H = 22.0
BASE_WIDTH = 240.0                  # Y
BASE_DEPTH = 205.0                  # X
BASE_H = 46.0
STAND_OBJ_OFFSET_X = 70.0
HAND_MASS = 0.45
SYSTEM_MASS = 2.3
HAND_HEIGHT = 446.0                 # v2: +26 mm taller tower
MAIN_FUSE_A = 10
BATTERY_DIMS = (138.0, 47.0, 25.0)   # 2S 5000 mAh hard/soft pack envelope (+ margin)
CONTROLLER_DIMS = (65.0, 30.0)       # Waveshare Servo Driver with ESP32, holes 58 x 23, M2.5

# Modular mounts. GoPro interface is a prototype fit; check against the actual HERO5 Frame.
GOPRO_TAB_T = 3.0
GOPRO_TAB_GAP = 3.2
GOPRO_BOLT_D = 5.3
GOPRO_TAB_R = 7.5
GOPRO_BRIDGE_T = 5.0
ARM_PLATE_SIZE = (90.0, 110.0, 8.0)  # blank robot-side face; no assumed robot bolt pattern


def scaled(v):
    return v * SCALE


def finger_dims(name):
    """Return dict with scaled link lengths, widths, thicknesses for a finger."""
    Ls = [scaled(x) for x in FINGER_LEN[name]]
    W0 = scaled(FINGER_WIDTH[name])
    Ws = [W0 * t for t in DIST_TAPER]
    Hs = [w * THICK_RATIO for w in Ws]
    return dict(L=Ls, W=Ws, H=Hs)
