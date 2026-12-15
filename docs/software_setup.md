# Software setup

## Firmware (ESP32, Waveshare Servo Driver with ESP32)
**PlatformIO** — Run `pio run -d firmware` from the repository root for a compile-only check. The project pins Espressif32 6.12.0 and SCServo 1.0.1. After checking the hardware, run `cd firmware && pio run -t upload && pio device monitor -b 115200` to flash and monitor.

**Arduino IDE**: install the ESP32 board package (core 2.x or 3.x), board "ESP32 Dev Module", copy the SCServo library into your `libraries` folder, open `firmware/tdh7_firmware/tdh7_firmware.ino`, upload. No other libraries are needed (the ADS1115s are driven with raw I²C).

First run: the hand boots with torque OFF. Type `HELP`. Useful sequence: `STATUS`, `TORQUE ON`, `POSE open`, `STREAM 10`, `STREAM 0`.

### Serial protocol (115200 8N1, newline-terminated, case-insensitive)
Replies start with `OK`, `ERR`, `WARN` or `FAULT`; streamed state lines start with `ST`:
```
ST t=123456 mode=idle,hold,hold,idle,idle,idle,idle pos=0,812,790,0,0,0,650 tension=0.0,41.2,38.9,0.0,0.0,0.0,6.1 fsr=0.00,3.10,2.87,0.00,0.00 vbat=7.82
```
`pos` = closure 0–1000 per actuator (thumb_flex, index, middle, ring, little, spread, thumb_abd), `tension` = estimated tendon tension (N) from servo load, `fsr` = pad force (N), `vbat` = battery (V). `STATUS` prints the same `ST` line plus `temp=`, `amps=`, `tlim=` (torque limit ‰) and `online=` (1/0 per servo).

### Behaviour notes
- **Torque**: `TORQUE ON` first sets every servo's goal to its current position (no jump to an old goal), then enables it. Servos that are offline or faulted are skipped, with a `WARN` line for each. `TORQUE OFF` also cancels any grasp in progress.
- **Servos powered after the ESP32** (for example, USB connected before the battery switch is turned on) are pinged again every 0.5 s. The firmware requests torque off before checking the EEPROM torque cap. It leaves the voltage limit unchanged. Verify that setting separately on servos used with older firmware, which wrote 8.5 V. The firmware prints `WARN servo IDn (...) online`; send `TORQUE ON` to enable it. A servo that stops answering for about 250 ms is marked offline (`WARN ... lost`). At setup each servo's EEPROM max torque is set to 55 %, so a servo that power-cycles on its own also comes back capped.
- **Commands that need `TORQUE ON`**: `GRASP`, `JOG` and `CAL AUTO`. With torque off they reply `ERR ...`.
- **Spread interlock**: spread is limited while index, ring or little is curled past 600. The limit runs from full spread at 600 curl down to no spread at 750 curl. A finger asked to curl past 600 while the spread is still out stops at 600 until the spread has pulled back, then carries on. A spread request is remembered: once the fingers open again, the spread goes back out to the requested value (for example `POSE fist` followed by `POSE count5`). A `JOG` that would break the interlock is refused with `ERR JOG ... blocked by spread interlock`.
- **Faults**: a servo that reaches 68 °C gets torque off and a single `FAULT` line. The fault is *latched*: `TORQUE ON`, `POS`, `MOVE` and `POSE` leave that servo alone until `CLEAR FAULT` (accepted only once it is below 60 °C), then `TORQUE ON`. Thermal derating (60 °C) and current derating (> 1.8 A for 1 s) cap that servo's torque at 25 %. New commands do not lift the cap. It clears once the servo is below 55 °C, or after 5 s below 1.8 A.
- **Optional stand latch** — The comparator and `POWEROFF` depend on an external latch. The regulated arm supply has no such latch in the signal map. Use a separate physical disconnect and validate the monitor circuit. A regulated rail reading does not measure battery state.

## ROS 2 node (Humble / Jazzy)
```
mkdir -p ~/ws/src && cp -r ros2/tdh7_driver ~/ws/src/
cd ~/ws && rosdep install --from-paths src -y && colcon build --packages-select tdh7_driver
source install/setup.bash
sudo usermod -aG dialout $USER          # once, then log out/in
ros2 launch tdh7_driver tdh7.launch.py  # edit config/tdh7.yaml for the port
```
Examples:
```
ros2 service call /tdh7_driver/torque_enable std_srvs/srv/SetBool "{data: true}"
ros2 topic pub --once /tdh7_driver/named_grasp std_msgs/String "{data: point}"
ros2 topic pub --once /tdh7_driver/named_grasp std_msgs/String "{data: 'grasp power 4'}"
ros2 topic pub --once /tdh7_driver/joint_command sensor_msgs/JointState "{name: [index, middle], position: [0.5, 0.8]}"
ros2 topic echo /tdh7_driver/fingertip_forces
ros2 service call /tdh7_driver/calibrate std_srvs/srv/Trigger
```
Topics: `~/joint_states` (closure 0–1 per actuator, effort = tendon tension N), `~/fingertip_forces`, `~/fingertip/<pad>` (WrenchStamped), `~/battery`, `~/raw`. Services: `~/calibrate`, `~/release`, `~/torque_enable`, `~/tare_fsr`.

- **`~/joint_command`** moves only the joints it names: each one becomes `POS <joint> <closure>`. The other joints, and any grasp they are holding, are left as they are.
- **`~/calibrate`** sends `TORQUE ON`, then `CAL AUTO all`, and waits for the firmware's `OK|ERR CAL AUTO n/m` summary line. It runs `CAL SAVE` only if every actuator calibrated. The service message lists the line for each actuator.
- **Serial link**: the node reconnects by itself after a USB unplug or an ESP32 reset. It sends `STREAM` again after every reconnect, after a firmware reboot banner, and whenever no state line has arrived for 2 s. After a reconnect the firmware's torque is OFF (only the first connection applies `torque_on_start`). Call `~/torque_enable` to turn it back on.

## Arm-build controller selection

The supplied firmware targets ESP32. Programming it with Arduino IDE does not make
it compatible with an Uno/Mega without porting. Recommended topology is Raspberry Pi
(or PC) → USB serial → ESP32 bus controller → TTL serial servos, with a separately
rated servo power distribution system. See design review section 11 for voltage,
current and spring assumptions. The nominal hold setting is now 25% of stall;
this remains a modeled limit requiring force and thermal calibration.
