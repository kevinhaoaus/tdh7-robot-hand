import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'cad'))
import params as P


class ActuatorLimits(unittest.TestCase):
    def test_hold_matches_firmware_and_rated_torque(self):
        firmware = (ROOT / 'firmware/tdh7_firmware/tdh7_firmware.ino').read_text()
        value = int(re.search(r'TORQUE_HOLD_PERMIL\s*=\s*(\d+)', firmware)[1])
        self.assertEqual(value, round(P.SERVO_HOLD_TORQUE_FRAC * 1000))
        self.assertLessEqual(19.5 * value / 1000, 5.0)
        self.assertLess(P.SERVO_HOLD_TORQUE_FRAC, P.SERVO_PEAK_TORQUE_FRAC)


if __name__ == '__main__':
    unittest.main()
