// Host test of saving by itself (components/scale_ui/auto_save.h):
//   g++ -std=c++17 -Wall -Wextra -o /tmp/as firmware/esphome-scale/test/auto_save_test.cpp && /tmp/as
#include <cstdio>
#include "../components/scale_ui/auto_save.h"

static int failed = 0;
static void check(bool ok, const char *what) {
  printf("%s  %s\n", ok ? "ok  " : "FAIL", what);
  if (!ok) failed++;
}

struct Sim {
  scale_ui::AutoSave a;
  uint32_t now;
  float tare = 250;
  explicit Sim(uint32_t start = 1000) : now(start) {}
  // how often it saved, and the weight it saved last
  int run(float g, float seconds, float noise = 0.5f) {
    int n = 0;
    for (int i = 0; i < seconds * 5; i++, now += 200)
      if (a.add(g + noise * ((i % 3) - 1), tare, now)) { n++; a.saved(); }
    return n;
  }
};

int main() {
  { Sim s; s.run(0, 3); check(s.run(800, 10) == 0, "nothing chosen: nothing saved"); }
  { Sim s; s.run(0, 3); s.a.choose(s.now, false, true); check(s.run(0, 5) == 0, "chosen, the scale is empty: it waits");
    check(s.run(800, 1) == 0, "not before it lies still"); check(s.run(800, 10) == 1, "put on: saved once"); }
  { Sim s; s.run(0, 3); s.a.choose(s.now, false, true); check(s.run(800, 10, 5) == 0, "it shakes: not saved"); check(s.run(800, 4) == 1, "until it lies still"); }
  { Sim s; s.run(800, 5); s.a.choose(s.now, false, true); check(s.run(800, 3) == 1, "put on first, then chosen: saved"); }
  { Sim s; s.run(0, 1); s.a.choose(s.now, false, true); s.run(800, 5); s.a.choose(s.now, false, true);
    check(s.a.blocked() && s.run(800, 10) == 0, "the next one chosen while the last still lies there: not its weight");
    s.run(0, 2); check(s.run(600, 5) == 1, "after the swap: saved"); }
  { Sim s; s.run(0, 1); s.a.choose(s.now, true, true); s.run(800, 5); s.a.choose(s.now, true, false);
    check(s.run(800, 5) == 0, "the same tag read again: not saved again");
    s.a.choose(s.now, true, true); check(s.run(600, 5) == 1, "another tag, swapped quickly: saved"); }
  { Sim s; s.a.choose(s.now, false, true); check(s.run(0, 200) == 0 && !s.a.waiting(), "forgotten after three minutes"); check(s.run(800, 5) == 0, "then nothing is saved"); }
  { Sim s; s.a.choose(s.now, false, true); check(s.run(150, 5) == 0, "lighter than the empty spool: not saved"); check(s.run(245, 5) == 1, "an empty spool a little lighter: saved"); }
  { Sim s; s.a.choose(s.now, false, true); s.a.cancel(); check(s.run(800, 5) == 0, "cancelled"); }
  { Sim s(0xFFFFFFFF - 2000); s.run(0, 1); s.a.choose(s.now, false, true); check(s.run(800, 6) == 1, "millis() starts over at 0"); }
  printf(failed ? "%d failed\n" : "all good\n", failed);
  return failed != 0;
}
