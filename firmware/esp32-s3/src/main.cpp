#include <Arduino.h>
#include <WiFi.h>
#include "secrets.h"
#include <HTTPClient.h>

#include "config.h"
#include "pins.h"
#include "types.h"
#include "sensors/DHTManager.h"
#include "sensors/WeightManager.h"
#include "network/TelemetryPublisher.h"


// =================================================
// BeeLive Objects
// =================================================

BeeLiveData hiveData;

// Sensor edge modules use internal state.


// =================================================
// Camera Communication
// =================================================


const char* CAMERA_IP = "CAMERA IP ADDRESS";
const uint16_t CAMERA_PORT = 80;


// =================================================
// Test ESP32-S3 → ESP32-CAM Status Communication
// =================================================

void testCameraConnection()
{
    Serial0.println();
    Serial0.println("=================================");
    Serial0.println("Camera Status Check");
    Serial0.println("=================================");

    // -------------------------------------------------
    // Check Wi-Fi
    // -------------------------------------------------

    if (WiFi.status() != WL_CONNECTED)
    {
        Serial0.println(
            "Wi-Fi: NOT CONNECTED"
        );

        Serial0.println(
            "Camera Status: UNKNOWN"
        );

        Serial0.println(
            "================================="
        );

        return;
    }

    // -------------------------------------------------
    // Display Network Information
    // -------------------------------------------------

    Serial0.print(
        "S3 IP Address: "
    );

    Serial0.println(
        WiFi.localIP()
    );

    Serial0.print(
        "Camera IP: "
    );

    Serial0.println(
        CAMERA_IP
    );

    // -------------------------------------------------
    // Create HTTP Request
    // -------------------------------------------------

    HTTPClient http;

    http.setConnectTimeout(3000);
    http.setTimeout(3000);

    String url =
        String("http://") +
        CAMERA_IP +
        ":" +
        String(CAMERA_PORT) +
        "/api/status";

    Serial0.print(
        "Requesting: "
    );

    Serial0.println(
        url
    );

    // -------------------------------------------------
    // Start HTTP Connection
    // -------------------------------------------------

    if (!http.begin(url))
    {
        Serial0.println(
            "HTTP Client initialization FAILED"
        );

        Serial0.println(
            "Camera Status: UNKNOWN"
        );

        Serial0.println(
            "================================="
        );

        return;
    }

    // -------------------------------------------------
    // Send GET Request
    // -------------------------------------------------

    int httpCode =
        http.GET();

    // -------------------------------------------------
    // Process Response
    // -------------------------------------------------

    if (httpCode > 0)
    {
        Serial0.print(
            "HTTP Response Code: "
        );

        Serial0.println(
            httpCode
        );

        String response =
            http.getString();

        Serial0.println(
            "Camera Response:"
        );

        Serial0.println(
            response
        );

        if (httpCode == HTTP_CODE_OK)
        {
            Serial0.println(
                "Camera Status: ONLINE"
            );

            if (response.indexOf(
                    "\"status\":\"online\""
                ) >= 0)
            {
                Serial0.println(
                    "Camera Server: HEALTHY"
                );
            }
            else
            {
                Serial0.println(
                    "Camera Server: RESPONSE UNEXPECTED"
                );
            }

            if (response.indexOf(
                    "\"stream\":\"available\""
                ) >= 0)
            {
                Serial0.println(
                    "Video Stream: AVAILABLE"
                );
            }
            else
            {
                Serial0.println(
                    "Video Stream: STATUS UNKNOWN"
                );
            }
        }
        else
        {
            Serial0.println(
                "Camera Status: HTTP ERROR"
            );
        }
    }
    else
    {
        Serial0.print(
            "HTTP Request Failed: "
        );

        Serial0.println(
            http.errorToString(
                httpCode
            )
        );

        Serial0.println(
            "Camera Status: OFFLINE / UNREACHABLE"
        );
    }

    // -------------------------------------------------
    // Close HTTP Connection
    // -------------------------------------------------

    http.end();

    Serial0.println(
        "================================="
    );
}


// =================================================
// Serial Command Handler
// =================================================

void handleSerialCommand()
{
    if (!Serial0.available())
        return;

    String command = Serial0.readStringUntil('\n');

    command.trim();

    if (command.equalsIgnoreCase("START_VIDEO"))
    {
        Serial0.println();
        Serial0.println("=================================");
        Serial0.println("Video Monitoring Command");
        Serial0.println("=================================");

        if (WiFi.status() != WL_CONNECTED)
        {
            Serial0.println("Wi-Fi: NOT CONNECTED");
            Serial0.println("Video Monitoring: FAILED");
            Serial0.println("=================================");
            return;
        }

        Serial0.println("Checking ESP32-CAM...");

        HTTPClient http;

        http.setConnectTimeout(3000);
        http.setTimeout(3000);

        String url =
            String("http://") +
            CAMERA_IP +
            ":" +
            String(CAMERA_PORT) +
            "/api/status";

        if (!http.begin(url))
        {
            Serial0.println("HTTP Client initialization FAILED");
            Serial0.println("Video Monitoring: FAILED");

            http.end();

            Serial0.println("=================================");
            return;
        }

        int httpCode = http.GET();

        if (httpCode == HTTP_CODE_OK)
        {
            String response = http.getString();

            if (response.indexOf("\"status\":\"online\"") >= 0 &&
                response.indexOf("\"stream\":\"available\"") >= 0)
            {
                Serial0.println("Camera: ONLINE");
                Serial0.println("Video Stream: AVAILABLE");

                Serial0.println();
                Serial0.println("Video Monitoring: READY");

                Serial0.print("Open video stream: http://");
                Serial0.print(CAMERA_IP);
                Serial0.println("/stream");
            }
            else
            {
                Serial0.println("Camera: ONLINE");
                Serial0.println("Video Stream: UNAVAILABLE");
                Serial0.println("Video Monitoring: FAILED");
            }
        }
        else
        {
            Serial0.print("Camera HTTP Error: ");
            Serial0.println(httpCode);

            Serial0.println("Video Monitoring: FAILED");
        }

        http.end();

        Serial0.println("=================================");
    }
    else
    {
        Serial0.print("Unknown command: ");
        Serial0.println(command);

        Serial0.println("Available command:");
        Serial0.println("START_VIDEO");
    }
}


// =============================================================
// BeeLive ESP32-S3 - Integrated sensor processing
// DHT22 (2 sensors), HX711 edge processing, ESP32-CAM status
// =============================================================
void setup() {
    Serial0.begin(BeeLiveConfig::SERIAL_BAUD_RATE);
    delay(1200);

    Serial0.println();
    Serial0.println("=================================");
    Serial0.println("       BeeLive Firmware");
    Serial0.println("=================================");
    Serial0.print("Project: ");
    Serial0.println(BeeLiveConfig::PROJECT_NAME);
    Serial0.print("Firmware Version: ");
    Serial0.println(BeeLiveConfig::FIRMWARE_VERSION);
    Serial0.println("Integration: DHT22 + HX711 + ESP32-CAM");
    Serial0.println("HX711: PROTOTYPE BENCH DISPLAY ONLY");

    // Use the original bench-test configuration: EMPTY platform at tare.
    // The stand-alone WeightEdge::begin() can wait for HX711 readiness
    // and perform a 20-sample tare. Do not start with a hive/load on it.
    Serial0.println("Initializing DHT22 edge processing...");
    DHTEdge::begin();
    Serial0.println("Initializing HX711 edge processing (empty platform)...");
    WeightEdge::begin();
    Serial0.println("Sensor edge modules initialized");

    // Preserve the existing ESP32-S3 Wi-Fi + ESP32-CAM link.
    WiFi.mode(WIFI_STA);
    WiFi.setSleep(false);
    WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
    Serial0.print("Connecting ESP32-S3 to Wi-Fi");
    const uint32_t wifiStart = millis();
    while (WiFi.status() != WL_CONNECTED &&
           (uint32_t)(millis() - wifiStart) < 15000UL) {
        delay(500);
        Serial0.print(".");
    }
    Serial0.println();
    if (WiFi.status() == WL_CONNECTED) {
        Serial0.println("Wi-Fi connected!");
        Serial0.print("ESP32-S3 IP address: ");
        Serial0.println(WiFi.localIP());
        Serial0.print("ESP32-CAM IP address: ");
        Serial0.println(CAMERA_IP);
    } else {
        Serial0.println("Wi-Fi connection FAILED (sensors still operate locally)");
    }
    TelemetryPublisher::begin();
    testCameraConnection();
    Serial0.println("BeeLive sensor integration ready");
    Serial0.println("Serial command: START_VIDEO");
    Serial0.println("=================================");
}


void loop() {
    handleSerialCommand();

    DHTEdge::tick(millis());
    WeightEdge::tick(millis());

    const uint32_t now = millis();

    DHTEdge::getSnapshot(
        hiveData.inside,
        hiveData.outside,
        now
    );

    WeightEdge::getSnapshot(hiveData, now);

    hiveData.timestamp = now;
    TelemetryPublisher::tick(hiveData, now);
}