// PC test of wheel-control.h against a simple motor model.
//   g++ -std=c++17 -Wall -Wextra -fsanitize=address,undefined -o /tmp/t test/test_control.cpp && /tmp/t
#include "../wheel-control.h"
#include <string>
#include <vector>

static int failed = 0;
#define CHECK(c, ...) do { bool ok_ = (c); failed += !ok_; \
  printf("%s %s: ", ok_ ? "ok  " : "FAIL", #c); printf(__VA_ARGS__); puts(""); } while (0)

struct Sim {
  Controller c;
  std::vector<std::string> log;
  uint32_t now = 0xFFFFF000;  // millis() wraps early in every test
  double v[4] = {0}, pos[4] = {0}, yaw = 0, maxVolt = 0;
  float vbat = 7.4f, slip = 0.7f, tilt = 0;
  bool power = true, imu = true, fault = false, blocked[4] = {false}, unplugged[4] = {false}, flip[4] = {false};
  Outputs o = {};
  static void print(void *s, const char *l) { ((Sim *)s)->log.push_back(l); }
  Sim() { c.setOutput(print, this); run(20); }
  std::string cmd(const char *s) {
    char b[96]; snprintf(b, sizeof b, "%s", s);
    size_t n = log.size();
    c.exec(b, now, print, this);
    return log.size() > n ? log.back() : "";
  }
  void run(int ms) {
    for (int t = 0; t < ms; t += 10) {
      now += 10;
      Inputs in = {};
      double rate = 0;
      for (int k = 0; k < 4; k++) {
        bool rev = k & 1;  // the right side is mirrored
        double volt = o.awake ? o.duty[k] * vbat * (rev ? -1 : 1) : 0;
        maxVolt = fmax(maxVolt, fabs(volt));
        // 250 mm/s at 6 V, 80 ms time constant, 0.5 V of friction
        double drive = fabs(volt) < 0.5 && fabs(v[k]) < 5 ? 0 : volt - (v[k] > 0 ? 0.5 : -0.5) * (fabs(v[k]) > 1);
        v[k] += (drive * 250 / 5.5 - v[k]) * 0.01 / (o.awake ? 0.08 : 0.4);
        if (blocked[k]) v[k] = 0;
        pos[k] += v[k] * 0.01;
        double counts = pos[k] / (M_PI * 32) * 2800;
        in.count[k] = unplugged[k] ? 0 : (int32_t)lround(counts * (rev ? -1 : 1) * (flip[k] ? -1 : 1));
        rate += (k & 1 ? 1 : -1) * v[k] / 4;
      }
      rate = rate / (c.mode == M_TURN ? 66.1 : 62.2) * slip;
      yaw += rate * 0.01;
      in.powerOk = power; in.vbat = vbat; in.amps = 0.5f;
      in.imuOk = imu; in.gyroZ = (float)rate; in.tilt = tilt; in.fault = fault;
      o = c.step(in, 0.01f, now);
    }
  }
  void keep(const char *s, int ms) { for (int t = 0; t < ms; t += 100) cmd(s), run(100); }
  bool logged(const char *s) { for (auto &l : log) if (l == s) return true; return false; }
};

int main() {
  { Sim s; CHECK(!s.o.awake, "asleep after reset");
    CHECK(s.cmd("v 100 0") == "ok drive", "accepted");
    s.keep("v 100 0", 2000);
    for (int k = 0; k < 4; k++) CHECK(fabs(s.v[k] - 100) < 5, "%s %.1f mm/s", WHEEL_NAME[k], s.v[k]);
    CHECK(fabs(s.c.x - s.pos[0]) < 5 && fabs(s.c.y) < 5, "odometry %.0f %.0f, true %.0f", s.c.x, s.c.y, s.pos[0]);
    s.run(190); CHECK(s.c.mode == M_DRIVE && s.v[0] > 0, "still driving inside the time limit");
    s.run(500); CHECK(s.c.mode == M_BRAKE && fabs(s.v[0]) < 3, "stops without commands: %s %.1f", MODE_NAME[s.c.mode], s.v[0]);
    CHECK(s.o.awake && s.o.duty[0] == 0, "braked"); }
  { Sim s; s.keep("v 100 800", 3000); double a = s.yaw; s.keep("v 100 800", 1000);
    CHECK(fabs(s.yaw - a - 0.8) < 0.05, "turn rate with slip %.2f rad/s", s.yaw - a);
    CHECK(s.v[FR] > s.v[FL], "left turn: right side faster"); }
  { Sim s; s.keep("t -1500", 3000); double a = s.yaw; s.keep("t -1500", 1000);
    CHECK(fabs(s.yaw - a + 1.5) < 0.08, "turning on the spot %.2f rad/s", s.yaw - a);
    CHECK(fabs(s.c.x) < 3 && fabs(s.c.yaw - s.yaw) < 0.05, "odometry x %.1f yaw %.2f", s.c.x, s.c.yaw); }
  { Sim s; s.imu = false; s.slip = 1; s.keep("v 0 500", 3000);
    CHECK(fabs(s.c.yaw - s.yaw) < 0.05 && fabs(s.yaw - 1.4) < 0.15, "no IMU: yaw %.2f, true %.2f", s.c.yaw, s.yaw); }
  { Sim s; s.vbat = 8.4f; s.keep("v 900 0", 3000);
    CHECK(s.maxVolt <= 6.01 && fabs(s.v[0] - 200) < 10, "at 8.4 V: %.2f V, %.0f mm/s", s.maxVolt, s.v[0]); }
  { Sim s; s.vbat = 8.4f; s.power = false; s.keep("w 1000 1000 1000 1000", 2000);
    CHECK(s.maxVolt <= 6.01 && s.v[0] > 150, "without INA226: %.2f V", s.maxVolt); }
  { Sim s; s.vbat = 0.2f; s.run(20); CHECK(s.cmd("v 100 0") == "err novm" && !s.o.awake, "USB power only"); }
  { Sim s; s.keep("v 100 0", 500); s.vbat = 0.2f; s.run(20);
    CHECK(s.c.error == E_NOVM && !s.o.awake, "battery removed"); }
  { Sim s; s.vbat = 6.0f; s.keep("v 50 0", 4000); CHECK(!s.c.error, "short sag tolerated");
    s.keep("v 50 0", 2000); CHECK(s.c.error == E_LOWBAT && !s.o.awake, "low battery"); }
  { Sim s; s.blocked[RL] = true; s.keep("v 100 0", 3000);
    CHECK(s.c.error == E_STALL && !s.o.awake && s.logged("! wheel RL"), "blocked wheel");
    CHECK(s.cmd("v 100 0") == "err stall", "stays off"); s.blocked[RL] = false;
    s.cmd("c"); CHECK(s.cmd("v 100 0") == "ok drive", "cleared by c"); }
  { Sim s; s.unplugged[FR] = true; s.keep("v 100 0", 3000); CHECK(s.logged("! wheel FR"), "encoder unplugged"); }
  { Sim s; s.flip[FL] = true; s.keep("v 100 0", 3000); CHECK(s.logged("! wheel FL"), "encoder reversed"); }
  { Sim s; s.keep("v 15 0", 3000); CHECK(!s.c.error && fabs(s.v[0] - 15) < 4, "slow drive %.1f", s.v[0]); }
  { Sim s; s.keep("v 100 0", 1000); bool err = false;
    for (int i = 0; i < 20; i++) { s.keep(i % 2 ? "v 150 0" : "v -150 0", 600); err |= s.c.error; }
    CHECK(!err, "reversing hard is not a stall"); }
  { Sim s; s.keep("v 50 0", 200); s.fault = true; s.run(50); CHECK(s.c.error == E_DRIVER && !s.o.awake, "nFAULT"); }
  { Sim s; s.cmd("b"); s.fault = true; s.run(20); s.fault = false; s.run(100); CHECK(!s.c.error, "nFAULT at wake ignored"); }
  { Sim s; s.keep("v 50 0", 200); s.tilt = 80; s.keep("v 50 0", 200); CHECK(!s.c.error, "bump tolerated"); s.keep("v 50 0", 200);
    CHECK(s.c.error == E_TILT, "fell over"); }
  { Sim s; s.cmd("h"); s.run(50); for (double &p : s.pos) p += 10; s.cmd("h"); s.run(1500);
    CHECK(fabs(s.pos[0]) < 2 && s.c.mode == M_HOLD, "hold returns to %.1f mm", s.pos[0]); }
  { Sim s; s.flip[RR] = true; s.unplugged[FR] = true; s.cmd("test"); s.run(4100);
    CHECK(s.log.size() == 6 && s.log[1].find("ok") != std::string::npos && s.log[2] == "test FR 0 no counts" &&
          s.log[4].find("reversed") != std::string::npos && s.c.mode == M_COAST, "wheel test");
    for (auto &l : s.log) printf("       %s\n", l.c_str()); }
  { Sim s; s.cmd("w 50 60 70 80 3000"); s.run(2500);
    CHECK(fabs(s.v[0] - 50) < 5 && fabs(s.v[3] - 80) < 5, "single wheels, long time limit");
    s.run(1000); CHECK(s.c.mode == M_BRAKE, "limit reached"); }
  { Sim s; const char *bad[] = {"v", "v 1", "v a 0", "v nan 0", "v inf 0", "v 1 2 3 4", "x", "w 1 2 3", "b 1",
                                "v 1 0*00", "v 1 0*zz", "1 2 3 4 5 6 7 8 9", "cfg foo 1", "cfg dia 0", "cfg cpr nan"};
    for (auto b : bad) CHECK(s.cmd(b).rfind("err", 0) == 0 && s.c.mode == M_COAST, "%s", b);
    CHECK(s.cmd("v 1 0*77") == "ok drive", "checksum"); 
    CHECK(s.cmd("cfg dia 30") == "err coast first", "no settings while powered"); s.cmd("c");
    CHECK(s.cmd("cfg dia 30") == "ok dia 30" && s.c.cfg.dia == 30, "setting"); }
  { LineReader r; int n = 0; for (int i = 0; i < 300; i++) n += r.push('a'); n += r.push('\n');
    CHECK(n == 0, "long line dropped"); for (char ch : std::string("s\r\n")) if (r.push(ch)) n += !strcmp(r.buf, "s");
    CHECK(n == 1, "next line read"); }
  { Config c; CHECK(configValid(c), "defaults valid"); c.kp = NAN; CHECK(!configValid(c), "NaN refused"); }
  printf("%s, %d failed\n", failed ? "FAIL" : "PASS", failed);
  return failed != 0;
}
