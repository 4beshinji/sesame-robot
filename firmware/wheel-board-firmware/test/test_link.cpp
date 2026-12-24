// PC test of the main firmware's wheel-link.h talking to the real wheel-control.h.
//   g++ -std=c++17 -Wall -Wextra -fsanitize=address,undefined -o /tmp/t test/test_link.cpp && /tmp/t
#include "../wheel-control.h"
#include "../../wheel-link.h"
#include <string>
#include <vector>

static int failed = 0;
#define CHECK(c, ...) do { bool ok_ = (c); failed += !ok_; \
  printf("%s %s: ", ok_ ? "ok  " : "FAIL", #c); printf(__VA_ARGS__); puts(""); } while (0)

// Both ends of the cable. The wheels follow the duty without inertia.
struct Rig;
static Rig *rig;
struct Rig {
  Controller board;
  WheelLink link;
  LineReader reader;
  std::vector<std::string> sent, logged;
  uint32_t now = 0xFFFFF000;  // millis() wraps early in every test
  double pos[4] = {0}, v[4] = {0};
  float vbat = 7.4f;
  bool cut = false, blocked = false;
  int garble = 0;  // damage every n-th byte
  int bytes = 0;
  Outputs out = {};

  Rig() {
    rig = this;
    link.send = [](const char *l) { rig->toBoard(l); };
    link.log = [](const char *l) { rig->logged.push_back(l); };
    board.setOutput(reply, this);
  }
  char noise(char c) { return garble && ++bytes % garble == 0 ? c ^ 0x11 : c; }
  static void reply(void *, const char *l) {
    if (rig->cut) return;
    for (const char *p = l; *p; p++) rig->link.receive(rig->noise(*p), rig->now);
    rig->link.receive('\r', rig->now);
    rig->link.receive('\n', rig->now);
  }
  void toBoard(const char *l) {
    sent.push_back(l);
    if (cut) return;
    for (const char *p = l; *p; p++) reader.push(noise(*p));
    if (reader.push('\n')) board.exec(reader.buf, now, reply, this);
    board.setOutput(reply, this);
  }
  void run(int ms) {
    for (int t = 0; t < ms; t += 10) {
      now += 10;
      link.poll(now);
      Inputs in = {};
      for (int k = 0; k < 4; k++) {
        v[k] = blocked || !out.awake ? 0 : out.duty[k] * vbat * (k & 1 ? -1 : 1) * 40;
        pos[k] += v[k] * 0.01;
        in.count[k] = (int32_t)lround(pos[k] / (M_PI * 32) * 2800 * (k & 1 ? -1 : 1));
      }
      in.powerOk = true, in.vbat = vbat, in.amps = 0.5f;
      out = board.step(in, 0.01f, now);
    }
  }
  // what the sketch does while a roll command lasts
  bool roll(int speed, int turn, bool spot, int ms) {
    for (int t = 0; t < ms; t += 20) {
      if (!link.roll(speed, turn, spot, now)) return false;
      run(20);
    }
    return true;
  }
  int count(const char *s) { int n = 0; for (auto &l : sent) n += l.rfind(s, 0) == 0; return n; }
  bool isLogged(const char *s) { for (auto &l : logged) if (l == s) return true; return false; }
};

int main() {
  { Rig r; CHECK(!r.link.ready(r.now), "not ready before the first answer");
    CHECK(!r.link.roll(100, 0, false, r.now) && r.count("v") == 0, "does not roll blind");
    r.run(500); CHECK(r.link.ready(r.now) && r.board.mode == M_COAST, "found the board, wheels left alone");
    CHECK(r.link.millivolts() == 7400 && r.link.milliamps() == 500, "%d mV", r.link.millivolts());
    r.link.still(false); r.run(20); CHECK(r.board.mode == M_BRAKE, "braked when the legs move");
    r.link.still(true); r.run(20); CHECK(r.board.mode == M_HOLD, "held while walking");
    r.run(5000); CHECK(r.count("h") == 1, "hold sent once");
    r.link.still(false); r.run(20); CHECK(r.board.mode == M_BRAKE, "back to brake"); }
  { Rig r; r.run(500); r.link.still(false); r.run(100);
    CHECK(r.roll(100, 0, false, 3000), "rolls"); CHECK(r.board.mode == M_DRIVE && fabs(r.v[0] - 100) < 8, "%.0f mm/s", r.v[0]);
    double a = r.pos[0]; r.link.stop(r.now); r.run(50);
    CHECK(r.v[0] > 20, "ramps down, not a jerk: %.0f mm/s after 50 ms", r.v[0]);
    r.run(1000); CHECK(r.board.mode == M_BRAKE && r.v[0] == 0 && r.pos[0] - a < 25, "stopped after %.0f mm", r.pos[0] - a);
    CHECK(r.roll(0, 1515, true, 1000) && r.board.mode == M_TURN && r.v[FR] > 80 && r.v[FL] < -80, "turns left on the spot"); }
  { Rig r; r.run(500); r.roll(100, 0, false, 1000); r.link.stop(r.now); r.run(20); r.link.still(false); r.run(100);
    CHECK(r.board.mode == M_DRIVE && r.count("b") == 0, "legs right after a roll do not cut the ramp short");
    r.run(600); CHECK(r.board.mode == M_BRAKE, "then braked"); }
  { Rig r; r.run(500); r.roll(100, 0, false, 1000); double a = r.pos[0]; r.cut = true;
    CHECK(!r.roll(100, 0, false, 3000), "cable pulled: gives up"); CHECK(!r.link.online(r.now), "offline");
    CHECK(r.v[0] == 0 && r.pos[0] - a < 60, "the board stopped by itself after %.0f mm", r.pos[0] - a);
    r.cut = false; r.run(1000); CHECK(r.link.ready(r.now), "back when plugged in"); }
  { Rig r; r.run(500); r.blocked = true;
    CHECK(!r.roll(100, 0, false, 5000), "stall ends the roll"); r.run(1000);
    CHECK(!strcmp(r.link.problem(), "stall") && r.isLogged("! stall"), "%s", r.link.problem());
    r.link.still(false); r.run(3000); CHECK(r.board.error == E_STALL, "never cleared without being asked");
    r.blocked = false; r.link.reset(); r.run(1000);
    CHECK(r.link.ready(r.now) && r.board.mode == M_BRAKE, "reset, braked again"); CHECK(r.roll(100, 0, false, 500), "rolls again"); }
  { Rig r; r.vbat = 0.2f; r.run(500); r.link.still(false); r.run(500);
    CHECK(!strcmp(r.link.problem(), "novm") && !r.link.roll(100, 0, false, r.now), "USB power only");
    r.run(5000); int n = 0; for (auto &l : r.logged) n += l == "err novm"; CHECK(n == 1, "said once: %d", n);
    r.vbat = 7.4f; r.run(1000); CHECK(r.link.ready(r.now) && r.board.mode == M_BRAKE, "ready when the battery is on"); }
  { Rig r; r.run(500); r.link.still(false); r.run(100); r.board = Controller(); r.board.setOutput(Rig::reply, &r);
    r.run(1000); CHECK(r.board.mode == M_BRAKE, "braked again after the board restarted"); }
  { Rig r; r.run(500); r.link.manual("test", r.now); r.run(4500);
    CHECK(r.logged.size() == 6, "%zu lines of the wheel test", r.logged.size());
    r.run(3000); CHECK(r.link.ready(r.now) && r.board.mode == M_COAST, "polling again");
    r.link.manual("v nonsense", r.now); r.run(7000); CHECK(r.isLogged("err number") && r.link.ready(r.now), "typing error harmless"); }
  { Rig r; r.vbat = 0.2f; r.run(500); r.link.manual("test", r.now); r.run(100); r.vbat = 7.4f; r.run(7000);
    CHECK(r.link.ready(r.now), "a refused test does not block later rolls"); }
  { Rig r; r.run(500); r.garble = 37; double most = 0; int bad = 0;
    for (int i = 0; i < 1500; i++) {
      r.link.roll(100, 0, false, r.now); r.run(20);
      for (double v : r.v) most = fmax(most, fabs(v));
      bad += r.board.mode != M_DRIVE && r.board.mode != M_BRAKE;
    }
    CHECK(most < 130, "noise on the cable: never faster than %.0f mm/s", most);
    CHECK(bad <= 60, "no foreign mode: %d", bad); CHECK(!r.board.error, "no error from noise"); }
  { Rig r; r.run(500); r.roll(100, 0, false, 200); r.link.stop(r.now); r.run(1000); r.now += 0x90000000u; r.run(1000);
    r.link.still(true); r.run(50); CHECK(r.board.mode == M_HOLD, "still works after weeks of uptime"); }
  printf("%s, %d failed\n", failed ? "FAIL" : "PASS", failed);
  return failed != 0;
}
