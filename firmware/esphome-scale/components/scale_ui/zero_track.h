// Automatic zero of the scale: load cells and their mounting creep, so the reading of an empty scale wanders by grams
// per day. While the scale is empty (reading near 0 and steady), the zero follows. Tested by test/zero_track_test.cpp.
#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>

namespace scale_ui {

class ZeroTracker {
 public:
  static constexpr size_t WINDOW = 50;        // readings, 10 s at 200 ms
  static constexpr float RANGE_G = 30.0f;     // more than this is a load (empty spools weigh well over 100 g)
  static constexpr float STEADY_G = 1.0f;     // spread of a steady window
  static constexpr float DEADBAND_G = 0.3f;   // leave smaller errors alone: every change of the zero goes to flash

  // Feed every raw reading. Moves zero_raw and returns true when the empty scale has drifted.
  bool add(float raw, float g_per_count, float &zero_raw) {
    float g = (raw - zero_raw) * g_per_count;
    if (g_per_count == 0 || !std::isfinite(g) || std::fabs(g) > RANGE_G) {
      reset();
      return false;
    }
    g_[count_++] = g;
    if (count_ < WINDOW) return false;
    reset();
    auto [lo, hi] = std::minmax_element(g_.begin(), g_.end());
    if (*hi - *lo > STEADY_G) return false;
    float mean = 0;
    for (float v : g_) mean += v / WINDOW;
    if (std::fabs(mean) < DEADBAND_G) return false;
    zero_raw += mean / g_per_count;
    return true;
  }

  void reset() { count_ = 0; }

 private:
  std::array<float, WINDOW> g_{};
  size_t count_ = 0;
};

}  // namespace scale_ui
