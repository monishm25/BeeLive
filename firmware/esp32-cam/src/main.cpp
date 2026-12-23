#include <Arduino.h>
#include <WiFi.h>
#include "secrets.h"
#include "esp_camera.h"
#include "esp_http_server.h"
#include "img_converters.h"

// =========================================================
// Wi-Fi — enter your credentials
// =========================================================


// =========================================================
// AI-Thinker ESP32-CAM / RYHX M21-45
// =========================================================

#define PWDN_GPIO_NUM     32
#define RESET_GPIO_NUM    -1
#define XCLK_GPIO_NUM      0
#define SIOD_GPIO_NUM     26
#define SIOC_GPIO_NUM     27

#define Y9_GPIO_NUM       35
#define Y8_GPIO_NUM       34
#define Y7_GPIO_NUM       39
#define Y6_GPIO_NUM       36
#define Y5_GPIO_NUM       21
#define Y4_GPIO_NUM       19
#define Y3_GPIO_NUM       18
#define Y2_GPIO_NUM        5

#define VSYNC_GPIO_NUM    25
#define HREF_GPIO_NUM     23
#define PCLK_GPIO_NUM     22

constexpr uint16_t STATUS_PORT = 80;
constexpr uint16_t STREAM_PORT = 81;

// Separate HTTP server tasks.
httpd_handle_t server       = nullptr;
httpd_handle_t streamServer = nullptr;

// =========================================================
// Stream format
// =========================================================

static const char STREAM_CONTENT_TYPE[] =
    "multipart/x-mixed-replace;boundary=frame";

static const char STREAM_BOUNDARY[] =
    "\r\n--frame\r\n";

static const char STREAM_PART[] =
    "Content-Type: image/jpeg\r\n"
    "Content-Length: %u\r\n\r\n";

// =========================================================
// Camera web page
// Starts video only when this page is opened.
// =========================================================

static const char INDEX_HTML[] PROGMEM = R"rawliteral(
<!DOCTYPE html>
<html>
<head>
  <meta charset="UTF-8">
  <meta name="viewport"
        content="width=device-width, initial-scale=1.0">
  <title>BeeLive - Live Video Monitoring</title>
  <style>
    body {
      margin: 0;
      background: #111;
      color: white;
      font-family: Arial, sans-serif;
      text-align: center;
    }
    h1 {
      margin: 20px 0 5px;
    }
    p {
      color: #aaa;
      margin-top: 5px;
    }
    .video-container {
      width: 320px;
      max-width: 90%;
      margin: 25px auto;
    }
    img {
      width: 320px;
      max-width: 100%;
      height: auto;
      display: block;
      margin: 0 auto;
      border-radius: 8px;
    }
  </style>
</head>
<body>
  <h1>BeeLive</h1>
  <p>ESP32-CAM Live Hive Monitoring</p>

  <div class="video-container">
    <img id="live-stream" alt="Live camera stream">
  </div>

  <script>
    const streamUrl = new URL(window.location.href);
    streamUrl.port = "81";
    streamUrl.pathname = "/stream";
    streamUrl.search = "";
    streamUrl.hash = "";
    document.getElementById("live-stream").src = streamUrl.href;
  </script>
</body>
</html>
)rawliteral";

// =========================================================
// Port 80 handlers
// =========================================================

static esp_err_t index_handler(httpd_req_t* req)
{
    httpd_resp_set_type(req, "text/html");

    return httpd_resp_send(
        req,
        INDEX_HTML,
        HTTPD_RESP_USE_STRLEN
    );
}

static esp_err_t status_handler(httpd_req_t* req)
{
    const char* response =
        "{\"device\":\"ESP32-CAM\","
        "\"status\":\"online\","
        "\"stream\":\"available\"}";

    httpd_resp_set_type(req, "application/json");
    httpd_resp_set_hdr(
        req,
        "Access-Control-Allow-Origin",
        "*"
    );
    httpd_resp_set_hdr(req, "Cache-Control", "no-store");

    return httpd_resp_send(
        req,
        response,
        HTTPD_RESP_USE_STRLEN
    );
}

// =========================================================
// Port 81 stream handler
// =========================================================

static esp_err_t stream_handler(httpd_req_t* req)
{
    esp_err_t result = httpd_resp_set_type(
        req,
        STREAM_CONTENT_TYPE
    );

    if (result != ESP_OK) {
        return result;
    }

    httpd_resp_set_hdr(
        req,
        "Access-Control-Allow-Origin",
        "*"
    );
    httpd_resp_set_hdr(req, "Cache-Control", "no-store");

    Serial.println("Video client connected");

    while (true) {
        camera_fb_t* fb = esp_camera_fb_get();

        if (fb == nullptr) {
            Serial.println("Camera frame capture failed");
            result = ESP_FAIL;
            break;
        }

        uint8_t* jpgBuffer = nullptr;
        size_t jpgLength = 0;
        bool convertedBuffer = false;

        if (fb->format == PIXFORMAT_JPEG) {
            // Keep framebuffer until its JPEG has been sent.
            jpgBuffer = fb->buf;
            jpgLength = fb->len;
        } else {
            // Preserve RGB565 -> JPEG conversion.
            bool converted = frame2jpg(
                fb,
                70,
                &jpgBuffer,
                &jpgLength
            );

            esp_camera_fb_return(fb);
            fb = nullptr;
            convertedBuffer = true;

            if (!converted || jpgBuffer == nullptr) {
                if (jpgBuffer != nullptr) {
                    free(jpgBuffer);
                }

                Serial.println("JPEG conversion failed");
                result = ESP_FAIL;
                break;
            }
        }

        char partBuffer[96];

        int headerLength = snprintf(
            partBuffer,
            sizeof(partBuffer),
            STREAM_PART,
            static_cast<unsigned int>(jpgLength)
        );

        if (headerLength <= 0 ||
            static_cast<size_t>(headerLength) >=
                sizeof(partBuffer)) {
            result = ESP_FAIL;
        } else {
            result = httpd_resp_send_chunk(
                req,
                STREAM_BOUNDARY,
                strlen(STREAM_BOUNDARY)
            );

            if (result == ESP_OK) {
                result = httpd_resp_send_chunk(
                    req,
                    partBuffer,
                    headerLength
                );
            }

            if (result == ESP_OK) {
                result = httpd_resp_send_chunk(
                    req,
                    reinterpret_cast<const char*>(jpgBuffer),
                    jpgLength
                );
            }
        }

        // Release every buffer, including on send failure.
        if (fb != nullptr) {
            esp_camera_fb_return(fb);
        }

        if (convertedBuffer && jpgBuffer != nullptr) {
            free(jpgBuffer);
        }

        if (result != ESP_OK) {
            break;
        }

        // Allow other tasks, including status requests, to run.
        delay(1);
    }

    Serial.println("Video client disconnected");
    return result;
}

// =========================================================
// Start independent status and stream servers
// =========================================================

bool startCameraServer()
{
    httpd_config_t webConfig = HTTPD_DEFAULT_CONFIG();

    webConfig.server_port = STATUS_PORT;
    webConfig.stack_size = 8192;

    httpd_uri_t indexUri = {};
    indexUri.uri = "/";
    indexUri.method = HTTP_GET;
    indexUri.handler = index_handler;

    httpd_uri_t statusUri = {};
    statusUri.uri = "/api/status";
    statusUri.method = HTTP_GET;
    statusUri.handler = status_handler;

    httpd_uri_t streamUri = {};
    streamUri.uri = "/stream";
    streamUri.method = HTTP_GET;
    streamUri.handler = stream_handler;

    esp_err_t result = httpd_start(
        &server,
        &webConfig
    );

    if (result != ESP_OK) {
        Serial.printf(
            "Status server start failed: 0x%x\n",
            static_cast<unsigned int>(result)
        );
        return false;
    }

    result = httpd_register_uri_handler(server, &indexUri);

    if (result == ESP_OK) {
        result = httpd_register_uri_handler(
            server,
            &statusUri
        );
    }

    if (result != ESP_OK) {
        Serial.printf(
            "Status/page registration failed: 0x%x\n",
            static_cast<unsigned int>(result)
        );

        httpd_stop(server);
        server = nullptr;
        return false;
    }

    httpd_config_t streamConfig = HTTPD_DEFAULT_CONFIG();

    streamConfig.server_port = STREAM_PORT;

    // Each HTTP server needs a different control port too.
    streamConfig.ctrl_port = webConfig.ctrl_port + 1;
    streamConfig.stack_size = 8192;

    result = httpd_start(
        &streamServer,
        &streamConfig
    );

    if (result == ESP_OK) {
        result = httpd_register_uri_handler(
            streamServer,
            &streamUri
        );
    }

    if (result != ESP_OK) {
        Serial.printf(
            "Stream server setup failed: 0x%x\n",
            static_cast<unsigned int>(result)
        );

        if (streamServer != nullptr) {
            httpd_stop(streamServer);
            streamServer = nullptr;
        }

        httpd_stop(server);
        server = nullptr;
        return false;
    }

    Serial.println("Status server ready on port 80");
    Serial.println("Stream server ready on port 81");

    return true;
}

// =========================================================
// Camera initialization — preserve working settings
// =========================================================

bool initializeCamera()
{
    camera_config_t config = {};

    config.ledc_channel = LEDC_CHANNEL_0;
    config.ledc_timer   = LEDC_TIMER_0;

    config.pin_d0 = Y2_GPIO_NUM;
    config.pin_d1 = Y3_GPIO_NUM;
    config.pin_d2 = Y4_GPIO_NUM;
    config.pin_d3 = Y5_GPIO_NUM;
    config.pin_d4 = Y6_GPIO_NUM;
    config.pin_d5 = Y7_GPIO_NUM;
    config.pin_d6 = Y8_GPIO_NUM;
    config.pin_d7 = Y9_GPIO_NUM;

    config.pin_xclk  = XCLK_GPIO_NUM;
    config.pin_pclk  = PCLK_GPIO_NUM;
    config.pin_vsync = VSYNC_GPIO_NUM;
    config.pin_href  = HREF_GPIO_NUM;

    config.pin_sccb_sda = SIOD_GPIO_NUM;
    config.pin_sccb_scl = SIOC_GPIO_NUM;

    config.pin_pwdn  = PWDN_GPIO_NUM;
    config.pin_reset = RESET_GPIO_NUM;

    config.xclk_freq_hz = 10000000;

    config.pixel_format = PIXFORMAT_RGB565;
    config.frame_size = FRAMESIZE_QVGA;
    config.jpeg_quality = 70;
    config.fb_count = 1;

    if (psramFound()) {
        Serial.println("PSRAM detected");

        config.fb_location = CAMERA_FB_IN_PSRAM;
        config.grab_mode = CAMERA_GRAB_LATEST;
    } else {
        Serial.println("PSRAM not detected");

        config.fb_location = CAMERA_FB_IN_DRAM;
        config.grab_mode = CAMERA_GRAB_WHEN_EMPTY;
    }

    Serial.println("Initializing camera...");

    esp_err_t result = esp_camera_init(&config);

    if (result != ESP_OK) {
        Serial.printf(
            "Camera initialization failed: 0x%x\n",
            static_cast<unsigned int>(result)
        );
        return false;
    }

    Serial.println("Camera initialized successfully");
    return true;
}

// =========================================================
// Setup
// =========================================================

void setup()
{
    Serial.begin(115200);
    delay(2000);

    Serial.println();
    Serial.println("========================================");
    Serial.println("BeeLive ESP32-CAM Video Monitoring");
    Serial.println("========================================");

    Serial.printf(
        "Free heap: %u bytes\n",
        static_cast<unsigned int>(ESP.getFreeHeap())
    );

    Serial.printf(
        "Free PSRAM: %u bytes\n",
        static_cast<unsigned int>(ESP.getFreePsram())
    );

    if (!initializeCamera()) {
        Serial.println("Camera initialization FAILED.");
        return;
    }

    WiFi.mode(WIFI_STA);
    WiFi.setSleep(false);
    WiFi.setAutoReconnect(true);

    Serial.println("Connecting to Wi-Fi...");
    WiFi.begin(WIFI_SSID, WIFI_PASSWORD);

    while (WiFi.status() != WL_CONNECTED) {
        delay(500);
        Serial.print(".");
    }

    Serial.println();
    Serial.println("Wi-Fi connected!");

    if (!startCameraServer()) {
        Serial.println("Camera HTTP servers FAILED.");
        return;
    }

    String cameraIP = WiFi.localIP().toString();

    Serial.println();
    Serial.println("========================================");
    Serial.println("LIVE VIDEO MONITORING READY");
    Serial.println("========================================");

    Serial.print("Camera page: http://");
    Serial.print(cameraIP);
    Serial.println("/");

    Serial.print("Status URL: http://");
    Serial.print(cameraIP);
    Serial.println("/api/status");

    Serial.print("Dashboard stream URL: http://");
    Serial.print(cameraIP);
    Serial.println(":81/stream");
}

// =========================================================
// Loop
// =========================================================

void loop()
{
    delay(1000);
}