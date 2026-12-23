#pragma once
#include <Arduino.h>
#include "types.h"

namespace DHTEdge {
  void begin();
  void tick(uint32_t now);
  void getSnapshot(EnvironmentalData &insideData,
                   EnvironmentalData &outsideData, uint32_t now);
}
