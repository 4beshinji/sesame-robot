// Control logic of the Sesame Wheel Board: commands, speed loops, odometry, protection.
// No Arduino calls here, so test/test_control.cpp can run it on a PC.
#pragma once
#include <math.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum Wheel { FL, FR, RL, RR };
enum Mode { M_COAST, M_BRAKE, M_HOLD, M_DRIVE, M_TURN, M_WHEELS, M_TEST };
enum Error { E_NONE, E_NOVM, E_LOWBAT, E_DRIVER, E_STALL, E_TILT };
static const char *const WHEEL_NAME[] = {"FL", "FR", "RL", "RR"};
static const char *const MODE_NAME[] = {"coast", "brake", "hold", "drive", "turn", "wheels", "test"};
static const char *const ERROR_NAME[] = {"none", "novm", "lowbat", "driver", "stall", "tilt"};

// Settings, changed with "cfg KEY VALUE" and kept in flash by "cfg save".
struct Config {
  float cpr = 2800;    // encoder counts (all four edges) per wheel turn: 7 PPR x 4 x gear 100
  float dia = 32;      // wheel diameter, mm
  float track = 124.4; // left to right wheel in the driving pose, mm
  float lever = 66.1;  // robot centre to wheel in the turning pose, mm
  float vmax = 200;    // wheel speed limit, mm/s
  float acc = 600;     // wheel acceleration limit, mm/s2
  float volt = 6;      // highest mean motor voltage
  float kff = 0.024;   // volts per mm/s: 6 V / no-load speed
  float kp = 0.02;     // volts per mm/s of error
  float ki = 0.15;     // volts per mm/s of error and second
  float kw = 0.6;      // yaw rate error to extra yaw rate, 0 = gyro not used for steering
  float khold = 0.8;   // hold: volts per mm
  float tilt = 60;     // stop beyond this angle, degrees; 0 = off
  float mfl = 0, mfr = 1, mrl = 0, mrr = 1; // 1 = motor and encoder reversed (mirrored side)
  float efl = 0, efr = 0, erl = 0, err_ = 0; // 1 = encoder A and B swapped against the motor
};
struct Key { const char *name; float Config::*f; float lo, hi; };
static const Key KEYS[] = {
  {"cpr", &Config::cpr, 50, 100000}, {"dia", &Config::dia, 10, 60}, {"track", &Config::track, 30, 400},
  {"lever", &Config::lever, 20, 300}, {"vmax", &Config::vmax, 10, 1000}, {"acc", &Config::acc, 50, 10000},
  {"volt", &Config::volt, 1, 8.4f}, {"kff", &Config::kff, 0, 1}, {"kp", &Config::kp, 0, 1},
  {"ki", &Config::ki, 0, 5}, {"kw", &Config::kw, 0, 3}, {"khold", &Config::khold, 0, 5},
  {"tilt", &Config::tilt, 0, 180}, {"mfl", &Config::mfl, 0, 1}, {"mfr", &Config::mfr, 0, 1},
  {"mrl", &Config::mrl, 0, 1}, {"mrr", &Config::mrr, 0, 1}, {"efl", &Config::efl, 0, 1},
  {"efr", &Config::efr, 0, 1}, {"erl", &Config::erl, 0, 1}, {"err", &Config::err_, 0, 1}};
static const int KEY_COUNT = sizeof(KEYS) / sizeof(KEYS[0]);

inline bool configValid(const Config &c) {
  for (const Key &k : KEYS)
    if (!(c.*k.f >= k.lo && c.*k.f <= k.hi)) return false; // also catches NaN
  return true;
}

struct Inputs {
  int32_t count[4];           // raw encoder counts, may wrap
  bool powerOk; float vbat;   // INA226 answers; battery volts
  float amps;
  bool imuOk; float gyroZ;    // calibrated; rad/s, positive = left turn
  float tilt;                 // degrees from level
  bool fault;                 // nFAULT is low
};
struct Outputs {
  bool awake;                 // nSLEEP
  float duty[4];              // -1..1 as the motor sees it; 0 with awake set is a brake
};

static const float BAT_FULL = 8.4f, BAT_LOW = 6.2f, BAT_NONE = 5.0f;
static const uint32_t LINK_MS = 300, LINK_MAX_MS = 5000, LOWBAT_MS = 5000, STALL_MS = 700, TILT_MS = 300;

class Controller {
public:
  Config cfg;
  Mode mode = M_COAST;
  Error error = E_NONE;
  float speed[4] = {0};       // mm/s
  float x = 0, y = 0, yaw = 0; // mm, rad; reset with "z"
  Inputs in = {};
  bool saveRequest = false;
  uint32_t streamMs = 0;
  typedef void (*Print)(void *ctx, const char *line);

  // Handle one command line. Every command is answered with "ok ..." or "err REASON".
  void exec(char *line, uint32_t now, Print out, void *ctx) {
    print_ = out; ctx_ = ctx;
    if (char *star = strrchr(line, '*')) { // optional checksum: XOR of all before the '*'
      uint8_t sum = 0;
      for (char *p = line; p < star; p++) sum ^= (uint8_t)*p;
      char *end;
      unsigned long want = strtoul(star + 1, &end, 16);
      if (end != star + 3 || *end || want != sum) return say("err checksum");
      *star = 0;
    }
    char *arg[8]; int n = 0;
    for (char *p = strtok(line, " \t"); p; p = strtok(nullptr, " \t")) {
      if (n == 8) return say("err args");
      arg[n++] = p;
    }
    if (!n) return;
    const char *c = arg[0];
    if (!strcmp(c, "cfg")) return config(arg, n);
    float v[6] = {0};
    for (int i = 1; i < n; i++)
      if (i > 6 || !number(arg[i], v[i - 1])) return say("err number");
    n--;
    if (!strcmp(c, "v") && (n == 2 || n == 3)) {
      if (!start(M_DRIVE, now, n == 3 ? v[2] : LINK_MS)) return;
      tv_ = v[0]; tw_ = v[1] / 1000;
    } else if (!strcmp(c, "t") && (n == 1 || n == 2)) {
      if (!start(M_TURN, now, n == 2 ? v[1] : LINK_MS)) return;
      tv_ = 0; tw_ = v[0] / 1000;
    } else if (!strcmp(c, "w") && (n == 4 || n == 5)) {
      if (!start(M_WHEELS, now, n == 5 ? v[4] : LINK_MS)) return;
      for (int i = 0; i < 4; i++) tw4_[i] = v[i];
    } else if (!strcmp(c, "b") && !n) {
      if (!start(M_BRAKE, now, LINK_MS)) return;
    } else if (!strcmp(c, "h") && !n) {
      if (mode != M_HOLD) { // a repeated "h" must not move the held position
        if (!start(M_HOLD, now, LINK_MS)) return;
        for (int i = 0; i < 4; i++) hold_[i] = pos_[i];
      }
    } else if (!strcmp(c, "c") && !n) {
      enter(M_COAST); error = E_NONE;
    } else if (!strcmp(c, "test") && !n) {
      if (!start(M_TEST, now, LINK_MS)) return;
      testT0_ = now; testStep_ = -1;
    } else if (!strcmp(c, "z") && !n) {
      x = y = yaw = 0;
    } else if (!strcmp(c, "s") && !n) {
      return status();
    } else if (!strcmp(c, "stream") && n == 1) {
      streamMs = v[0] <= 0 ? 0 : v[0] < 20 ? 20 : v[0] > 60000 ? 60000 : (uint32_t)v[0];
    } else if (!strcmp(c, "enc") && !n) {
      return say("enc %ld %ld %ld %ld", (long)total_[0], (long)total_[1], (long)total_[2], (long)total_[3]);
    } else {
      return say("err command");
    }
    say("ok %s", MODE_NAME[mode]);
  }

  // S mode error mV mA vFL vFR vRL vRR yaw[mrad] rate[mrad/s] tilt[deg] x y[mm]
  void status() {
    say("S %s %s %d %d %d %d %d %d %d %d %d %d %d", MODE_NAME[mode], ERROR_NAME[error],
        in.powerOk ? (int)lroundf(in.vbat * 1000) : -1, in.powerOk ? (int)lroundf(in.amps * 1000) : 0,
        (int)lroundf(speed[0]), (int)lroundf(speed[1]), (int)lroundf(speed[2]), (int)lroundf(speed[3]),
        (int)lroundf(yaw * 1000), in.imuOk ? (int)lroundf(in.gyroZ * 1000) : 0,
        in.imuOk ? (int)lroundf(in.tilt) : -1, (int)lroundf(x), (int)lroundf(y));
  }
  void setOutput(Print out, void *ctx) { print_ = out; ctx_ = ctx; }

  // One control step, about every 10 ms.
  Outputs step(const Inputs &i, float dt, uint32_t now) {
    in = i;
    measure(dt);
    protect(now);
    Outputs o = {};
    o.awake = mode != M_COAST;
    if (!o.awake) return o;
    float u[4] = {0};
    if (moving()) drive(u, dt, now);
    else if (mode == M_HOLD)
      for (int k = 0; k < 4; k++) {
        float e = hold_[k] - pos_[k];
        u[k] = fabsf(e) < 0.5f ? 0 : limit(cfg.khold * e, 2.0f);
      }
    else if (mode == M_TEST) test(u, now);
    if (mode == M_COAST) return Outputs{}; // stall found in this step
    // without a battery reading assume a full one: too little drive, never too much
    float vb = in.powerOk && in.vbat > BAT_NONE ? in.vbat : BAT_FULL;
    for (int k = 0; k < 4; k++) {
      float d = limit(u[k], cfg.volt) / vb;
      o.duty[k] = limit(cfg.*MREV[k] > 0.5f ? -d : d, 1);
    }
    return o;
  }

private:
  static constexpr float Config::*MREV[4] = {&Config::mfl, &Config::mfr, &Config::mrl, &Config::mrr};
  static constexpr float Config::*EREV[4] = {&Config::efl, &Config::efr, &Config::erl, &Config::err_};
  Print print_ = nullptr; void *ctx_ = nullptr;
  float tv_ = 0, tw_ = 0, tw4_[4] = {0};
  float ref_[4] = {0}, integ_[4] = {0}, winteg_ = 0;
  float pos_[4] = {0}, hold_[4] = {0};
  int32_t last_[4] = {0}, total_[4] = {0};
  bool first_ = true;
  uint32_t deadline_ = 0, stallT_[4] = {0}, lowT_ = 0, tiltT_ = 0, testT0_ = 0;
  bool stalling_[4] = {false}, low_ = false, tilted_ = false;
  int faults_ = 0, wakeSteps_ = 0, testStep_ = -1;
  int32_t testCount_ = 0;

  static float limit(float v, float m) { return v > m ? m : v < -m ? -m : v; }
  bool moving() const { return mode == M_DRIVE || mode == M_TURN || mode == M_WHEELS; }

  void say(const char *fmt, ...) __attribute__((format(printf, 2, 3))) {
    if (!print_) return;
    char b[160];
    va_list a; va_start(a, fmt); vsnprintf(b, sizeof b, fmt, a); va_end(a);
    print_(ctx_, b);
  }
  static bool number(const char *s, float &v) {
    char *end; v = strtof(s, &end);
    return end != s && !*end && fabsf(v) <= 1e6f; // rejects NaN and infinity too
  }

  void enter(Mode m) {
    if (m == mode) return;
    bool wasMoving = moving(), wasAsleep = mode == M_COAST;
    mode = m;
    if (wasAsleep) wakeSteps_ = faults_ = 0;
    if (!moving() || !wasMoving)
      for (int k = 0; k < 4; k++) ref_[k] = integ_[k] = 0, stalling_[k] = false;
    winteg_ = 0;
  }
  void fail(Error e) {
    enter(M_COAST); error = e;
    say("! %s", ERROR_NAME[e]);
  }
  bool start(Mode m, uint32_t now, float life) {
    if (error) { say("err %s", ERROR_NAME[error]); return false; } // "c" clears it
    if (in.powerOk && in.vbat < BAT_NONE) { say("err novm"); return false; }
    enter(m);
    deadline_ = now + (uint32_t)(life < 0 ? 0 : life > LINK_MAX_MS ? LINK_MAX_MS : life);
    return true;
  }

  void config(char **a, int n) {
    if (n == 1) {
      for (const Key &k : KEYS) say("cfg %s %g", k.name, (double)(cfg.*k.f));
      return say("ok cfg");
    }
    if (n == 2 && !strcmp(a[1], "save")) { saveRequest = true; return; } // the sketch answers
    if (mode != M_COAST) return say("err coast first");
    if (n == 2 && !strcmp(a[1], "reset")) { cfg = Config(); return say("ok cfg"); }
    if (n == 3)
      for (const Key &k : KEYS)
        if (!strcmp(a[1], k.name)) {
          float v;
          if (!number(a[2], v) || v < k.lo || v > k.hi)
            return say("err range %g..%g", (double)k.lo, (double)k.hi);
          cfg.*k.f = v;
          return say("ok %s %g", k.name, (double)v);
        }
    say("err key");
  }

  void measure(float dt) {
    float mm = (float)M_PI * cfg.dia / cfg.cpr, d[4];
    for (int k = 0; k < 4; k++) {
      int32_t n = first_ ? 0 : (int32_t)((uint32_t)in.count[k] - (uint32_t)last_[k]);
      last_[k] = in.count[k];
      if ((cfg.*MREV[k] > 0.5f) != (cfg.*EREV[k] > 0.5f)) n = -n;
      total_[k] = (int32_t)((uint32_t)total_[k] + (uint32_t)n);
      d[k] = n * mm;
      pos_[k] += d[k];
      speed[k] += 0.5f * (d[k] / dt - speed[k]);
    }
    first_ = false;
    // odometry; heading from the gyro when there is one, wheels slip when turning
    float left = (d[FL] + d[RL]) / 2, right = (d[FR] + d[RR]) / 2;
    float arm = mode == M_TURN ? 2 * cfg.lever : cfg.track;
    float turn = in.imuOk ? in.gyroZ * dt : (right - left) / arm;
    float go = mode == M_TURN || mode == M_HOLD ? 0 : (left + right) / 2;
    x += go * cosf(yaw + turn / 2);
    y += go * sinf(yaw + turn / 2);
    yaw += turn;
  }

  void protect(uint32_t now) {
    if (mode == M_COAST) { low_ = tilted_ = false; return; }
    if (in.powerOk && in.vbat < BAT_NONE) return fail(E_NOVM);
    bool low = in.powerOk && in.vbat < BAT_LOW;
    if (low && !low_) lowT_ = now;
    low_ = low;
    if (low && now - lowT_ >= LOWBAT_MS) return fail(E_LOWBAT);
    // nFAULT is low for a moment after waking, and pulses while a short lasts
    if (wakeSteps_ < 3) wakeSteps_++;
    else if (in.fault) { if (++faults_ >= 3) return fail(E_DRIVER); }
    else if (faults_) faults_--;
    bool over = in.imuOk && cfg.tilt > 0 && in.tilt > cfg.tilt && mode != M_BRAKE;
    if (over && !tilted_) tiltT_ = now;
    tilted_ = over;
    if (over && now - tiltT_ >= TILT_MS) return fail(E_TILT);
  }

  void drive(float *u, float dt, uint32_t now) {
    bool expired = (int32_t)(now - deadline_) >= 0;
    float want[4] = {0};
    if (!expired && mode == M_WHEELS) memcpy(want, tw4_, sizeof want);
    if (!expired && mode != M_WHEELS) {
      float w = tw_;
      if (in.imuOk && cfg.kw > 0) {
        float e = tw_ - in.gyroZ;
        winteg_ = limit(winteg_ + 2 * cfg.kw * e * dt, 1.5f);
        w += cfg.kw * e + winteg_;
        if (tv_ == 0 && tw_ == 0) w = winteg_ = 0;
      }
      float side = w * (mode == M_TURN ? cfg.lever : cfg.track / 2);
      want[FL] = want[RL] = tv_ - side;
      want[FR] = want[RR] = tv_ + side;
    }
    float top = 0;
    for (float v : want) top = fmaxf(top, fabsf(v));
    if (top > cfg.vmax) for (float &v : want) v *= cfg.vmax / top; // keeps the curve
    bool still = true;
    for (int k = 0; k < 4; k++) {
      ref_[k] += limit(want[k] - ref_[k], (expired ? 2 : 1) * cfg.acc * dt);
      if (ref_[k] != 0) still = false;
      float e = ref_[k] - speed[k];
      if (ref_[k] == 0) integ_[k] = 0;
      float p = cfg.kff * ref_[k] + cfg.kp * e;
      float next = integ_[k] + cfg.ki * e * dt;
      if (fabsf(p + next) < cfg.volt || fabsf(next) < fabsf(integ_[k])) integ_[k] = next; // no windup
      u[k] = ref_[k] == 0 ? 0 : limit(p + integ_[k], cfg.volt);
      // pushing hard without moving that way: blocked, encoder unplugged or reversed
      bool bad = fabsf(ref_[k]) > 15 && fabsf(u[k]) > 0.4f * cfg.volt &&
                 speed[k] * (ref_[k] > 0 ? 1 : -1) < 0.1f * fabsf(ref_[k]);
      if (bad && !stalling_[k]) stallT_[k] = now;
      stalling_[k] = bad;
      if (bad && now - stallT_[k] >= STALL_MS) {
        say("! wheel %s", WHEEL_NAME[k]);
        return fail(E_STALL);
      }
    }
    if (expired && still) enter(M_BRAKE);
  }

  // Each wheel in turn: 0.6 s forward at 3 V, 0.4 s brake, then a line with the counts.
  void test(float *u, uint32_t now) {
    int s = (now - testT0_) / 1000;
    bool run = (now - testT0_) % 1000 < 600;
    if (s != testStep_) {
      if (testStep_ >= 0 && testStep_ < 4) {
        int32_t n = total_[testStep_] - testCount_;
        say("test %s %ld %s", WHEEL_NAME[testStep_], (long)n,
            n > 20 ? "ok" : n < -20 ? "encoder reversed" : "no counts");
      }
      testStep_ = s;
      if (s >= 4) { enter(M_COAST); say("ok test done"); return; }
      testCount_ = total_[s];
    }
    if (run) u[s] = fminf(3.0f, cfg.volt);
  }
};
// needed when the header is compiled as C++14 or older
#if __cplusplus < 201703L
constexpr float Config::*Controller::MREV[4];
constexpr float Config::*Controller::EREV[4];
#endif

// Collects bytes into lines; a line that is too long is dropped whole.
struct LineReader {
  char buf[96]; size_t n = 0; bool skip = false;
  bool push(char c) { // true when buf holds a complete line
    if (c == '\n' || c == '\r') {
      bool got = n && !skip;
      buf[n] = 0; n = 0; skip = false;
      return got;
    }
    if (n < sizeof buf - 1) buf[n++] = c; else skip = true;
    return false;
  }
};
