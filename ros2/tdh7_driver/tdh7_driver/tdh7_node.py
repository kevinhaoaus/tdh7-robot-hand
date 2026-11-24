"""
ROS 2 node for the TDH-7 hand.

Publishes
  ~/joint_states        sensor_msgs/JointState   7 actuators; position = closure 0..1 (unitless),
                                                  velocity empty, effort = estimated tendon tension (N)
  ~/fingertip_forces    std_msgs/Float32MultiArray  [thumb, index, middle, ring, little] in N (FSR estimate)
  ~/fingertip/<name>    geometry_msgs/WrenchStamped normal force along -Z of the pad frame
  ~/battery             sensor_msgs/BatteryState
  ~/raw                 std_msgs/String           every non-state line from the firmware (debugging)
Subscribes
  ~/joint_command       sensor_msgs/JointState   names from ACTUATORS, position = closure 0..1;
                                                  only the named joints move (one POS per joint)
  ~/named_grasp         std_msgs/String          a pose name ("fist", "point", "count3"...) or
                                                  "grasp <power|pinch|tripod> <force_N>" or "release"
Services
  ~/calibrate           std_srvs/Trigger         TORQUE ON + CAL AUTO all + CAL SAVE (tendons must be tensioned)
  ~/release             std_srvs/Trigger
  ~/torque_enable       std_srvs/SetBool
  ~/tare_fsr            std_srvs/Trigger

The serial link reconnects automatically (USB unplug, ESP32 reset) and re-sends STREAM after every
(re)connect, after a firmware reboot banner, and whenever state lines stop arriving.
"""
import collections
import math
import re
import threading
import time

import serial

ACTUATORS = ["thumb_flex", "index", "middle", "ring", "little", "spread", "thumb_abd"]
PADS = ["thumb", "index", "middle", "ring", "little"]
POSES = {"open", "relax", "fist", "point", "pinch", "tripod", "spread", "ok",
         "count1", "count2", "count3", "count4", "count5"}
READY_BANNER = "TDH-7 ready"
CAL_DONE_RE = re.compile(r"^(OK|ERR) CAL AUTO\b")
CAL_LINE_RE = re.compile(r"^(OK CAL \w+ open=|ERR CAL )")


def parse_state(line):
    """'ST t=.. mode=a,b pos=.. tension=.. fsr=.. vbat=..' -> dict"""
    out = {}
    for tok in line.split()[1:]:
        if "=" not in tok:
            continue
        k, v = tok.split("=", 1)
        try:
            if k == "mode":
                out[k] = v.split(",")
            elif k == "t":
                out[k] = int(v)
            elif "," in v:
                out[k] = [float(x) for x in v.split(",")]
            else:
                out[k] = float(v)
        except ValueError:
            out[k] = v
    return out


def joint_command_lines(names, positions):
    """JointState names/positions -> list of firmware POS commands (unknown names returned separately)."""
    cmds, unknown = [], []
    for n, p in zip(names, positions):
        if n not in ACTUATORS:
            unknown.append(n)
            continue
        if p is None or math.isnan(p):
            continue
        c = int(round(min(1.0, max(0.0, float(p))) * 1000))
        cmds.append(f"POS {n} {c}")
    return cmds, unknown


class SerialLink:
    """Line-oriented serial link with automatic reconnect. ROS-free so it can be tested."""

    def __init__(self, port, baud, stream_hz, on_state, on_line, log, on_connect=None,
                 serial_factory=None, ready_timeout=4.0, stale_s=2.0, retry_s=1.0):
        self.port, self.baud, self.stream_hz = port, baud, int(stream_hz)
        self.on_state, self.on_line, self.log, self.on_connect = on_state, on_line, log, on_connect
        self.serial_factory = serial_factory or (lambda p, b: serial.Serial(p, b, timeout=0.05))
        self.ready_timeout, self.stale_s, self.retry_s = ready_timeout, stale_s, retry_s
        self.ser = None
        self.wlock = threading.Lock()          # serial writes
        self.rlock = threading.Lock()          # one request/reply exchange at a time
        self.replies = collections.deque(maxlen=200)
        self.last_state = 0.0
        self.last_stream_cmd = 0.0
        self.connects = 0
        self.running = True
        self._thread = None

    # ------------------------------------------------------------ connection
    def start(self):
        self._thread = threading.Thread(target=self.run, daemon=True)
        self._thread.start()

    def stop(self):
        self.running = False
        if self._thread:
            self._thread.join(timeout=2.0)
        self._close()

    def connected(self):
        return self.ser is not None

    def _close(self):
        s, self.ser = self.ser, None
        if s is not None:
            try:
                s.close()
            except Exception:
                pass

    def _connect_once(self):
        try:
            s = self.serial_factory(self.port, self.baud)
        except (serial.SerialException, OSError) as e:
            self.log("warn", f"serial open {self.port} failed: {e}")
            return False
        # Opening the port resets the ESP32; wait for its banner (or time out and carry on).
        buf, t0 = b"", time.time()
        while time.time() - t0 < self.ready_timeout:
            try:
                buf += s.read(256)
            except (serial.SerialException, OSError) as e:
                self.log("warn", f"serial read during connect failed: {e}")
                try:
                    s.close()
                except Exception:
                    pass
                return False
            if READY_BANNER.encode() in buf:
                break
        self.ser = s
        self.connects += 1
        self.log("info", f"TDH-7 connected on {self.port} (connect #{self.connects})")
        self.send_stream()
        if self.on_connect:
            self.on_connect(self.connects)
        return True

    def send_stream(self):
        self.last_stream_cmd = time.time()
        self.last_state = time.time()          # grace period before the watchdog fires again
        return self.send(f"STREAM {self.stream_hz}")

    # ------------------------------------------------------------ I/O
    def send(self, cmd):
        s = self.ser
        if s is None:
            return False
        try:
            with self.wlock:
                s.write((cmd.strip() + "\n").encode())
            return True
        except (serial.SerialException, OSError) as e:
            self.log("error", f"serial write failed: {e}; reconnecting")
            self._close()
            return False

    def request(self, cmd, timeout=2.0, expect=("OK", "ERR")):
        with self.rlock:
            self.replies.clear()
            if not self.send(cmd):
                return "ERR not connected"
            t0 = time.time()
            while time.time() - t0 < timeout:
                for r in list(self.replies):
                    if r.startswith(expect):
                        return r
                time.sleep(0.01)
            return "ERR timeout"

    def handle_line(self, s):
        if s.startswith("ST "):
            self.last_state = time.time()
            self.on_state(parse_state(s))
            if " temp=" in s:                  # STATUS reply (full state line) also answers request()
                self.replies.append(s)
            return
        self.replies.append(s)
        self.on_line(s)
        if s.startswith(READY_BANNER) and self.connects:
            self.log("warn", "firmware rebooted (torque is OFF); re-sending STREAM")
            self.send_stream()

    def step(self, buf):
        """One read iteration; returns the remaining partial-line buffer."""
        s = self.ser
        if s is None:
            if not self._connect_once():
                time.sleep(self.retry_s)
            return b""
        try:
            buf += s.read(512)
        except (serial.SerialException, OSError) as e:
            self.log("error", f"serial: {e}; reconnecting")
            self._close()
            return b""
        while b"\n" in buf:
            line, buf = buf.split(b"\n", 1)
            txt = line.decode(errors="ignore").strip()
            if txt:
                self.handle_line(txt)
        now = time.time()
        if (self.stream_hz > 0 and now - self.last_state > self.stale_s
                and now - self.last_stream_cmd > self.stale_s):
            self.log("warn", "no state lines; re-sending STREAM")
            self.send_stream()
        return buf[-4096:]

    def run(self):
        buf = b""
        while self.running:
            buf = self.step(buf)


def cal_auto_exchange(link, timeout=240.0, poll=0.05):
    """Send CAL AUTO all and wait for the firmware's summary line.
    Returns (summary_line or None on timeout, [per-actuator OK/ERR lines])."""
    with link.rlock:
        link.replies.clear()
        if not link.send("CAL AUTO all"):
            return "ERR not connected", []
        t0, done, items = time.time(), None, []
        while time.time() - t0 < timeout and done is None:
            items = list(link.replies)
            done = next((x for x in items if CAL_DONE_RE.match(x)), None)
            if done is None:
                time.sleep(poll)
    msgs = [x for x in items if CAL_LINE_RE.match(x) and not CAL_DONE_RE.match(x)]
    return done, msgs


def main():
    import rclpy
    from rclpy.node import Node
    from rclpy.executors import MultiThreadedExecutor
    from rclpy.callback_groups import MutuallyExclusiveCallbackGroup
    from sensor_msgs.msg import JointState, BatteryState
    from std_msgs.msg import Float32MultiArray, String
    from geometry_msgs.msg import WrenchStamped
    from std_srvs.srv import Trigger, SetBool

    class TDH7Node(Node):
        def __init__(self):
            super().__init__("tdh7_driver")
            self.declare_parameter("port", "/dev/ttyUSB0")
            self.declare_parameter("baud", 115200)
            self.declare_parameter("stream_hz", 30)
            self.declare_parameter("torque_on_start", False)
            self.declare_parameter("frame_id", "tdh7_hand")
            port = self.get_parameter("port").value
            baud = self.get_parameter("baud").value
            self.frame = self.get_parameter("frame_id").value
            self.torque_on_start = bool(self.get_parameter("torque_on_start").value)
            self.pub_js = self.create_publisher(JointState, "~/joint_states", 10)
            self.pub_f = self.create_publisher(Float32MultiArray, "~/fingertip_forces", 10)
            self.pub_w = {p: self.create_publisher(WrenchStamped, f"~/fingertip/{p}", 10) for p in PADS}
            self.pub_bat = self.create_publisher(BatteryState, "~/battery", 5)
            self.pub_raw = self.create_publisher(String, "~/raw", 50)
            self.create_subscription(JointState, "~/joint_command", self.on_cmd, 10)
            self.create_subscription(String, "~/named_grasp", self.on_named, 10)
            srv_group = MutuallyExclusiveCallbackGroup()   # long service calls don't block topics
            self.create_service(Trigger, "~/calibrate", self.srv_cal, callback_group=srv_group)
            self.create_service(Trigger, "~/release", lambda rq, rs: self.simple(rs, "RELEASE"),
                                callback_group=srv_group)
            self.create_service(Trigger, "~/tare_fsr", lambda rq, rs: self.simple(rs, "FSR TARE"),
                                callback_group=srv_group)
            self.create_service(SetBool, "~/torque_enable", self.srv_torque, callback_group=srv_group)
            self.link = SerialLink(port, baud, self.get_parameter("stream_hz").value,
                                   self.publish_state, self.on_line, self._log, self.on_connect)
            self.link.start()
            self.get_logger().info(f"TDH-7 driver on {port}")

        def _log(self, level, msg):
            getattr(self.get_logger(), level)(msg)

        def on_connect(self, n):
            if n == 1 and self.torque_on_start:
                self.link.send("TORQUE ON")
            elif n > 1:
                self.get_logger().warn("reconnected: firmware torque is OFF (call ~/torque_enable)")

        def on_line(self, s):
            self.pub_raw.publish(String(data=s))
            if s.startswith(("WARN", "FAULT")):
                self.get_logger().warn(s)

        # ------------------------------------------------------------ publishing
        def publish_state(self, d):
            now = self.get_clock().now().to_msg()
            if isinstance(d.get("pos"), list) and len(d["pos"]) == 7:
                js = JointState()
                js.header.stamp = now
                js.header.frame_id = self.frame
                js.name = list(ACTUATORS)
                js.position = [p / 1000.0 for p in d["pos"]]
                t = d.get("tension")
                js.effort = list(t) if isinstance(t, list) and len(t) == 7 else [0.0] * 7
                self.pub_js.publish(js)
            if isinstance(d.get("fsr"), list) and len(d["fsr"]) == 5:
                self.pub_f.publish(Float32MultiArray(data=[float(x) for x in d["fsr"]]))
                for p, f in zip(PADS, d["fsr"]):
                    w = WrenchStamped()
                    w.header.stamp = now
                    w.header.frame_id = f"{self.frame}_{p}_pad"
                    w.wrench.force.z = -float(f)
                    self.pub_w[p].publish(w)
            if isinstance(d.get("vbat"), float):
                b = BatteryState()
                b.header.stamp = now
                b.voltage = float(d["vbat"])
                b.design_capacity = 5.0
                b.cell_voltage = [b.voltage / 2.0, b.voltage / 2.0]
                b.percentage = max(0.0, min(1.0, (b.voltage / 2 - 3.5) / 0.7))
                b.power_supply_technology = BatteryState.POWER_SUPPLY_TECHNOLOGY_LIPO
                b.present = b.voltage > 5.0
                self.pub_bat.publish(b)

        # ------------------------------------------------------------ commands
        def on_cmd(self, msg):
            cmds, unknown = joint_command_lines(msg.name, msg.position)
            for n in unknown:
                self.get_logger().warn(f"unknown joint {n}")
            for c in cmds:
                if not self.link.send(c):
                    self.get_logger().warn("joint_command dropped: not connected", throttle_duration_sec=2.0)
                    break

        def on_named(self, msg):
            s = msg.data.strip().lower()
            if s in POSES:
                ok = self.link.send(f"POSE {s}")
            elif s.startswith("grasp"):
                ok = self.link.send(s.upper())
            elif s == "release":
                ok = self.link.send("RELEASE")
            else:
                self.get_logger().warn(f"unknown named grasp '{s}'")
                return
            if not ok:
                self.get_logger().warn("named_grasp dropped: not connected")

        def simple(self, rs, cmd):
            r = self.link.request(cmd)
            rs.success = r.startswith("OK")
            rs.message = r
            return rs

        def srv_cal(self, rq, rs):
            t = self.link.request("TORQUE ON")
            if not t.startswith("OK"):
                rs.success, rs.message = False, f"TORQUE ON failed: {t}"
                return rs
            done, msgs = cal_auto_exchange(self.link, timeout=240.0)
            if done is None:
                rs.success, rs.message = False, " | ".join(msgs + ["ERR CAL AUTO timeout"])
                return rs
            if done == "ERR not connected":
                rs.success, rs.message = False, done
                return rs
            if not done.startswith("OK"):
                rs.success, rs.message = False, " | ".join(msgs + [done, "not saved"])
                return rs
            save = self.link.request("CAL SAVE")
            rs.success = save.startswith("OK")
            rs.message = " | ".join(msgs + [done, save])
            return rs

        def srv_torque(self, rq, rs):
            r = self.link.request("TORQUE ON" if rq.data else "TORQUE OFF")
            rs.success = r.startswith("OK")
            rs.message = r
            return rs

    rclpy.init()
    node = TDH7Node()
    executor = MultiThreadedExecutor(num_threads=3)
    executor.add_node(node)
    try:
        executor.spin()
    except KeyboardInterrupt:
        pass
    finally:
        node.link.send("STREAM 0")
        node.link.stop()
        executor.shutdown()
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
