/*
 * TDH-7 tendon-driven hand — ESP32 firmware
 * Board : Waveshare "Servo Driver with ESP32" (ESP32-WROOM-32), Arduino-ESP32 core 2.x/3.x
 * Servos: 7 x Feetech STS3215-C001 on the half-duplex bus (GPIO18 RX / GPIO19 TX, 1 Mbps)
 * I2C   : GPIO21 SDA / GPIO22 SCL (shared with the on-board OLED, 0x3C)
 *         ADS1115 #1 0x48: FSR thumb, index, middle, ring   ADS1115 #2 0x49: FSR little (+3 spare)
 *         ADS1115 #3 0x4A: battery divider, continuous, comparator drives the low-voltage latch
 * Host  : USB serial 115200, newline-terminated human-readable commands (type HELP).
 * Library: SCServo (Feetech/Waveshare "SCServo" Arduino library, class SMS_STS).
 *
 * Actuator index (also the order of every 7-value field):
 *   0 thumb_flex  1 index  2 middle  3 ring  4 little  5 spread  6 thumb_abd
 * Command unit: closure 0..1000 (0 = open / adducted, 1000 = calibrated closed / spread / opposed).
 *
 * NOTE (arduino-esp32): constrain() is a macro that evaluates its arguments several times; never
 * pass an expression with side effects (e.g. tok(rest)) to it.
 */
#include <Arduino.h>
#include <Wire.h>
#include <Preferences.h>
#include <SCServo.h>

// ------------------------------------------------------------------ configuration
#define S_RXD 18
#define S_TXD 19
#define I2C_SDA 21
#define I2C_SCL 22
#define N_ACT 7
#define N_FSR 5
static const uint8_t SERVO_ID[N_ACT] = {1, 2, 3, 4, 5, 6, 7};
static const char* ACT_NAME[N_ACT] = {"thumb_flex", "index", "middle", "ring", "little", "spread", "thumb_abd"};
static const float SPOOL_R_MM[N_ACT] = {7.0, 9.0, 9.0, 9.0, 9.0, 5.5, 6.0};
static const float STALL_NM = 1.91f;                 // STS3215-C001 @ 7.4 V
static const uint16_t TORQUE_HOLD_PERMIL = 250;      // nominal 4.875 kg.cm, below 5 kg.cm rated at 7.4 V; bench-validate
static const float EXT_RETURN_PRELOAD_N = 2.16f;    // Kit A 0.5x6x20, 12 assumed active coils, 8 mm compression
static const uint16_t TORQUE_PEAK_PERMIL = 550;      // 55 %: short peaks only (also the EEPROM max torque)
static const uint16_t TORQUE_MOVE_PERMIL = 450;      // free motion
static const uint16_t TORQUE_DERATE_PERMIL = 250;    // thermal / overcurrent derate
static const uint32_t PEAK_MAX_MS = 10000;
static const float TEMP_DERATE_C = 60.0f, TEMP_TRIP_C = 68.0f, TEMP_RECOVER_C = 55.0f;
static const float CURRENT_DERATE_A = 1.8f;          // sustained > 1 s -> derate; restored after 5 s below
static const float VBAT_WARN = 7.0f, VBAT_SOFTSTOP = 6.8f;
static const float VBAT_HW_OFF = 6.4f;               // hardware latch drops below this (no re-arm: press START)
static const float VDIV_RATIO = 22.0f / 122.0f;      // 100k / 22k divider
static const uint8_t REG_MAX_INPUT_VOLTAGE = 14;     // STS EEPROM, 0.1 V units (factory 80 = 8.0 V on some lots)
static const uint8_t REG_MAX_TORQUE_L = 16;          // STS EEPROM word, permil; RAM torque limit (48) loads it at power-up
static const uint8_t VMAX_SETTING = 85;              // 8.5 V: full 2S charge is 8.4 V
static const uint8_t OFFLINE_AFTER_FAILS = 25;       // consecutive feedback failures (~250 ms) -> offline
static const uint32_t PROBE_MS = 500;                // re-ping one offline servo every 500 ms

// FSR: 3V3 - FSR - node - 10k - GND; force ~ conductance * k (rough; per-finger scale is calibratable)
static const float FSR_PULLDOWN = 10000.0f;
static const float FSR_VCC = 3.3f;

// ------------------------------------------------------------------ state
SMS_STS st;
Preferences prefs;

struct Calib {
  int16_t open_cnt[N_ACT];
  int16_t close_cnt[N_ACT];
  float fsr_scale[N_FSR];       // N per microsiemens
  float fsr_tare[N_FSR];        // N
  uint32_t magic;
} cal;

enum Mode : uint8_t { M_IDLE, M_MOVE, M_GRASP_CLOSE, M_GRASP_SQUEEZE, M_HOLD, M_FAULT };
static const char* MODE_NAME[] = {"idle", "move", "close", "squeeze", "hold", "fault"};

struct Act {
  int16_t pos = 2048, goal = 2048;
  int16_t load = 0;            // permil of max torque, signed
  float volt = 0, temp = 0, amps = 0;
  uint16_t torque_lim = TORQUE_MOVE_PERMIL;   // desired / last written RAM torque limit
  uint16_t cap = TORQUE_PEAK_PERMIL;          // protection ceiling for torque_lim
  uint32_t peak_since = 0, overcur_since = 0, curok_since = 0;
  Mode mode = M_IDLE;
  bool online = false;
  bool tq = false;              // torque actually enabled on this servo
  bool fault = false;           // latched overtemperature (CLEAR FAULT)
  bool therm_derate = false, cur_derate = false;
  uint8_t fails = 0;
  float force_target = 0;       // N at fingertip (grasp)
} act[N_ACT];

// Requested target per actuator (raw counts, so JOG may leave the calibrated range); the
// interlock derives the actually commanded goal from it every loop.
struct Req { int16_t pos; uint16_t spd; uint8_t acc; } req[N_ACT];

float fsr_N[N_FSR] = {0};
float vbat = 0;
uint16_t stream_ms = 0;
uint32_t last_stream = 0;
bool torque_on = false;
String rx;

// ------------------------------------------------------------------ ADS1115 (raw I2C, no library)
static const uint8_t ADS_ADDR[3] = {0x48, 0x49, 0x4A};
uint8_t ads_ch[2] = {0, 0};

bool adsWrite(uint8_t a, uint8_t reg, uint16_t v) {
  Wire.beginTransmission(a); Wire.write(reg); Wire.write(v >> 8); Wire.write(v & 0xFF);
  return Wire.endTransmission() == 0;
}
bool adsRead(uint8_t a, uint8_t reg, int16_t& out) {
  Wire.beginTransmission(a); Wire.write(reg); if (Wire.endTransmission(false) != 0) return false;
  Wire.requestFrom(a, (uint8_t)2); if (Wire.available() < 2) return false;
  uint8_t hi = Wire.read();                        // explicit order: MSB first
  uint8_t lo = Wire.read();
  out = (int16_t)((hi << 8) | lo);
  return true;
}
void adsStartSingle(uint8_t chip, uint8_t ch) {   // +-4.096 V, single-shot, 860 SPS, comparator off
  uint16_t cfg = 0x8000 | ((0x4 + ch) << 12) | (0x1 << 9) | 0x0100 | (0x7 << 5) | 0x0003;
  adsWrite(ADS_ADDR[chip], 0x01, cfg);
}
uint16_t vbatCode(float v) { return (uint16_t)constrain(v * VDIV_RATIO / 2.048f * 32768.0f, 0, 32767); }
// ADS #3 config: AIN0, +-2.048 V, continuous, 8 SPS, WINDOW comparator, ALERT ACTIVE-LOW,
// non-latching. Latch circuit: EN = 3V3 via 10k wired-AND with the open-drain ALERT; EN drives Q2,
// which holds the P-FET Q1 on. ALERT low = power off. Active-low window mode leaves ALERT
// released (high-Z) in its initial/de-asserted state and while Lo <= code <= Hi, and pulls it low only
// once the conversion is below Lo (Hi = 0x7FFF can never be exceeded). Once the latch drops the
// ADS loses its supply too, so there is no re-arm threshold: press START to power up again.
static const uint16_t ADS_CMP_CFG = 0xC411;       // ...COMP_MODE=1 POL=0 LAT=0 QUE=01 (2 conversions)
static const uint16_t ADS_CMP_CFG_FAST = 0xC410;  // QUE=00: assert after 1 conversion (POWEROFF)
void adsBatteryComparator(float off_v) {
  adsWrite(ADS_ADDR[2], 0x02, vbatCode(off_v));   // Lo_thresh
  adsWrite(ADS_ADDR[2], 0x03, 0x7FFF);            // Hi_thresh: unreachable
  adsWrite(ADS_ADDR[2], 0x01, ADS_CMP_CFG);
}
float fsrForce(int16_t code, int i) {
  float v = code * 4.096f / 32768.0f;
  if (v < 0.01f) return 0;
  float r = FSR_PULLDOWN * (FSR_VCC - v) / v;
  float g_us = 1e6f / max(r, 1.0f);
  float f = cal.fsr_scale[i] * g_us - cal.fsr_tare[i];
  return f < 0 ? 0 : f;
}
// FSR index map: 0 thumb 1 index 2 middle 3 ring 4 little (ADS#1 A0..A3, ADS#2 A0)
// A failed I2C read keeps the previous value (a 0 reading would fake an empty pad / dead battery).
void pollAnalog() {
  int16_t c;
  if (adsRead(ADS_ADDR[0], 0x00, c)) fsr_N[ads_ch[0]] = fsrForce(c, ads_ch[0]);
  ads_ch[0] = (ads_ch[0] + 1) % 4;
  adsStartSingle(0, ads_ch[0]);
  if (adsRead(ADS_ADDR[1], 0x00, c)) fsr_N[4] = fsrForce(c, 4);
  adsStartSingle(1, 0);
  if (adsRead(ADS_ADDR[2], 0x00, c)) {
    float v = c * 2.048f / 32768.0f / VDIV_RATIO;
    vbat = (vbat < 1.0f) ? v : 0.9f * vbat + 0.1f * v;
  }
}

// ------------------------------------------------------------------ calibration storage
void calDefaults() {
  for (int i = 0; i < N_ACT; i++) {
    float rot_deg = (i == 0) ? 169 : (i == 5) ? 67 : (i == 6) ? 80 : 200;
    int16_t span = (int16_t)(rot_deg / 360.0f * 4096.0f);
    cal.open_cnt[i] = 2048 - span / 2;
    cal.close_cnt[i] = 2048 + span / 2;
  }
  for (int i = 0; i < N_FSR; i++) { cal.fsr_scale[i] = 0.02f; cal.fsr_tare[i] = 0; }
  cal.magic = 0x7D4A0001;
}
void calLoad() {
  prefs.begin("tdh7", true);
  size_t n = prefs.getBytes("cal", &cal, sizeof(cal));
  prefs.end();
  if (n != sizeof(cal) || cal.magic != 0x7D4A0001) calDefaults();
}
void calSave() { prefs.begin("tdh7", false); prefs.putBytes("cal", &cal, sizeof(cal)); prefs.end(); }

// ------------------------------------------------------------------ servo helpers
int16_t closureToPos(int i, int c) {
  c = constrain(c, 0, 1000);
  return cal.open_cnt[i] + (int32_t)(cal.close_cnt[i] - cal.open_cnt[i]) * c / 1000;
}
int posToClosure(int i, int16_t p) {
  int32_t span = cal.close_cnt[i] - cal.open_cnt[i];
  if (span == 0) return 0;
  return constrain((int32_t)(p - cal.open_cnt[i]) * 1000 / span, -100, 1100);
}
int closeDir(int i) { return cal.close_cnt[i] > cal.open_cnt[i] ? 1 : -1; }
// Bus write of a goal; only to servos that are online, not faulted and torque-enabled.
bool writePos(int i, int16_t p, uint16_t speed, uint8_t acc) {
  if (!torque_on || !act[i].online || act[i].fault || !act[i].tq) return false;
  st.WritePosEx(SERVO_ID[i], p, speed, acc);
  return true;
}
void setTorqueLimit(int i, uint16_t permil) {
  permil = min(permil, min(TORQUE_PEAK_PERMIL, act[i].cap));
  if (act[i].torque_lim == permil) return;
  act[i].torque_lim = permil;                       // offline: written by servoConfig on reconnect
  if (act[i].online) st.writeWord(SERVO_ID[i], SMS_STS_TORQUE_LIMIT_L, permil);
  if (permil > TORQUE_HOLD_PERMIL) { if (!act[i].peak_since) act[i].peak_since = millis(); }
  else act[i].peak_since = 0;
}

// Delayed thumb move (fist): cancelled by any later motion command.
bool pending_thumb = false;
uint32_t pending_thumb_at = 0;
int16_t pending_thumb_c[2];
void cancelPendingThumb() { pending_thumb = false; }

// Spread interlock. Spreading rotates each finger about its abduction axis, which sits 14 mm
// behind the MCP; once a finger curls past ~60 % its middle/distal phalanges lie behind that axis
// and swing TOWARD the neighbouring finger. The CAD sweep (cad/check_interference.py, spread x curl)
// is collision-free for any spread up to 600 curl and collides at 800 curl even at 300 spread, so
// the allowed spread tapers from full at SPREAD_FREE_CURL to zero at SPREAD_ZERO_CURL.
// Two-sided: (1) the spread goal is min(requested spread, allowed by the worst finger curl, taking
// the finger's request, goal and measured position), re-evaluated every loop so it rises again
// when the fingers open; (2) a finger requested past SPREAD_FREE_CURL is held at SPREAD_FREE_CURL
// until the MEASURED spread has come down to what that curl allows (fingers wait for spread).
static const int SPREAD_ACT = 5;
static const int SPREAD_FINGERS[3] = {1, 3, 4};      // index, ring, little (middle is fixed)
static const int SPREAD_FREE_CURL = 600, SPREAD_ZERO_CURL = 750;
static const int SPREAD_TOL = 30;                    // closure units of measured-spread tolerance
bool isSpreadFinger(int i) { return i == 1 || i == 3 || i == 4; }
int spreadForCurl(int curl) {
  if (curl <= SPREAD_FREE_CURL) return 1000;
  if (curl >= SPREAD_ZERO_CURL) return 0;
  return (int)(1000L * (SPREAD_ZERO_CURL - curl) / (SPREAD_ZERO_CURL - SPREAD_FREE_CURL));
}
int fingerCurl(int i) {
  int c = max(posToClosure(i, act[i].goal), posToClosure(i, act[i].pos));
  return max(c, posToClosure(i, req[i].pos));
}
int spreadAllowed() {
  int curl = 0;
  for (int k = 0; k < 3; k++) curl = max(curl, fingerCurl(SPREAD_FINGERS[k]));
  return spreadForCurl(curl);
}
int spreadMeasured() {                               // offline spread: unknown -> assume fully spread
  return act[SPREAD_ACT].online ? posToClosure(SPREAD_ACT, act[SPREAD_ACT].pos) : 1000;
}
bool fingerBlocked(int i, int c) {
  return isSpreadFinger(i) && c > SPREAD_FREE_CURL && spreadMeasured() > spreadForCurl(c) + SPREAD_TOL;
}
// Derive the commanded goal from the request + interlock; write only when it changes.
void applyTarget(int i) {
  int16_t p = req[i].pos;
  if (i == SPREAD_ACT) {
    int a = spreadAllowed();
    if (posToClosure(i, p) > a) p = closureToPos(i, a);
  } else if (fingerBlocked(i, posToClosure(i, p))) {
    p = closureToPos(i, SPREAD_FREE_CURL);
  }
  if (p == act[i].goal) return;
  act[i].goal = p;
  writePos(i, p, req[i].spd, req[i].acc);
}
void moveTo(int i, int closure, uint16_t speed = 3400, uint8_t acc = 120) {
  req[i].pos = closureToPos(i, closure);
  req[i].spd = speed; req[i].acc = acc;
  applyTarget(i);
}
void spreadInterlock() {                    // every loop (torque on): spread first, then fingers
  if (!act[SPREAD_ACT].fault) applyTarget(SPREAD_ACT);
  for (int k = 0; k < 3; k++) {
    int i = SPREAD_FINGERS[k];
    Mode m = act[i].mode;
    if (m == M_IDLE || m == M_MOVE || m == M_GRASP_CLOSE) applyTarget(i);   // squeeze/hold manage raw goals
  }
}
// Hold where we are (request = measured position).
void holdHere(int i) { act[i].goal = act[i].pos; req[i].pos = act[i].pos; req[i].spd = 1500; req[i].acc = 50; }

void torqueAll(bool on) {
  cancelPendingThumb();
  for (int i = 0; i < N_ACT; i++) {
    if (!act[i].online) { if (on) Serial.printf("WARN %s offline: not enabled\n", ACT_NAME[i]); continue; }
    if (on && act[i].fault) { Serial.printf("WARN %s faulted (CLEAR FAULT): not enabled\n", ACT_NAME[i]); continue; }
    if (on) {                               // no jump to a stale goal: hold the current position
      holdHere(i);
      st.WritePosEx(SERVO_ID[i], act[i].pos, 1500, 50);
      if (act[i].mode != M_FAULT) act[i].mode = M_IDLE;
    } else if (act[i].mode != M_FAULT) act[i].mode = M_IDLE;   // grasps are abandoned
    st.EnableTorque(SERVO_ID[i], on ? 1 : 0);
    act[i].tq = on;
  }
  torque_on = on;
}
float tensionN(int i) { return fabsf((float)act[i].load) / 1000.0f * STALL_NM * 1000.0f / SPOOL_R_MM[i]; }

// Configure one servo (boot and every reconnect): EEPROM max voltage and max torque (only written
// when different, to spare the EEPROM), torque off, RAM torque limit written unconditionally.
bool servoConfig(int i) {
  uint8_t id = SERVO_ID[i];
  if (st.Ping(id) == -1) return false;
  int vmax = st.readByte(id, REG_MAX_INPUT_VOLTAGE);
  int tmax = st.readWord(id, REG_MAX_TORQUE_L);
  if (vmax != VMAX_SETTING || tmax != TORQUE_PEAK_PERMIL) {
    st.unLockEprom(id);
    if (vmax != VMAX_SETTING) st.writeByte(id, REG_MAX_INPUT_VOLTAGE, VMAX_SETTING);
    if (tmax != TORQUE_PEAK_PERMIL) st.writeWord(id, REG_MAX_TORQUE_L, TORQUE_PEAK_PERMIL);
    st.LockEprom(id);
  }
  st.EnableTorque(id, 0);
  act[i].torque_lim = min(act[i].torque_lim, min(TORQUE_PEAK_PERMIL, act[i].cap));
  st.writeWord(id, SMS_STS_TORQUE_LIMIT_L, act[i].torque_lim);   // never run at the factory 100 %
  act[i].online = true; act[i].tq = false; act[i].fails = 0;
  if (st.FeedBack(id) != -1) act[i].pos = st.ReadPos(-1);
  holdHere(i);
  if (act[i].mode != M_FAULT) act[i].mode = M_IDLE;
  return true;
}
void servoBootConfig() {
  for (int i = 0; i < N_ACT; i++)
    if (!servoConfig(i)) Serial.printf("WARN servo ID%d (%s) not responding (re-probed every %lu ms)\n",
                                       SERVO_ID[i], ACT_NAME[i], (unsigned long)PROBE_MS);
}
void probeOffline() {                       // one offline servo per call, round robin
  static uint8_t next = 0;
  for (int k = 0; k < N_ACT; k++) {
    int i = (next + k) % N_ACT;
    if (act[i].online) continue;
    next = (i + 1) % N_ACT;
    if (servoConfig(i))
      Serial.printf("WARN servo ID%d (%s) online: configured, torque OFF%s\n", SERVO_ID[i], ACT_NAME[i],
                    torque_on ? " (send TORQUE ON to enable)" : "");
    return;
  }
}

void readServos() {
  for (int i = 0; i < N_ACT; i++) {
    if (!act[i].online) continue;
    if (st.FeedBack(SERVO_ID[i]) != -1) {
      act[i].fails = 0;
      act[i].pos = st.ReadPos(-1);
      int l = st.ReadLoad(-1);
      act[i].load = (l > 1000) ? -(l - 1024) : l;     // some lib versions return sign in bit 10
      act[i].volt = st.ReadVoltage(-1) / 10.0f;
      act[i].temp = st.ReadTemper(-1);
      act[i].amps = st.ReadCurrent(-1) * 0.0065f;     // 6.5 mA per unit
    } else if (++act[i].fails >= OFFLINE_AFTER_FAILS) {
      act[i].online = false; act[i].tq = false;
      Serial.printf("WARN servo ID%d (%s) lost: offline\n", SERVO_ID[i], ACT_NAME[i]);
    }
  }
}

// ------------------------------------------------------------------ poses
struct Pose { const char* name; int16_t c[N_ACT]; uint16_t thumb_delay_ms; };
//                       thumbF index middle ring little spread thumbA
static const Pose POSES[] = {
  {"open",   {   0,    0,    0,    0,    0,    0,  300}, 0},
  {"relax",  { 250,  250,  280,  300,  320,  100,  300}, 0},
  {"fist",   { 800, 1000, 1000, 1000, 1000,    0,  650}, 350},
  {"point",  { 800,    0, 1000, 1000, 1000,    0,  700}, 0},
  {"pinch",  { 560,  560,  950,  950,  950,    0,  950}, 0},
  {"tripod", { 520,  520,  520,  950,  950,    0, 1000}, 0},
  {"spread", {   0,    0,    0,    0,    0, 1000,    0}, 0},
  {"ok",     { 600,  620,    0,    0,    0,  500,  900}, 0},
  {"count1", { 800,    0, 1000, 1000, 1000,    0,  700}, 0},
  {"count2", { 800,    0,    0, 1000, 1000,    0,  700}, 0},   // spread 0: interlock (curled ring/little)
  {"count3", { 800,    0,    0,    0, 1000,    0,  700}, 0},
  {"count4", { 850,    0,    0,    0,    0,  600,  800}, 0},
  {"count5", {   0,    0,    0,    0,    0,  800,    0}, 0},
};
static const int N_POSES = sizeof(POSES) / sizeof(POSES[0]);

bool applyPose(const String& nm) {
  for (int p = 0; p < N_POSES; p++) {
    if (nm.equalsIgnoreCase(POSES[p].name)) {
      cancelPendingThumb();
      for (int i = 0; i < N_ACT; i++) {
        if (act[i].fault) continue;
        act[i].mode = M_MOVE; setTorqueLimit(i, TORQUE_MOVE_PERMIL);
        if (POSES[p].thumb_delay_ms && (i == 0 || i == 6)) continue;
        moveTo(i, POSES[p].c[i]);
      }
      if (POSES[p].thumb_delay_ms) {
        pending_thumb_c[0] = POSES[p].c[0]; pending_thumb_c[1] = POSES[p].c[6];
        pending_thumb_at = millis() + POSES[p].thumb_delay_ms;
        pending_thumb = true;
      }
      return true;
    }
  }
  return false;
}

// ------------------------------------------------------------------ force-limited grasp
// Per digit: close at moderate speed; contact = FSR > 0.3 N or |load| > contact threshold;
// then squeeze slowly until FSR >= target or estimated tension reaches the target-equivalent,
// then hold with the hold torque cap and a small position preload.
static const uint16_t CONTACT_LOAD_PERMIL = 180;
float grasp_force = 4.0f;
int fsrOf(int i) { return (i <= 4) ? i : -1; }   // thumb_flex..little have pads 0..4

void startGrasp(const String& type, float force) {
  grasp_force = constrain(force, 0.5f, 12.0f);
  bool use[N_ACT] = {false};
  int16_t abd = 900;
  if (type == "power") { for (int i = 0; i <= 4; i++) use[i] = true; abd = 700; }
  else if (type == "pinch") { use[0] = use[1] = true; abd = 950; }
  else if (type == "tripod") { use[0] = use[1] = use[2] = true; abd = 1000; }
  else { Serial.println("ERR grasp type: power|pinch|tripod"); return; }
  cancelPendingThumb();
  for (int i = 0; i < N_ACT; i++) {                // non-grasping digits: plain moves
    if (act[i].fault || (i <= 4 && use[i])) continue;
    act[i].mode = M_MOVE; setTorqueLimit(i, TORQUE_MOVE_PERMIL);
  }
  if (type == "pinch") { moveTo(2, 950); moveTo(3, 950); moveTo(4, 950); }
  if (type == "tripod") { moveTo(3, 950); moveTo(4, 950); }
  if (!act[6].fault) moveTo(6, abd);
  if (!act[5].fault) moveTo(5, 0);
  for (int i = 0; i <= 4; i++) {
    if (!use[i]) continue;
    if (act[i].fault) { Serial.printf("WARN %s faulted: not grasping\n", ACT_NAME[i]); continue; }
    act[i].mode = M_GRASP_CLOSE;
    act[i].force_target = grasp_force;
    setTorqueLimit(i, TORQUE_PEAK_PERMIL);
    moveTo(i, 1000, 2000, 60);                     // ring/little/index wait at 600 if spread is still out
  }
  Serial.printf("OK GRASP %s %.1f N\n", type.c_str(), grasp_force);
}

void graspStep(int i) {
  Act& a = act[i];
  if (!a.online || !a.tq || a.fault) return;
  int f = fsrOf(i);
  float fN = (f >= 0) ? fsr_N[f] : 0;
  int dir = closeDir(i);
  // target tension equivalent of the fingertip force (pad pinch lever ~66 mm, MCP arm 9 mm, eta 0.78)
  float t_target = a.force_target * 66.0f / (9.0f * 0.78f) + EXT_RETURN_PRELOAD_N;
  switch (a.mode) {
    case M_GRASP_CLOSE:
      if (fN > 0.3f || abs(a.load) > CONTACT_LOAD_PERMIL) {
        a.mode = M_GRASP_SQUEEZE;
        a.goal = a.pos + dir * 120;
        writePos(i, a.goal, 300, 30);
      } else if (posToClosure(i, a.pos) >= 990) {
        a.mode = M_HOLD; setTorqueLimit(i, TORQUE_HOLD_PERMIL);      // closed on nothing
      }
      break;
    case M_GRASP_SQUEEZE: {
      bool force_ok = (f >= 0 && fN >= a.force_target) || tensionN(i) >= t_target;
      if (force_ok) {
        a.goal = a.pos + dir * 25;                                    // small preload
        writePos(i, a.goal, 300, 30);
        a.mode = M_HOLD;
        setTorqueLimit(i, TORQUE_HOLD_PERMIL);
      } else if (abs(a.pos - a.goal) < 15) {              // reached squeeze goal: nudge further
        a.goal += dir * 60;
        if (posToClosure(i, a.goal) > 1050) { a.mode = M_HOLD; setTorqueLimit(i, TORQUE_HOLD_PERMIL); }
        else writePos(i, a.goal, 300, 30);
      }
      break; }
    case M_HOLD:
      if (f >= 0 && fN > a.force_target * 1.6f) {         // over-squeeze (object shifted): back off
        int16_t ng = a.goal - dir * 10;
        if (posToClosure(i, ng) >= 0) {                   // never past the calibrated open position
          a.goal = ng;
          writePos(i, a.goal, 200, 20);
        }
      }
      break;
    default: break;
  }
  if (a.mode == M_GRASP_SQUEEZE || a.mode == M_HOLD) req[i].pos = a.goal;   // keep the interlock informed
}

void releaseAll() {
  for (int i = 0; i < N_ACT; i++) { if (act[i].fault) continue; act[i].mode = M_MOVE; setTorqueLimit(i, TORQUE_MOVE_PERMIL); }
  applyPose("open");
}

// ------------------------------------------------------------------ protections
void protect() {
  uint32_t now = millis();
  for (int i = 0; i < N_ACT; i++) {
    Act& a = act[i];
    if (!a.online) continue;
    if (a.peak_since && now - a.peak_since > PEAK_MAX_MS) setTorqueLimit(i, TORQUE_HOLD_PERMIL);
    if (a.temp >= TEMP_TRIP_C && !a.fault) {               // latched: printed once, CLEAR FAULT to reset
      st.EnableTorque(SERVO_ID[i], 0);
      a.fault = true; a.tq = false; a.mode = M_FAULT;
      Serial.printf("FAULT %s overtemperature %.0fC: torque off (latched, CLEAR FAULT when cool)\n", ACT_NAME[i], a.temp);
    }
    if (a.temp >= TEMP_DERATE_C && !a.therm_derate) {
      a.therm_derate = true;
      Serial.printf("WARN %s %.0fC: torque derated\n", ACT_NAME[i], a.temp);
    } else if (a.temp < TEMP_RECOVER_C && a.therm_derate) a.therm_derate = false;
    if (a.amps > CURRENT_DERATE_A) {
      a.curok_since = 0;
      if (!a.overcur_since) a.overcur_since = now;
      else if (now - a.overcur_since > 1000 && !a.cur_derate) {
        a.cur_derate = true;
        Serial.printf("WARN %s overcurrent %.2fA: derated\n", ACT_NAME[i], a.amps);
      }
    } else {
      a.overcur_since = 0;
      if (a.cur_derate) {
        if (!a.curok_since) a.curok_since = now;
        else if (now - a.curok_since > 5000) { a.cur_derate = false; a.curok_since = 0; }
      }
    }
    uint16_t cap = (a.therm_derate || a.cur_derate) ? TORQUE_DERATE_PERMIL : TORQUE_PEAK_PERMIL;
    if (cap != a.cap) {                                    // sticky: setTorqueLimit clamps to a.cap
      a.cap = cap;
      if (a.torque_lim > cap) setTorqueLimit(i, cap);
    }
  }
  static uint32_t lastWarn = 0;
  if (vbat > 3.0f && vbat < VBAT_SOFTSTOP) {
    bool any = false;
    for (int i = 0; i < N_ACT; i++) if (act[i].mode == M_HOLD || act[i].mode == M_GRASP_SQUEEZE) any = true;
    if (any) { releaseAll(); Serial.println("WARN battery soft-stop: grasp released"); }
  }
  if (vbat > 3.0f && vbat < VBAT_WARN && now - lastWarn > 10000) {
    lastWarn = now; Serial.printf("WARN battery low %.2f V\n", vbat);
  }
}

// ------------------------------------------------------------------ parsing helpers
int actIndex(const String& s) {
  for (int i = 0; i < N_ACT; i++) if (s.equalsIgnoreCase(ACT_NAME[i])) return i;
  if (s.length() == 1 && isDigit(s[0])) return s.toInt() < N_ACT ? s.toInt() : -1;
  return -1;
}
String tok(String& s) {
  s.trim(); int sp = s.indexOf(' ');
  String t = sp < 0 ? s : s.substring(0, sp);
  s = sp < 0 ? "" : s.substring(sp + 1);
  return t;
}

// ------------------------------------------------------------------ calibration routine
// CAL AUTO <act|all>: drives each actuator slowly toward open until the load rises (mechanical
// stop: finger straight against its extension stop), then toward closed until the load rises
// (full curl), stores both with a 2 % margin. Requires TORQUE ON and tensioned tendons (see docs).
// The spread is retracted first (fingers curl fully during CAL); CAL AUTO spread needs the
// fingers open. Protections keep running during the (blocking) seek.
static const int CAL_MIN_SPAN = 300;               // counts (~26 deg of spool); less = no real travel
bool cal_abort = false;
bool seekStop(int i, int dir, int16_t& found) {
  int16_t p = act[i].pos;
  setTorqueLimit(i, 220);
  for (int step = 0; step < 400; step++) {
    p += dir * 12;
    act[i].goal = p; req[i].pos = p;
    if (!writePos(i, p, 600, 20)) return false;
    delay(25);
    readServos();
    pollAnalog();
    protect();
    if (!act[i].online || act[i].fault) return false;
    if (Serial.available() && Serial.peek() == 'x') { Serial.read(); cal_abort = true; return false; }
    if (abs(act[i].load) > 160 || abs(act[i].pos - p) > 60) { found = act[i].pos; return true; }
  }
  return false;
}
bool waitSettled(int i, int target_closure, int tol, uint32_t timeout_ms) {
  uint32_t t0 = millis();
  while (millis() - t0 < timeout_ms) {
    delay(20); readServos();
    if (abs(posToClosure(i, act[i].pos) - target_closure) <= tol) return true;
  }
  return false;
}
bool calAuto(int i) {
  if (!act[i].online) { Serial.printf("ERR CAL %s offline\n", ACT_NAME[i]); return false; }
  if (!act[i].tq) { Serial.printf("ERR CAL %s torque not enabled\n", ACT_NAME[i]); return false; }
  if (i == SPREAD_ACT) {
    for (int k = 0; k < 3; k++) {
      int f = SPREAD_FINGERS[k];
      if (posToClosure(f, act[f].pos) > SPREAD_FREE_CURL) {
        Serial.printf("ERR CAL spread: open %s first (spread interlock)\n", ACT_NAME[f]); return false;
      }
    }
  } else if (isSpreadFinger(i)) {
    act[SPREAD_ACT].mode = M_MOVE; moveTo(SPREAD_ACT, 0, 1500, 50);
    if (!act[SPREAD_ACT].online || !waitSettled(SPREAD_ACT, 0, 50, 2000)) {
      Serial.printf("ERR CAL %s: spread did not retract (interlock)\n", ACT_NAME[i]); return false;
    }
  }
  act[i].mode = M_MOVE;
  int dir = closeDir(i);
  int16_t o, c;
  Serial.printf("CAL %s: seeking open stop (send x to abort)\n", ACT_NAME[i]);
  if (!seekStop(i, -dir, o)) { Serial.printf("ERR CAL %s: open stop not found\n", ACT_NAME[i]); holdHere(i); return false; }
  act[i].goal = req[i].pos = o + dir * 40;
  writePos(i, act[i].goal, 800, 30); delay(400); readServos();
  Serial.printf("CAL %s: seeking closed stop\n", ACT_NAME[i]);
  if (!seekStop(i, dir, c)) { Serial.printf("ERR CAL %s: closed stop not found\n", ACT_NAME[i]); holdHere(i); return false; }
  int16_t span = c - o, m = span / 50;
  setTorqueLimit(i, TORQUE_MOVE_PERMIL);
  if (abs(span) < CAL_MIN_SPAN || (span > 0) != (dir > 0)) {
    act[i].goal = req[i].pos = o; writePos(i, o, 1500, 50);
    waitSettled(i, posToClosure(i, o), 30, 2000);
    Serial.printf("ERR CAL %s: span %d counts implausible (tendons tensioned? torque on?), not stored\n", ACT_NAME[i], span);
    return false;
  }
  cal.open_cnt[i] = o + m; cal.close_cnt[i] = c - m;
  act[i].goal = req[i].pos = cal.open_cnt[i];
  writePos(i, cal.open_cnt[i], 1500, 50);
  waitSettled(i, 0, 30, 2000);                     // back at open before the next actuator (spread!) runs
  Serial.printf("OK CAL %s open=%d closed=%d (%.0f deg spool)\n", ACT_NAME[i], cal.open_cnt[i], cal.close_cnt[i],
                abs(span) * 360.0f / 4096.0f);
  if (abs(span) > 3600) Serial.println("WARN span near one turn: re-centre with CAL CENTER");
  return true;
}
void calAutoCmd(const String& a) {
  int first, last;
  if (a.equalsIgnoreCase("all")) { first = 0; last = N_ACT - 1; }
  else { int i = actIndex(a); if (i < 0) { Serial.println("ERR actuator"); return; } first = last = i; }
  if (!torque_on) { Serial.println("ERR CAL AUTO needs TORQUE ON"); return; }
  for (int i = 0; i < N_ACT; i++)
    if (act[i].mode == M_GRASP_CLOSE || act[i].mode == M_GRASP_SQUEEZE || act[i].mode == M_HOLD) {
      Serial.println("ERR CAL AUTO: RELEASE first"); return;
    }
  cancelPendingThumb();
  cal_abort = false;
  int ok = 0, n = 0;
  for (int i = first; i <= last && !cal_abort; i++) { n++; if (calAuto(i)) ok++; }
  if (cal_abort) Serial.printf("ERR CAL AUTO aborted (%d/%d ok)\n", ok, n);
  else if (ok == n) Serial.printf("OK CAL AUTO %d/%d (CAL SAVE to keep)\n", ok, n);
  else Serial.printf("ERR CAL AUTO %d/%d ok (failed actuators keep their old values)\n", ok, n);
}

// ------------------------------------------------------------------ command parser
void printState(bool full) {
  Serial.printf("ST t=%lu mode=", (unsigned long)millis());
  for (int i = 0; i < N_ACT; i++) Serial.printf("%s%s", MODE_NAME[act[i].mode], i < N_ACT - 1 ? "," : "");
  Serial.print(" pos=");
  for (int i = 0; i < N_ACT; i++) Serial.printf("%d%s", posToClosure(i, act[i].pos), i < N_ACT - 1 ? "," : "");
  Serial.print(" tension=");
  for (int i = 0; i < N_ACT; i++) Serial.printf("%.1f%s", tensionN(i), i < N_ACT - 1 ? "," : "");
  Serial.print(" fsr=");
  for (int i = 0; i < N_FSR; i++) Serial.printf("%.2f%s", fsr_N[i], i < N_FSR - 1 ? "," : "");
  Serial.printf(" vbat=%.2f", vbat);
  if (full) {
    Serial.print(" temp=");
    for (int i = 0; i < N_ACT; i++) Serial.printf("%.0f%s", act[i].temp, i < N_ACT - 1 ? "," : "");
    Serial.print(" amps=");
    for (int i = 0; i < N_ACT; i++) Serial.printf("%.2f%s", act[i].amps, i < N_ACT - 1 ? "," : "");
    Serial.print(" tlim=");
    for (int i = 0; i < N_ACT; i++) Serial.printf("%d%s", act[i].torque_lim, i < N_ACT - 1 ? "," : "");
    Serial.print(" online=");
    for (int i = 0; i < N_ACT; i++) Serial.printf("%d%s", act[i].online ? 1 : 0, i < N_ACT - 1 ? "," : "");
  }
  Serial.println();
}
void help() {
  Serial.println(F(
    "TDH-7 commands (case-insensitive, one per line). Actuators: thumb_flex index middle ring little spread thumb_abd (or 0-6)\n"
    "  PING                      -> OK PONG\n"
    "  STATUS                    one state line (pos = closure 0-1000, tension N, fsr N, vbat V, temp, amps, torque limits, online)\n"
    "  STREAM <hz>               periodic ST lines (0 = off, max 50)\n"
    "  TORQUE ON|OFF             ON holds every online, non-faulted servo at its current position\n"
    "  POS <act> <0-1000> [speed 0-4000]\n"
    "  MOVE <c0> <c1> ... <c6>   all seven closures\n"
    "  POSE <name>               open relax fist point pinch tripod spread ok count1..count5\n"
    "  GRASP <power|pinch|tripod> <force_N>   force-limited close and hold (torque must be ON)\n"
    "  RELEASE                   open everything, restore move torque\n"
    "  JOG <act> <counts>        raw step for setup (torque must be ON; spread interlock applies)\n"
    "  CAL CENTER <act>          set the current horn angle as 2048 (do at mid-travel, before tendon tie-off)\n"
    "  CAL AUTO <act|all>        find open/closed stops with low torque, store with margin (torque must be ON)\n"
    "  CAL SET <act> <open> <closed> | CAL SHOW | CAL SAVE | CAL DEFAULTS\n"
    "  FSR TARE                  zero all pads (no contact)\n"
    "  FSR SCALE <finger0-4> <known_N>   scale one pad from a known load\n"
    "  CLEAR FAULT               clear latched overtemperature faults of servos below 60 C (then TORQUE ON)\n"
    "  POWEROFF                  drop the hardware latch (whole system off)\n"
    "  Spread interlock: spread is limited while index/ring/little curl > 600; fingers wait at 600 until spread retracts.\n"
    "  HELP"));
}
void handle(String line) {
  line.trim(); if (!line.length()) return;
  String rest = line;
  String c = tok(rest); c.toUpperCase();
  if (c == "PING") Serial.println("OK PONG");
  else if (c == "HELP") help();
  else if (c == "STATUS") printState(true);
  else if (c == "STREAM") {
    long hz = tok(rest).toInt();                 // NOT inside constrain(): it is a macro
    hz = constrain(hz, 0L, 50L);
    stream_ms = hz ? 1000 / hz : 0; Serial.printf("OK STREAM %ld\n", hz);
  }
  else if (c == "TORQUE") { String a = tok(rest); a.toUpperCase(); torqueAll(a == "ON"); Serial.printf("OK TORQUE %s\n", torque_on ? "ON" : "OFF"); }
  else if (c == "POS") {
    int i = actIndex(tok(rest)); int v = tok(rest).toInt(); String s = tok(rest);
    if (i < 0) { Serial.println("ERR actuator"); return; }
    if (act[i].fault) { Serial.printf("ERR %s faulted (CLEAR FAULT)\n", ACT_NAME[i]); return; }
    long spd = s.length() ? s.toInt() : 3400;
    spd = constrain(spd, 0L, 4000L);
    if (i == 0 || i == 6) cancelPendingThumb();
    act[i].mode = M_MOVE; setTorqueLimit(i, TORQUE_MOVE_PERMIL);
    moveTo(i, v, (uint16_t)spd); Serial.printf("OK POS %s %d\n", ACT_NAME[i], v);
  }
  else if (c == "MOVE") {
    int v[N_ACT];
    for (int i = 0; i < N_ACT; i++) { String t = tok(rest); if (!t.length()) { Serial.println("ERR need 7 values"); return; } v[i] = t.toInt(); }
    cancelPendingThumb();
    for (int i = 0; i < N_ACT; i++) { if (act[i].fault) continue; act[i].mode = M_MOVE; setTorqueLimit(i, TORQUE_MOVE_PERMIL); moveTo(i, v[i]); }
    Serial.println("OK MOVE");
  }
  else if (c == "POSE") { String n = tok(rest); Serial.println(applyPose(n) ? "OK POSE " + n : "ERR unknown pose"); }
  else if (c == "GRASP") {
    if (!torque_on) { Serial.println("ERR GRASP needs TORQUE ON"); return; }
    if (vbat > 3.0f && vbat < VBAT_SOFTSTOP) { Serial.println("ERR battery too low for grasp"); return; }
    String t = tok(rest); t.toLowerCase(); float f = tok(rest).toFloat(); startGrasp(t, f > 0 ? f : 4.0f);
  }
  else if (c == "RELEASE") { releaseAll(); Serial.println("OK RELEASE"); }
  else if (c == "JOG") {
    int i = actIndex(tok(rest)); int d = tok(rest).toInt();
    if (i < 0) { Serial.println("ERR actuator"); return; }
    if (!torque_on || !act[i].tq) { Serial.printf("ERR JOG %s: torque not enabled\n", ACT_NAME[i]); return; }
    int16_t p = act[i].pos + d;
    int cl = posToClosure(i, p);
    if ((i == SPREAD_ACT && cl > spreadAllowed() + 5) || fingerBlocked(i, cl)) {
      Serial.printf("ERR JOG %s blocked by spread interlock\n", ACT_NAME[i]); return;
    }
    if (i == 0 || i == 6) cancelPendingThumb();
    act[i].mode = M_MOVE;
    req[i].pos = p; req[i].spd = 600; req[i].acc = 20;
    act[i].goal = p; writePos(i, p, 600, 20);
    Serial.printf("OK JOG %s %d\n", ACT_NAME[i], d);
  }
  else if (c == "CAL") {
    String s = tok(rest); s.toUpperCase();
    if (s == "CENTER") { int i = actIndex(tok(rest)); if (i < 0) { Serial.println("ERR actuator"); return; }
      st.CalibrationOfs(SERVO_ID[i]); Serial.printf("OK CENTER %s\n", ACT_NAME[i]); }
    else if (s == "AUTO") calAutoCmd(tok(rest));
    else if (s == "SET") { int i = actIndex(tok(rest)); if (i < 0) { Serial.println("ERR actuator"); return; }
      cal.open_cnt[i] = tok(rest).toInt(); cal.close_cnt[i] = tok(rest).toInt(); Serial.println("OK CAL SET (CAL SAVE to keep)"); }
    else if (s == "SHOW") { for (int i = 0; i < N_ACT; i++) Serial.printf("%s open=%d closed=%d\n", ACT_NAME[i], cal.open_cnt[i], cal.close_cnt[i]);
      for (int i = 0; i < N_FSR; i++) Serial.printf("fsr%d scale=%.4f tare=%.2f\n", i, cal.fsr_scale[i], cal.fsr_tare[i]); }
    else if (s == "SAVE") { calSave(); Serial.println("OK CAL SAVED"); }
    else if (s == "DEFAULTS") { calDefaults(); Serial.println("OK CAL DEFAULTS (not saved)"); }
    else Serial.println("ERR CAL CENTER|AUTO|SET|SHOW|SAVE|DEFAULTS");
  }
  else if (c == "FSR") {
    String s = tok(rest); s.toUpperCase();
    if (s == "TARE") { for (int i = 0; i < N_FSR; i++) cal.fsr_tare[i] += fsr_N[i]; Serial.println("OK FSR TARE (CAL SAVE to keep)"); }
    else if (s == "SCALE") { String si = tok(rest); int i = (si.length() == 1 && isDigit(si[0])) ? (int)si.toInt() : -1;
      float known = tok(rest).toFloat();
      if (i < 0 || i >= N_FSR || known <= 0 || fsr_N[i] + cal.fsr_tare[i] <= 0.01f) { Serial.println("ERR FSR SCALE <0-4> <N> with load applied"); return; }
      cal.fsr_scale[i] *= known / (fsr_N[i] + cal.fsr_tare[i]); Serial.printf("OK FSR%d scale=%.4f\n", i, cal.fsr_scale[i]); }
    else Serial.println("ERR FSR TARE|SCALE");
  }
  else if (c == "CLEAR") {
    String s = tok(rest); s.toUpperCase();
    if (s != "FAULT") { Serial.println("ERR CLEAR FAULT"); return; }
    int cleared = 0, hot = 0;
    for (int i = 0; i < N_ACT; i++) {
      if (!act[i].fault) continue;
      if (act[i].temp < TEMP_DERATE_C) { act[i].fault = false; act[i].mode = M_IDLE; holdHere(i); cleared++; }
      else hot++;
    }
    Serial.printf("OK CLEAR FAULT %d cleared, %d still hot (TORQUE ON to re-enable)\n", cleared, hot);
  }
  else if (c == "POWEROFF") { Serial.println("OK POWEROFF"); Serial.flush(); torqueAll(false);
    adsWrite(ADS_ADDR[2], 0x02, 0x7FFE);           // Lo just below full scale: every conversion is "low"
    adsWrite(ADS_ADDR[2], 0x01, ADS_CMP_CFG_FAST); }
  else Serial.println("ERR unknown command (HELP)");
}

// ------------------------------------------------------------------ setup / loop
void setup() {
  Serial.begin(115200);
  Serial1.begin(1000000, SERIAL_8N1, S_RXD, S_TXD);
  st.pSerial = &Serial1;
  st.IOTimeOut = 10;                                // ms; library default 100 ms stalls the loop on a missing servo
  Wire.begin(I2C_SDA, I2C_SCL, 400000);
  delay(300);
  calLoad();
  adsBatteryComparator(VBAT_HW_OFF);
  adsStartSingle(0, 0); adsStartSingle(1, 0);
  for (int i = 0; i < N_ACT; i++) { req[i].pos = 2048; req[i].spd = 3400; req[i].acc = 120; }
  servoBootConfig();
  readServos();
  for (int i = 0; i < N_ACT; i++) if (act[i].online) holdHere(i);
  Serial.println("TDH-7 ready. Torque is OFF. Type HELP.");
}

void loop() {
  static uint32_t last = 0, last_probe = 0;
  while (Serial.available()) {
    char ch = Serial.read();
    if (ch == '\n' || ch == '\r') { if (rx.length()) handle(rx); rx = ""; }
    else if (rx.length() < 200) rx += ch;
  }
  uint32_t now = millis();
  if (now - last < 10) return;                 // 100 Hz control loop
  last = now;
  readServos();
  if (now - last_probe >= PROBE_MS) { last_probe = now; probeOffline(); }
  pollAnalog();
  if (torque_on) for (int i = 0; i <= 4; i++) graspStep(i);
  if (torque_on) spreadInterlock();
  if (pending_thumb && (int32_t)(now - pending_thumb_at) >= 0) {   // wrap-safe
    pending_thumb = false;
    if (!act[0].fault) moveTo(0, pending_thumb_c[0]);
    if (!act[6].fault) moveTo(6, pending_thumb_c[1]);
  }
  protect();
  if (stream_ms && now - last_stream >= stream_ms) {   // phase-accumulating: 30 Hz averages 30 Hz on the 10 ms loop
    last_stream = (now - last_stream > 2u * stream_ms) ? now : last_stream + stream_ms;
    printState(false);
  }
}
