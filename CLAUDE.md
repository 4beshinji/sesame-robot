# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Repository

Fork of `dorianborian/sesame-robot` (remote `upstream`); `origin` is the fork and its
`main` is the development line. Bring upstream changes in with
`git fetch upstream && git merge upstream/main`. For a PR to upstream, branch from
`upstream/main` so fork-only work (e.g. the V3.2 board) stays out of it.

Sesame is an ESP32 quadruped: 8 servos (2 per leg), a 128x64 SSD1306 OLED face, and
WiFi control. The repo is mostly docs and hardware files; the code is the Arduino
firmware in `firmware/` and the KiCad tooling in `hardware/pcb/`. Sesame Studio (the
animation editor) lives in a separate repository.

## Firmware (`firmware/`)

There is no build system, test suite or linter, and `arduino-cli` is not installed. The
firmware is built and flashed from the Arduino IDE (ESP32 core by Espressif; libraries
`ESP32Servo` **v3.0.9** — newer versions cross-drive servo channels — plus
`Adafruit SSD1306` and `Adafruit GFX`). The `.ino` must sit in a folder of the same name,
with the headers next to it. Board selection: S2 Mini → "LOLIN S2 Mini"; Distro V2/V3 →
"ESP32S3 Dev Module" with USB CDC On Boot enabled; Distro V1 → "ESP32 Dev Module".
Serial runs at 115200.

Board target is chosen by commenting/uncommenting blocks in `sesame-firmware-main.ino`:
the `I2C_SDA`/`I2C_SCL` defines and the `servoPins[8]` array (one block each for
Distro V3, V2, V1 and S2 Mini). Exactly one of each must be active; the committed state
currently selects S2 Mini. Network mode is `ENABLE_NETWORK_MODE` / `NETWORK_SSID` /
`NETWORK_PASS`; otherwise it runs as an AP with a captive portal.

How the pieces fit:
- `sesame-firmware-main.ino`: setup, `loop()`, WebServer handlers (`/api/command` JSON
  POST, legacy web endpoints, settings/status, WiFi setup), and the Serial CLI.
- Commands are a string state machine: HTTP/API handlers only set `currentCommand`;
  `loop()` maps it to a `run*Pose()` call. The Serial CLI (`rn wf`, `rn wv`, …) calls the
  pose directly.
- `movement-sequences.h`: every pose/animation as an `inline run*Pose()` using
  `setServoAngle(ServoName, deg)` and `delayWithFace(ms)`. Servo indices are the
  `ServoName` enum (R1, R2, L1, L2, R4, R3, L3, L4 — note the non-sequential order).
  Looping moves (walk, turns) keep going while `pressingCheck(cmd, ms)` returns true;
  it services the web server, DNS and face animation while waiting and returns false
  when `currentCommand` changes. One-shot poses clear `currentCommand` at the end.
  Never use bare `delay()` in a sequence — it freezes the web UI and the face.
- Adding a move needs three places: the `run*Pose()` in `movement-sequences.h` (plus its
  prototype at the top), a branch in the `loop()` dispatch, and optionally a Serial CLI
  alias and a button in `captive-portal.h` (the web UI's HTML/CSS/JS as a string).
- `face-bitmaps.h`: `FACE_LIST` is the single source of truth for face names (X-macro).
  Frames are `epd_bitmap_<name>_N` arrays declared weak, so missing frames are null and
  the animation stops at the last one. `setFace()` matches names case-insensitively
  and falls back to the default face. Sesame Studio can edit this file directly.
- `setServoAngle()` staggers writes by `motorCurrentDelay` (default 20 ms) to avoid
  brownouts; servos attach with a 732–2929 µs range on PWM timers 0–3.
- `debugging-firmware/sesame-motor-tester.ino`: standalone sketch for testing servos.

## PCB (`hardware/pcb/`)

`distro-v1/`, `v2/` and `v3.1/` are upstream EasyEDA exports (JSON, Gerber zip,
BOM/pick-and-place). `distro-v3.2-kicad/` is the fork's own KiCad board, imported from V3.1
and modified by scripts. **Read `hardware/pcb/CLAUDE.md` before touching it**: KiCad
runs only in Docker via `tools/kicad-docker`, and every change must pass DRC against
`drc-baseline.json` and `net_islands.py ALL --ref padmap-v3.1.json`.
`distro-v3.2-kicad/README.md` records the changes made relative to V3.1.

## CAD (`hardware/cad/`)

`Sesame-ESP32-v122.step` is the whole robot. Read it from scripts with build123d:
`bash hardware/cad/tools/setup.sh` once (uv venv in `.data/cad/`, ignored by Git), then
`bash hardware/cad/tools/run.sh SCRIPT.py`. Assembly children are labelled
(`Internal-Frame`, `Bottom-Cover`, `COMPOUND` = top cover, servos, screws); Y is up.
`tools/pcb_frame_fit.py` checks the V3.2 board against the frame.

## Docs

User-facing build docs are in `README.md`, `docs/` (build and wiring guides),
`hardware/bom/`, `hardware/printing/` and `firmware/README.md` (full API reference).
