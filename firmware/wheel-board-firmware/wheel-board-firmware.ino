// Firmware of the Sesame Wheel Board (hardware/pcb/wheel-board): four N20 wheels with encoders,
// commanded over the HOST UART or USB with the text lines described in README.md.
//
// Arduino IDE: ESP32 core 3.x or newer, board "ESP32S3 Dev Module", USB CDC On Boot enabled,
// Flash Size 16MB. No extra libraries. Control logic is in wheel-control.h.
#include <Preferences.h>
#include <Wire.h>
#include <driver/pulse_cnt.h>
#include <esp_task_wdt.h>
#include "wheel-control.h"

#if ESP_ARDUINO_VERSION_MAJOR < 3
#error "Needs the ESP32 Arduino core 3.0 or newer"
#endif
#if !CONFIG_IDF_TARGET_ESP32S3
#error "Select an ESP32-S3 board"
#endif

// --- Pins, order FL, FR, RL, RR (hardware/pcb/wheel-board/README.md) ---
const uint8_t PIN_IN1[4] = {9, 13, 11, 21}, PIN_IN2[4] = {10, 14, 12, 47};
const uint8_t PIN_ENC_A[4] = {15, 40, 17, 38}, PIN_ENC_B[4] = {16, 41, 18, 39};
const uint8_t PIN_SDA = 48, PIN_SCL = 42, PIN_NSLEEP = 8, PIN_NFAULT = 7;
const uint8_t PIN_UART_TX = 4, PIN_UART_RX = 5, PIN_LED = 2;

const uint32_t PWM_HZ = 20000;  // above hearing
const uint8_t PWM_BITS = 10;
const uint32_t STEP_US = 10000;
const float SHUNT_OHM = 0.005f;
const uint8_t INA_ADDR = 0x40, IMU_ADDR = 0x68;

Controller ctl;
Preferences prefs;
pcnt_unit_handle_t pcnt[4];
bool inaOk = false, imuOk = false;
float vbat = 0, amps = 0;
float gyroBias = 0, gyroZ = 0, tiltDeg = 0;
bool biasDone = false;
float biasSum = 0, biasMin = 0, biasMax = 0;
int biasN = 0;

// --- I2C ---
bool writeReg(uint8_t dev, uint8_t reg, uint8_t v) {
  Wire.beginTransmission(dev);
  Wire.write(reg);
  Wire.write(v);
  return Wire.endTransmission() == 0;
}
bool readRegs(uint8_t dev, uint8_t reg, uint8_t *b, uint8_t n) {
  Wire.beginTransmission(dev);
  Wire.write(reg);
  if (Wire.endTransmission(false) != 0 || Wire.requestFrom(dev, n) != n) return false;
  for (uint8_t i = 0; i < n; i++) b[i] = Wire.read();
  return true;
}
int16_t be16(const uint8_t *b) { return (int16_t)(b[0] << 8 | b[1]); }

bool inaBegin() {
  uint8_t id[2];
  if (!readRegs(INA_ADDR, 0xFE, id, 2) || be16(id) != 0x5449) return false;
  Wire.beginTransmission(INA_ADDR);  // average of 16, 332 us each, bus and shunt, continuous
  Wire.write(0x00);
  Wire.write(0x44);
  Wire.write(0x97);
  return Wire.endTransmission() == 0;
}
void inaRead() {
  uint8_t s[2], v[2];
  inaOk = readRegs(INA_ADDR, 0x01, s, 2) && readRegs(INA_ADDR, 0x02, v, 2);
  if (!inaOk) return;
  amps = be16(s) * 2.5e-6f / SHUNT_OHM;
  vbat = (uint16_t)be16(v) * 1.25e-3f;
}

bool imuBegin() {
  uint8_t id;
  if (!readRegs(IMU_ADDR, 0x75, &id, 1) || id != 0x47) return false;
  writeReg(IMU_ADDR, 0x11, 0x01);  // soft reset
  delay(2);
  bool ok = writeReg(IMU_ADDR, 0x4F, 0x27)    // gyro 1000 deg/s, 200 Hz
            && writeReg(IMU_ADDR, 0x50, 0x47)  // accelerometer 4 g, 200 Hz
            && writeReg(IMU_ADDR, 0x4E, 0x0F); // both on, low noise
  delay(50);
  return ok;
}
void imuRead() {
  uint8_t b[12];
  imuOk = readRegs(IMU_ADDR, 0x1F, b, 12);
  if (!imuOk) return;
  float ax = be16(b), ay = be16(b + 2), az = be16(b + 4);
  float g = sqrtf(ax * ax + ay * ay + az * az);
  if (g > 0) tiltDeg += 0.1f * (degrees(acosf(constrain(az / g, -1.0f, 1.0f))) - tiltDeg);
  float z = radians(be16(b + 10) / 32.8f);
  // zero of the gyro: the first second in which the robot does not move
  if (!biasDone) {
    if (!biasN) biasMin = biasMax = z, biasSum = 0;
    biasMin = min(biasMin, z);
    biasMax = max(biasMax, z);
    biasSum += z;
    if (biasMax - biasMin > radians(2.0f)) biasN = 0;
    else if (++biasN == 100) gyroBias = biasSum / 100, biasDone = true;
  }
  gyroZ = z - gyroBias;
}

// --- Motors and encoders ---
void motorWrite(int k, float duty) {
  // one input stays high and the other is pulsed: the motor brakes between pulses, which keeps
  // the speed proportional to the duty, and zero is a brake
  const uint32_t full = 1u << PWM_BITS;
  uint32_t low = full - (uint32_t)lroundf(fabsf(duty) * full);
  ledcWrite(PIN_IN1[k], duty >= 0 ? full : low);
  ledcWrite(PIN_IN2[k], duty >= 0 ? low : full);
}
void encoderBegin(int k) {
  pcnt_unit_config_t uc = {};
  uc.low_limit = -30000;
  uc.high_limit = 30000;
  uc.flags.accum_count = 1;
  ESP_ERROR_CHECK(pcnt_new_unit(&uc, &pcnt[k]));
  pcnt_glitch_filter_config_t fc = {};
  fc.max_glitch_ns = 1000;
  ESP_ERROR_CHECK(pcnt_unit_set_glitch_filter(pcnt[k], &fc));
  for (int i = 0; i < 2; i++) {
    pcnt_chan_config_t cc = {};
    cc.edge_gpio_num = i ? PIN_ENC_B[k] : PIN_ENC_A[k];
    cc.level_gpio_num = i ? PIN_ENC_A[k] : PIN_ENC_B[k];
    pcnt_channel_handle_t ch;
    ESP_ERROR_CHECK(pcnt_new_channel(pcnt[k], &cc, &ch));
    auto up = PCNT_CHANNEL_EDGE_ACTION_INCREASE, down = PCNT_CHANNEL_EDGE_ACTION_DECREASE;
    ESP_ERROR_CHECK(pcnt_channel_set_edge_action(ch, i ? up : down, i ? down : up));
    ESP_ERROR_CHECK(pcnt_channel_set_level_action(ch, PCNT_CHANNEL_LEVEL_ACTION_KEEP,
                                                  PCNT_CHANNEL_LEVEL_ACTION_INVERSE));
  }
  // the limits have to be watch points for the count to go on past them
  ESP_ERROR_CHECK(pcnt_unit_add_watch_point(pcnt[k], uc.low_limit));
  ESP_ERROR_CHECK(pcnt_unit_add_watch_point(pcnt[k], uc.high_limit));
  gpio_pullup_en((gpio_num_t)PIN_ENC_A[k]);  // open-collector encoders
  gpio_pullup_en((gpio_num_t)PIN_ENC_B[k]);
  ESP_ERROR_CHECK(pcnt_unit_enable(pcnt[k]));
  ESP_ERROR_CHECK(pcnt_unit_clear_count(pcnt[k]));
  ESP_ERROR_CHECK(pcnt_unit_start(pcnt[k]));
}

// --- Command ports. Output is dropped, not waited for, when a port cannot take it ---
void printTo(void *port, const char *s) {
  Stream *p = (Stream *)port;
  if (p->availableForWrite() >= (int)strlen(s) + 2) {
    p->print(s);
    p->print("\r\n");
  }
}
void printBoth(void *, const char *s) {
  printTo(&Serial, s);
  printTo(&Serial1, s);
}
void service(Stream &port, LineReader &reader) {
  for (int i = 0; i < 256 && port.available(); i++) {
    if (!reader.push(port.read())) continue;
    if (!strcmp(reader.buf, "help")) {
      printTo(&port, "v MM/S MRAD/S [MS] | t MRAD/S [MS] | w FL FR RL RR [MS] | b brake | h hold");
      printTo(&port, "c coast, clear error | s status | stream MS | z zero odometry | enc | test");
      printTo(&port, "cfg [KEY VALUE] | cfg save | cfg reset");
    } else {
      ctl.exec(reader.buf, millis(), printTo, &port);
      if (ctl.saveRequest) {
        ctl.saveRequest = false;
        bool ok = ctl.mode == M_COAST;  // writing flash stops the loop for a moment
        if (ok) ok = prefs.putBytes("cfg", &ctl.cfg, sizeof ctl.cfg) == sizeof ctl.cfg;
        printTo(&port, ok ? "ok saved" : "err not saved");
      }
    }
    ctl.setOutput(printBoth, nullptr);  // later messages (errors, test results) go to both
  }
}

void led(uint32_t now) {
  bool on;
  if (ctl.error) on = now % 200 < 100;                                    // fast: error
  else if (ctl.mode == M_COAST) on = now % 2000 < 50;                     // short flash: idle
  else on = true;                                                         // on: motors powered
  digitalWrite(PIN_LED, on);
}

void setup() {
  digitalWrite(PIN_NSLEEP, LOW);
  pinMode(PIN_NSLEEP, OUTPUT);
  pinMode(PIN_NFAULT, INPUT_PULLUP);
  pinMode(PIN_LED, OUTPUT);
  Serial.setTxBufferSize(2048);
  Serial.begin(115200);
#if ARDUINO_USB_CDC_ON_BOOT
  Serial.setTxTimeoutMs(0);
#endif
  Serial1.setTxBufferSize(1024);
  Serial1.begin(115200, SERIAL_8N1, PIN_UART_RX, PIN_UART_TX);
  ctl.setOutput(printBoth, nullptr);

  for (int k = 0; k < 4; k++) {
    if (!ledcAttach(PIN_IN1[k], PWM_HZ, PWM_BITS) || !ledcAttach(PIN_IN2[k], PWM_HZ, PWM_BITS))
      printBoth(nullptr, "! pwm");
    motorWrite(k, 0);
    encoderBegin(k);
  }
  prefs.begin("wheels", false);
  Config saved;
  if (prefs.getBytesLength("cfg") == sizeof saved && prefs.getBytes("cfg", &saved, sizeof saved) == sizeof saved
      && configValid(saved))
    ctl.cfg = saved;

  Wire.begin(PIN_SDA, PIN_SCL, 400000);
  Wire.setTimeOut(5);
  inaOk = inaBegin();
  imuOk = imuBegin();
  if (!inaOk) printBoth(nullptr, "! no INA226");
  if (!imuOk) printBoth(nullptr, "! no IMU");
  printBoth(nullptr, "sesame wheel board 1");

  // a hung loop must not leave the wheels running: the reset lets nSLEEP fall
  esp_task_wdt_config_t wdt = {};
  wdt.timeout_ms = 1000;
  wdt.trigger_panic = true;
  if (esp_task_wdt_reconfigure(&wdt) != ESP_OK) esp_task_wdt_init(&wdt);
  enableLoopWDT();
}

void loop() {
  static LineReader usb, host;
  static uint32_t last = micros(), lastStream = 0, retry = 0;
  static uint8_t tick = 0;
  service(Serial, usb);
  service(Serial1, host);

  uint32_t us = micros();
  if (us - last < STEP_US) return;
  float dt = (us - last) * 1e-6f;
  last = us;
  uint32_t now = millis();

  if (imuOk) imuRead();
  if (inaOk && tick++ % 5 == 0) inaRead();
  if (now - retry > 2000 && ctl.mode == M_COAST) {  // a sensor that dropped out
    retry = now;
    if (!inaOk) inaOk = inaBegin();
    if (!imuOk) imuOk = imuBegin();
  }

  Inputs in = {};
  for (int k = 0; k < 4; k++) {
    int n = 0;
    pcnt_unit_get_count(pcnt[k], &n);
    in.count[k] = n;
  }
  in.powerOk = inaOk;
  in.vbat = vbat;
  in.amps = amps;
  in.imuOk = imuOk && biasDone;
  in.gyroZ = gyroZ;
  in.tilt = tiltDeg;
  in.fault = digitalRead(PIN_NFAULT) == LOW;

  Outputs out = ctl.step(in, dt, now);
  if (!out.awake) digitalWrite(PIN_NSLEEP, LOW);
  for (int k = 0; k < 4; k++) motorWrite(k, out.duty[k]);
  if (out.awake) digitalWrite(PIN_NSLEEP, HIGH);

  if (ctl.streamMs && now - lastStream >= ctl.streamMs) {
    lastStream = now;
    ctl.status();
  }
  led(now);
}
