// PixxelSpool wireless scale: what the firmware keeps of a spool, and reading it from PixxelSpool's JSON.
// Part of esphome.h (see __init__.py), so globals can be of these types. No id(...) in here.
#pragma once
#include <array>
#include <cstdio>
#include <string>
#include "esphome/components/json/json_util.h"

namespace scale_ui {

struct Spool {
  int id = 0;                 // 0: none
  std::string name;           // "PLA Basic"
  std::string color;          // "Kobaltblau"
  std::string material;       // "PLA"
  uint32_t hex = 0x808080;    // RRGGBB
  int pct = -1;               // -1: never weighed
  int rest_g = -1;            // -1: unknown
  int net_g = 1000;           // filament on a full spool
  int tare_g = 0;             // empty spool; PixxelSpool takes this off
};

using Tiles = std::array<Spool, 6>;

inline Spool from_json(JsonObject o) {
  Spool s;
  if (o.isNull()) return s;
  s.id = o["id"] | 0;
  s.name = o["name"] | "";
  s.color = o["color"] | "";
  s.material = o["material"] | "";
  s.hex = strtoul(o["hex"] | "808080", nullptr, 16);
  s.pct = o["pct"].isNull() ? -1 : (o["pct"] | -1);
  s.rest_g = o["rest_g"].isNull() ? -1 : (o["rest_g"] | -1);
  s.net_g = o["net_g"] | 1000;
  s.tare_g = o["tare_g"] | 0;
  return s;
}

// "#12  PLA Basic"
inline std::string title(const Spool &s) {
  if (!s.id) return "Keine Rolle gewählt";
  return "#" + std::to_string(s.id) + "  " + s.name;
}

// "Kobaltblau · PLA"
inline std::string subtitle(const Spool &s) {
  if (!s.id) return "Tag auflegen oder \"Rollen\" tippen";
  std::string t = s.color;
  if (!s.material.empty() && s.name.find(s.material) == std::string::npos) t += " · " + s.material;
  return t;
}

// "Gespeichert: 400 g (40 %)"
inline std::string stored(const Spool &s) {
  if (!s.id) return "";
  if (s.rest_g < 0) return "Noch nie gewogen";
  char buf[48];
  snprintf(buf, sizeof buf, "In PixxelSpool: %d g (%d %%)", s.rest_g, s.pct < 0 ? 0 : s.pct);
  return buf;
}

// tile text: "#12\nPLA Basic\nKobaltblau\n812 g · 81 %"
inline std::string tile(const Spool &s) {
  std::string rest;
  char buf[24];
  if (s.rest_g >= 0) {
    snprintf(buf, sizeof buf, "%d g", s.rest_g);
    rest = buf;
    if (s.pct >= 0) { snprintf(buf, sizeof buf, " · %d %%", s.pct); rest += buf; }
  } else if (s.pct >= 0) {
    snprintf(buf, sizeof buf, "~%d %%", s.pct);
    rest = buf;
  } else {
    rest = "nie gewogen";
  }
  return "#" + std::to_string(s.id) + "\n" + s.name + "\n" + s.color + "\n" + rest;
}

}  // namespace scale_ui
