# 🐝 BeeLive – IoT-Based Beehive Monitoring and Alerting System



BeeLive is an **IoT-based beehive monitoring and alerting system** designed to reduce the need for frequent manual hive inspections through remote environmental monitoring, weight tracking, real-time data visualization and automated alerts.



The system combines embedded hardware, cloud-connected backend services, a web dashboard and predictive analysis to help monitor beehive conditions and observe changes over time.



---



## 📌 Project Overview



Traditional beehive monitoring often requires beekeepers to physically inspect hives to understand their environmental conditions and development. Frequent manual inspections can be time-consuming and may disturb the colony.



BeeLive addresses this problem by integrating sensors and IoT technologies to collect hive data, process readings, store monitoring information and make it accessible through a web-based dashboard.



The system monitors:



- **Inside Temperature:** Temperature within the beehive.

- **Outside Temperature:** Ambient temperature surrounding the hive.

- **Inside Humidity:** Humidity within the beehive.

- **Outside Humidity:** Ambient humidity.

- **Hive Weight:** Weight measurements using a load cell and HX711 module.



The collected information is presented through a centralized dashboard, with alerts for abnormal environmental conditions.



## ✨ Key Features



### 1. Environmental Monitoring

- Dual DHT22 sensors for inside and outside temperature and humidity.

- Continuous sensor data acquisition.

- Edge-side processing and validation of sensor readings.

- Monitoring of environmental changes.



### 2. Hive Weight Monitoring

- Load cell interfaced through the HX711 amplifier.

- Weight measurement and trend visualization.

- Historical weight data for observing changes in hive mass.



### 3. Real-Time Web Dashboard

- Centralized monitoring interface.

- Environmental metric cards and hive status.

- Historical analytics and graphical visualization.

- Device connectivity and data freshness indicators.



### 4. Automated Alert System

- Detection of abnormal temperature and humidity conditions.

- Alert generation based on configured thresholds.

- Telegram notifications for important monitoring events.

- Alert history available through the dashboard.



### 5. Camera Monitoring

- Separate ESP32-CAM module for visual monitoring.

- Browser-based live camera stream.

- Video monitoring starts when requested through the dashboard.



### 6. Predictive Analysis

- Hive weight trend analysis.

- Experimental forecasting and harvest-related prediction functionality.

- Prediction status reporting based on available data and model readiness.

- Historical data used to support analysis.



> **Note:** Predictions are dependent on available historical data and model status. They are not a guarantee of honey yield or harvest readiness.



---



## 🏗️ System Architecture



BeeLive follows an IoT-based architecture that connects the hardware monitoring layer with backend processing, database storage and a web-based visualization layer.



```mermaid

flowchart TD

&#x20;   A["DHT22 Sensors"] --> B["ESP32-S3"]

&#x20;   C["Load Cell + HX711"] --> B

&#x20;   B --> D["Edge Processing"]

&#x20;   D --> E["Flask Backend"]

&#x20;   E --> F[("MongoDB Atlas")]

&#x20;   E --> G["Alert Engine"]

&#x20;   G --> H["Telegram Notifications"]

&#x20;   F --> I["React Web Dashboard"]

&#x20;   E --> I

&#x20;   J["ESP32-CAM"] --> K["Camera Monitoring"]

&#x20;   K --> I

&#x20;   F --> L["Prediction and Analytics"]

&#x20;   L --> I

```



### Architecture Components



| Layer | Components | Responsibility |

|---|---|---|

| Hardware | ESP32-S3, DHT22, HX711, Load Cell | Sensor data acquisition |

| Edge Processing | ESP32-S3 firmware | Reading validation and preprocessing |

| Communication | Wi-Fi, HTTP APIs, optional MQTT integration | Data transmission |

| Backend | Python, Flask | Data handling, processing and alert management |

| Database | MongoDB Atlas | Monitoring data storage and retrieval |

| Frontend | React, Vite | Dashboard and data visualization |

| Notifications | Telegram Bot API | Remote alert delivery |

| Camera | ESP32-CAM | Browser-requested visual monitoring |

| Prediction | Python-based prediction services | Weight trend and harvest-related analysis |



## 🔄 Working Methodology



1\. **Data Acquisition:** DHT22 sensors collect inside and outside temperature and humidity. The load cell measures hive weight through the HX711 module.



2\. **Edge Processing:** The ESP32-S3 reads sensor values and performs initial processing and validation before transmission.



3\. **Data Transmission:** The ESP32-S3 communicates with the backend through the configured network communication interface.



4\. **Backend Processing:** The Flask backend receives incoming readings, validates the data and coordinates monitoring services.



5\. **Database Storage:** Monitoring information is stored and retrieved through MongoDB Atlas for dashboard visualization and historical analysis.



6\. **Alert Generation:** The alert engine evaluates monitoring conditions and generates notifications when configured thresholds are exceeded.



7\. **Dashboard Visualization:** The React dashboard displays sensor readings, device status, alerts, historical analytics and prediction information.



8\. **Camera Monitoring:** The ESP32-CAM provides a separate video monitoring facility that can be started from the dashboard.



9\. **Predictive Analysis:** Historical hive weight information is used by prediction services to support trend analysis and harvest-related forecasting.



---



## 🧰 Technologies Used



| Category | Technologies |

|---|---|

| Microcontroller | ESP32-S3, ESP32-CAM |

| Sensors | DHT22 |

| Weight Measurement | Load Cell, HX711 |

| Embedded Development | Arduino Framework, PlatformIO |

| Programming Languages | C/C++, Python, JavaScript |

| Frontend | React, Vite, CSS |

| Backend | Python, Flask |

| Database | MongoDB Atlas |

| Notifications | Telegram Bot API |

| Data Visualization | React-based charts and dashboard components |

| Prediction | Python-based prediction services |

| Version Control | Git and GitHub |



## Repository Structure

```text
BeeLive/
|-- Frontend/
|   |-- public/
|   `-- src/
|       |-- components/
|       |-- context/
|       |-- data/
|       |-- pages/
|       |-- services/
|       `-- utils/
|
|-- backend/
|   |-- services/
|   |-- tests/
|   |-- app.py
|   |-- config.py
|   |-- requirements.txt
|   `-- .env.example
|
|-- firmware/
|   |-- esp32-s3/
|   |   |-- docs/
|   |   |-- include/
|   |   |-- src/
|   |   `-- platformio.ini
|   |
|   |-- esp32-cam/
|   |   |-- include/
|   |   |-- src/
|   |   `-- platformio.ini
|   |
|   `-- esp32_beelive/
|       `-- esp32_beelive.ino
|
|-- HARDWARE.md
|-- PREDICTIONS.md
|-- INSTALL_FIXES.md
|-- WEIGHT_BACKUP_README.md
`-- README.md
```

The esp32-s3 and esp32-cam directories contain the current PlatformIO firmware projects. The esp32_beelive directory contains an earlier Arduino sketch.

## ⚙️ Setup and Installation



### Prerequisites



- Python

- Node.js and npm

- Git

- Arduino IDE or PlatformIO

- MongoDB Atlas account

- ESP32 development board and required sensor hardware



### 1. Clone the Repository



```bash

git clone https://github.com/monishm25/BeeLive.git

cd BeeLive

```



### 2. Backend Setup



```bash

cd backend



python -m venv venv

```



Activate the virtual environment and install dependencies:



```bash

venv\\Scripts\\activate

pip install -r requirements.txt

```



Create your local environment configuration using the example:



```bash

copy .env.example .env

```



Configure the required environment variables, including database connection details and notification credentials, before starting the backend.



Start the Flask application using the instructions in the backend documentation.



### 3. Frontend Setup



Open a separate terminal:



```bash

cd Frontend

npm install

npm run dev

```



Open the local development URL displayed by Vite.



### 4. Hardware and Firmware Setup

BeeLive uses two separate PlatformIO firmware projects:

- ESP32-S3: Main controller for environmental sensing, weight measurement, edge processing and backend communication.
- ESP32-CAM: Separate camera module for browser-requested live video monitoring.

#### Requirements

- Visual Studio Code with PlatformIO IDE extension, or PlatformIO Core CLI.
- Compatible ESP32 development boards.
- USB data cables and required sensor hardware.
- Local Wi-Fi credentials.

#### Configure Wi-Fi credentials

Each firmware project includes a src/secrets.example.h template. Before building, create a private credentials file.

For ESP32-S3, from the repository root:

```cmd
cd firmware\esp32-s3
copy src\secrets.example.h src\secrets.h
notepad src\secrets.h
```

For ESP32-CAM, return to the repository root:

```cmd
cd ..\esp32-cam
copy src\secrets.example.h src\secrets.h
notepad src\secrets.h
```

Replace the placeholder SSID and password with your local Wi-Fi credentials. The private secrets.h files are excluded from Git. Never commit or publish them.

#### Build and upload ESP32-S3 firmware

Open firmware/esp32-s3 as a PlatformIO project:

```bash
pio run -e 4d_systems_esp32s3_gen4_r8n16
pio run -e 4d_systems_esp32s3_gen4_r8n16 -t upload
pio device monitor -e 4d_systems_esp32s3_gen4_r8n16
```

#### Build and upload ESP32-CAM firmware

Open firmware/esp32-cam as a separate PlatformIO project:

```bash
pio run -e esp32cam
pio run -e esp32cam -t upload
pio device monitor -e esp32cam
```

The ESP32-CAM uses the AI-Thinker ESP32-CAM board configuration. Its serial monitor configuration disables DTR and RTS.

Select the correct serial port if PlatformIO does not detect it automatically. Refer to HARDWARE.md and the firmware configuration files for hardware connections and project-specific settings.

---



## 📚 Additional Documentation



- [Hardware Integration](HARDWARE.md)

- [Prediction System](PREDICTIONS.md)

- [Backend Documentation](backend/README.md)

- [Frontend Integration](backend/FRONTEND_INTEGRATION.md)

- [Installation Fixes](INSTALL_FIXES.md)

- [Weight Monitoring Documentation](WEIGHT_BACKUP_README.md)



## 🚀 Future Enhancements



- Improve prediction accuracy using larger real-world hive datasets.

- Develop more advanced machine learning models for hive condition analysis.

- Extend monitoring to multiple beehives.

- Improve camera-based monitoring and visual analysis.

- Introduce additional environmental and colony activity parameters.

- Improve long-term analytics and historical reporting.

- Explore low-power operation and optimized field deployment.



## 🎯 Applications



- Remote beehive environmental monitoring.

- Smart and precision apiculture.

- Monitoring hive weight trends.

- Early identification of abnormal environmental conditions.

- Supporting data-driven beekeeping decisions.

- Research and experimentation in IoT-based agriculture.



---



## 👨‍💻 Project Information



**Project:** BeeLive – An IoT-Based Beehive Monitoring and Alerting System



**Domain:** Internet of Things (IoT), Embedded Systems, Smart Agriculture



**GitHub Repository:** [monishm25/BeeLive](https://github.com/monishm25/BeeLive)



---



*BeeLive aims to make beehive monitoring more accessible through connected hardware, intelligent data processing and remote visualization.*
