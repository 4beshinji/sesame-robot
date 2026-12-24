// Link to the Sesame Wheel Board (firmware/wheel-board-firmware): repeats the motion command,
// keeps the wheels braked while the legs work, and reads the board's status.
// No Arduino calls here, so wheel-board-firmware/test/test_link.cpp can run it on a PC.
#pragma once
#include <stdint.h>
#include <stdio.h>
#include <string.h>

class WheelLink {
public:
  typedef void (*Out)(const char *line);
  Out send = nullptr;  // one line to the board, without the line end
  Out log = nullptr;   // messages worth showing to a person

  // The legs are about to move: brake, or hold the position (walking pushes the feet harder).
  void still(bool hold) {
    Want w = hold ? HOLD : BRAKE;
    if (want_ != w) want_ = w, due_ = true;
  }
  // Roll at speed mm/s and turn mrad/s (left is positive). onSpot is for the STAND pose.
  // Call it again to change the speed; poll() repeats it. False when the board refuses.
  bool roll(int speed, int turn, bool onSpot, uint32_t now) {
    if (!ready(now)) return stop(now), false;
    if (want_ != ROLL || speed_ != speed || turn_ != turn || spot_ != onSpot) due_ = true;
    want_ = ROLL, speed_ = speed, turn_ = turn, spot_ = onSpot;
    return true;
  }
  // Slow down to a stop, then brake.
  void stop(uint32_t now) {
    if (want_ != ROLL) return;
    want_ = BRAKE, due_ = false;
    sendSummed("v 0 0");
    settling_ = true, stopped_ = now;  // the board ramps down and brakes by itself
  }
  // Clear an error. The board releases the wheels; the next status makes them brake again.
  void reset() {
    refused_[0] = 0;
    sendSummed("c");
  }
  // A line typed by a person, e.g. "test" or "cfg dia 31.5": show the answers for a while.
  void manual(const char *line, uint32_t now) {
    want_ = NOTHING;
    manual_ = true, manualEnd_ = now + MANUAL_MS;
    if (send) send(line);
  }

  bool rolling() const { return want_ == ROLL; }
  bool online(uint32_t now) const { return heard_ && now - lastHeard_ < OFFLINE_MS; }
  bool ready(uint32_t now) const { return online(now) && !*problem(); }
  // Why the wheels are off: novm, lowbat, driver, stall, tilt; "" when nothing is wrong.
  const char *problem() const { return strcmp(error_, "none") ? error_ : refused_; }
  const char *mode() const { return mode_; }
  int millivolts() const { return mv_; }  // -1 = not measured
  int milliamps() const { return ma_; }

  // Call often, at least every 50 ms.
  void poll(uint32_t now) {
    if (manual_) {
      if ((int32_t)(now - manualEnd_) < 0) return;
      manual_ = false;
    }
    if (settling_ && now - stopped_ >= SETTLE_MS) settling_ = false;
    if (want_ == ROLL && (due_ || now - lastSent_ >= REPEAT_MS)) {
      char b[40];
      if (spot_) snprintf(b, sizeof b, "t %d", turn_);
      else snprintf(b, sizeof b, "v %d %d", speed_, turn_);
      sendSummed(b);
      lastSent_ = now, due_ = false;
    } else if (due_ && (want_ == BRAKE || want_ == HOLD) && !settling_) {
      sendSummed(want_ == HOLD ? "h" : "b");
      due_ = false;
    }
    if (now - lastAsk_ >= ASK_MS) {
      lastAsk_ = now;
      sendSummed("s");
    }
  }

  void receive(char c, uint32_t now) {
    if (c != '\n' && c != '\r') {
      if (n_ < sizeof buf_ - 1) buf_[n_++] = c;
      else skip_ = true;
      return;
    }
    buf_[n_] = 0;
    if (n_ && !skip_) line(now);
    n_ = 0, skip_ = false;
  }

private:
  enum Want { NOTHING, BRAKE, HOLD, ROLL };
  // the board stops by itself 300 ms after the last motion command
  static const uint32_t REPEAT_MS = 100, ASK_MS = 400, OFFLINE_MS = 1500, SETTLE_MS = 450, MANUAL_MS = 6000;
  Want want_ = NOTHING;
  bool due_ = false, spot_ = false, heard_ = false, manual_ = false, skip_ = false, settling_ = false;
  int speed_ = 0, turn_ = 0, mv_ = -1, ma_ = 0;
  uint32_t lastSent_ = 0, lastAsk_ = 0, lastHeard_ = 0, stopped_ = 0, manualEnd_ = 0;
  char mode_[12] = "", error_[12] = "none", refused_[12] = "", buf_[96];
  size_t n_ = 0;

  // The checksum keeps motor noise on the cable from turning into another command.
  void sendSummed(const char *s) {
    if (!send) return;
    uint8_t sum = 0;
    for (const char *p = s; *p; p++) sum ^= (uint8_t)*p;
    char b[48];
    snprintf(b, sizeof b, "%s*%02X", s, sum);
    send(b);
  }
  static bool isError(const char *s) {
    static const char *const names[] = {"novm", "lowbat", "driver", "stall", "tilt"};
    for (const char *e : names)
      if (!strcmp(s, e)) return true;
    return false;
  }
  static bool isMode(const char *s) {
    static const char *const names[] = {"coast", "brake", "hold", "drive", "turn", "wheels", "test"};
    for (const char *m : names)
      if (!strcmp(s, m)) return true;
    return false;
  }
  void line(uint32_t now) {
    char mode[12], error[12];
    int mv, ma, rest[9];
    if (sscanf(buf_, "S %11s %11s %d %d %d %d %d %d %d %d %d %d %d", mode, error, &mv, &ma, rest, rest + 1,
               rest + 2, rest + 3, rest + 4, rest + 5, rest + 6, rest + 7, rest + 8) == 13) {
      if (!isMode(mode) || (strcmp(error, "none") && !isError(error))) return;  // garbled
      strcpy(mode_, mode), strcpy(error_, error);
      mv_ = mv, ma_ = ma;
      hear(now);
      // the board restarted, was reset, or missed the command
      if (!strcmp(error, "none") && ((want_ == BRAKE && strcmp(mode, "brake")) || (want_ == HOLD && strcmp(mode, "hold"))))
        due_ = true;
      if (manual_ && log) log(buf_);
      return;
    }
    if (!strncmp(buf_, "ok ", 3)) {
      hear(now);
      if (!manual_ && isMode(buf_ + 3)) refused_[0] = 0;  // a command was accepted
    } else if (!strncmp(buf_, "err ", 4)) {
      hear(now);
      if (!manual_ && isError(buf_ + 4) && strcmp(refused_, buf_ + 4)) {
        strcpy(refused_, buf_ + 4);
        if (log) log(buf_);
      }
    } else if (!strncmp(buf_, "! ", 2)) {
      hear(now);
      if (isError(buf_ + 2)) strcpy(error_, buf_ + 2);
      if (!manual_ && log) log(buf_);
    }
    if (manual_ && log) log(buf_);
  }
  void hear(uint32_t now) { heard_ = true, lastHeard_ = now; }
};
