#pragma once

// Replace this example IP with your laptop's Wi-Fi IPv4 address.
// The laptop runs the Flask backend.
#define BEELIVE_TELEMETRY_URL \
    "http://IP4_ADDRESS_OF_LAPTOP:5000/api/telemetry"

// Identity sent with each reading.
#define BEELIVE_DEVICE_ID "esp32-s3-beelive-01"
#define BEELIVE_HIVE_ID "HV-001"