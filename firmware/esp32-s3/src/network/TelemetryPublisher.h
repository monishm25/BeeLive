#pragma once

#include "types.h"

namespace TelemetryPublisher {

    void begin();

    void tick(const BeeLiveData &data, uint32_t now);

}