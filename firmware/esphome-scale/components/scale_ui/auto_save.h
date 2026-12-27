// Saves the weight by itself: a spool was chosen (on the display, in PixxelSpool or by its tag) and lies still on the scale.
// Once for every choice, and never the weight of the spool that was weighed before and still lies there.
// Tested by test/auto_save_test.cpp.
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>

namespace scale_ui {

class AutoSave {
 public:
  static constexpr float LOAD_G = 60.0f;         // less than this: nothing lies on it (an empty spool weighs over 100 g)
  static constexpr float STEADY_G = 2.0f;        // it lies still: the readings stay this close together ...
  static constexpr uint32_t STEADY_MS = 1500;    // ... this long
  static constexpr uint32_t EMPTY_MS = 600;      // empty this long: the last spool was taken off
  static constexpr uint32_t WAIT_MS = 180000;    // a spool chosen and not put on: forgotten (as PICK_S in scale.py)
  static constexpr float UNDER_G = 15.0f;        // an empty spool may be this much lighter than in its data

  // A spool was chosen. by_tag: its tag was just read, so it is the one that lies there now.
  void choose(uint32_t now, bool by_tag, bool other) {
    armed_ = true;
    chosen_at_ = now;
    if (by_tag && other) done_ = false;
  }
  void cancel() { armed_ = false; }
  // The weight that lies there is stored, by itself or with the button.
  void saved() {
    armed_ = false;
    done_ = true;
  }
  bool waiting() const { return armed_; }
  // The spool weighed last still lies there: it has to go first.
  bool blocked() const { return armed_ && done_; }
  bool steady(uint32_t now) const { return has_ && now - since_ >= STEADY_MS; }

  // Every reading in grams. True once: save it now.
  bool add(float g, float tare, uint32_t now) {
    if (!std::isfinite(g)) {
      has_ = false;
      return false;
    }
    if (!has_ || std::max(hi_, g) - std::min(lo_, g) > STEADY_G) {
      has_ = true;
      lo_ = hi_ = g;
      since_ = now;
    } else {
      lo_ = std::min(lo_, g);
      hi_ = std::max(hi_, g);
    }
    if (g >= LOAD_G) {
      empty_ = false;
    } else {
      if (!empty_) empty_at_ = now;
      empty_ = true;
      if (now - empty_at_ >= EMPTY_MS) done_ = false;
    }
    if (armed_ && now - chosen_at_ > WAIT_MS) armed_ = false;
    if (!armed_ || done_ || g < LOAD_G || g < tare - UNDER_G || !steady(now)) return false;
    armed_ = false;
    return true;
  }

 private:
  bool armed_{false}, done_{false}, has_{false}, empty_{false};
  float lo_{0}, hi_{0};
  uint32_t since_{0}, empty_at_{0}, chosen_at_{0};
};

}  // namespace scale_ui
