#pragma once
#include <Arduino.h>
#include "types.h"

namespace WeightEdge {
  void begin();
  void tick(uint32_t now);
  void getSnapshot(BeeLiveData &target, uint32_t now);
}
