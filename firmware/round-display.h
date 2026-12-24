// Round 1.28" GC9A01 display (240x240, SPI) in place of the SSD1306 OLED. It takes the same
// 128x64 one-bit picture and drawing calls, so faces and text stay as they are, and shows the
// picture 1.75 times larger: 224x112 pixels, which keeps every face inside the circle.
// Needs the library "Adafruit GC9A01A".
#pragma once
#include <Adafruit_GC9A01A.h>
#include <SPI.h>

#define SSD1306_BLACK 0
#define SSD1306_WHITE 1

class RoundDisplay : public GFXcanvas1 {
public:
  RoundDisplay(int8_t cs, int8_t dc, int8_t rst, uint16_t color)
      : GFXcanvas1(128, 64), tft_(&SPI, dc, cs, rst) {
    // from black to the face colour (RGB565) in 16 steps
    for (uint32_t i = 0; i <= 16; i++)
      shade_[i] = ((color >> 11) * i / 16) << 11 | ((color >> 5 & 63) * i / 16) << 5 | (color & 31) * i / 16;
  }

  bool begin(int8_t sck, int8_t mosi) {
    if (!getBuffer()) return false;
    SPI.begin(sck, -1, mosi, -1);  // the library's own begin() keeps these pins
    tft_.begin(40000000);
    tft_.fillScreen(0);
    return true;
  }

  void clearDisplay() { fillScreen(SSD1306_BLACK); }

  // A new pixel covers 4/7 of an old one in each direction: mix the up to four old pixels under it.
  void display() {
    uint16_t line[WIDE];
    tft_.startWrite();
    tft_.setAddrWindow((240 - WIDE) / 2, (240 - TALL) / 2, WIDE, TALL);
    for (int y = 0; y < TALL; y++) {
      const uint8_t *top = getBuffer() + 4 * y / 7 * 16, *bottom = getBuffer() + (4 * y + 3) / 7 * 16;
      int topPart = min(4, 7 - 4 * y % 7);
      for (int x = 0; x < WIDE; x++) {
        int left = 4 * x / 7, right = (4 * x + 3) / 7, leftPart = min(4, 7 - 4 * x % 7);
        int t = leftPart * lit(top, left) + (4 - leftPart) * lit(top, right);
        int b = leftPart * lit(bottom, left) + (4 - leftPart) * lit(bottom, right);
        line[x] = shade_[topPart * t + (4 - topPart) * b];
      }
      tft_.writePixels(line, WIDE);
    }
    tft_.endWrite();
  }

  void sleep() {
    tft_.sendCommand(GC9A01A_DISPOFF);
    tft_.sendCommand(GC9A01A_SLPIN);
  }

private:
  static const int WIDE = 224, TALL = 112;
  Adafruit_GC9A01A tft_;
  uint16_t shade_[17];
  static int lit(const uint8_t *row, int x) { return row[x >> 3] >> (7 - (x & 7)) & 1; }
};
