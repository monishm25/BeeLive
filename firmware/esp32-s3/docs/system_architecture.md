```mermaid
flowchart TB
    DHT["Inside and Outside DHT22 Sensors"]
    LOAD["20 kg Load Cell + HX711"]

    subgraph EDGE[" "]
        ESP["Edge Processing on ESP32-S3"]
        VALID["Sensor Validation"]
        FILTER["Temperature and Humidity Filtering"]
        WEIGHT["Weight Tare and Stabilization"]
        ALERT["Threshold and Rapid-Change Detection"]
        BENCH["Bench Weight Display"]
        DATA["Processed Readings and Alert Events"]

        ESP --> VALID
        VALID --> FILTER
        VALID --> WEIGHT
        FILTER --> ALERT
        WEIGHT --> BENCH
        BENCH --> DATA
        ALERT --> DATA
    end

    DHT --> ESP
    LOAD --> ESP

    DATA -->|"Wi-Fi / HTTP"| API["Python Flask Backend"]
    API <-->|"Store and Retrieve"| DB[("MongoDB Atlas")]

    BENCH --> ML["Chronos Weight Forecasting"]
    ML -->|"Forecast and Days to Target"| API

    API <-->|"Readings and Predictions"| DASH["React Web Dashboard"]
    API -->|"Environmental Alerts"| TG["Telegram Notifications"]

    CAM["ESP32-CAM"] -->|"On-Demand Video"| DASH
    DASH --> USER["User / Beekeeper"]
    TG --> USER

    classDef hardware fill:#e8f0fe,stroke:#356ac3,color:#111;
    classDef edge fill:#e8f5e9,stroke:#388e3c,color:#111;
    classDef backend fill:#fff3e0,stroke:#ef8c00,color:#111;
    classDef interface fill:#f3e5f5,stroke:#8e44ad,color:#111;

    class DHT,LOAD,CAM hardware;
    class VALID,FILTER,WEIGHT,ALERT,BENCH,DATA edge;
    class API,DB,ML backend;
    class DASH,TG,USER interface;

    style ESP fill:#d4edda,stroke:#237a36,stroke-width:2px,color:#111;
    style EDGE fill:#f5fbf5,stroke:#388e3c,stroke-width:2px;

```