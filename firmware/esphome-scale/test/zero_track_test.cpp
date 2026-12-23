// Host test of the automatic zero (components/scale_ui/zero_track.h):
//   g++ -std=c++17 -Wall -Wextra -o /tmp/zt firmware/esphome-scale/test/zero_track_test.cpp && /tmp/zt
#include <cmath>
#include <cstdio>
#include "../components/scale_ui/zero_track.h"

static int failed = 0;
static void check(bool ok, const char *what) {
  printf("%s  %s\n", ok ? "ok  " : "FAIL", what);
  if (!ok) failed++;
}

// A scale at 5 readings/s; drift is what the load cell adds by itself.
struct Sim {
  scale_ui::ZeroTracker t;
  float g_per_count, zero = 84000, load = 0, drift = 0;
  int n = 0, moves = 0;
  explicit Sim(float gpc = 1 / 674.0f) : g_per_count(gpc) {}
  float raw() { return 84000 + (load + drift + 0.1f * ((n++ % 3) - 1)) / g_per_count; }
  float shown() { return (84000 + (load + drift) / g_per_count - zero) * g_per_count; }
  void run(float seconds, float g_per_hour = 0) {
    for (int i = 0; i < seconds * 5; i++) {
      drift += g_per_hour / 18000;
      if (t.add(raw(), g_per_count, zero)) moves++;
    }
  }
};

int main() {
  { Sim s; float worst = 0;
    for (int h = 0; h < 34; h++) { s.run(3600, h == 0 ? 25 : h < 6 ? 5 : 1); worst = fmaxf(worst, fabsf(s.shown())); }
    check(worst < 0.5f, "empty scale stays at 0 g over Frank's measured drift (34 h)");
    check(s.moves < 400, "few zero changes (each one is saved to flash)"); }
  { Sim s(-1 / 674.0f); s.run(7200, -2); check(fabsf(s.shown()) < 0.5f, "works with swapped A+/A- and falling drift"); }
  { Sim s; s.run(60); s.load = 200; float z = s.zero; s.run(3600);
    check(s.zero == z && fabsf(s.shown() - 200) < 0.5f, "a light empty spool is never zeroed away"); }
  { Sim s; s.run(60); s.load = 800; s.run(8 * 3600, 1); s.load = 0; s.run(30);
    check(fabsf(s.shown()) < 0.5f, "drift under a spool is removed once the scale is empty again"); }
  { Sim s; s.run(60); float z = s.zero;
    for (int g = 0; g <= 300; g += 3) { s.load = g; s.run(0.4f); }
    check(s.zero == z, "zero does not follow a load that is put on slowly"); }
  { Sim s; s.run(60); float z = s.zero; s.load = 5; s.run(5); check(s.zero == z, "waits for a full steady window"); }
  { Sim s; s.drift = 45; float z = s.zero; s.run(3600); check(s.zero == z, "beyond the range only the button zeroes"); }
  { Sim s(0); float z = s.zero; for (int i = 0; i < 200; i++) s.t.add(84000 + i, 0, s.zero);
    check(s.zero == z, "not calibrated: does nothing"); }
  { Sim s; s.t.add(NAN, s.g_per_count, s.zero); s.drift = 3; s.run(30); check(fabsf(s.shown()) < 0.5f, "survives a NaN reading"); }
  return failed ? 1 : 0;
}
