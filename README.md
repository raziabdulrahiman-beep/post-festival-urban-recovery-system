# 🌆 Post-Festival Urban Recovery System

**An IoT-based smart urban monitoring and recovery management system using ESP32, Flask, SQLite and an interactive web dashboard.**

## 📌 Project Overview

The Post-Festival Urban Recovery System is designed to help monitor urban areas after festivals and large public gatherings.

The system focuses on identifying waste accumulation, drainage conditions and environmental changes across multiple urban zones. It provides a centralized dashboard for monitoring sensor readings, reporting issues and managing cleanup activities.

## 🎯 Objectives

- Monitor waste accumulation in different urban zones.
- Track drainage and water-level conditions.
- Monitor temperature and humidity.
- Identify high-priority areas requiring cleanup.
- Allow citizens to report urban issues with GPS locations.
- Help administrators and staff manage recovery activities.

## ✨ Key Features

- Interactive urban monitoring dashboard.
- Five-zone monitoring system.
- Sensor data monitoring and historical graphs.
- SQLite database for sensor readings.
- GPS-based issue reporting.
- Public complaint submission and tracking.
- Admin dashboard for complaint management.
- Staff dashboard for assigned tasks.
- Cleanup priority classification.

## 🏙️ Monitoring Zones

| Zone ID | Location |
|---|---|
| Z1 | Market Street |
| Z2 | Temple Road |
| Z3 | Bus Stand |
| Z4 | River Drain |
| Z5 | Park Avenue |

## 🛠️ Technology Stack

**Hardware**
- ESP32 DevKit V1
- Ultrasonic sensor
- Water-level sensor
- DHT11 / DHT22 sensor

**Software**
- Python
- Flask
- SQLite
- HTML5
- CSS3
- JavaScript
- Leaflet.js
- OpenStreetMap
- Arduino IDE

## 🧮 Cleanup Priority Calculation

The system uses a weighted priority score:

`Score = 0.40W + 0.25D + 0.20B + 0.15H`

Where:

- W = Waste level
- D = Drainage condition
- B = Blockage level
- H = Hazard level

**Priority classification**

| Score | Priority |
|---|---|
| 70 and above | Critical |
| 40–69 | Moderate |
| Below 40 | Low |

## 🏗️ System Architecture

```text
ESP32 Sensors
      |
      | Wi-Fi
      v
Flask Backend
      |
      v
SQLite Database
      |
      v
Web Dashboard
      |
      v
Urban Monitoring
and Recovery Management
```

## ⚙️ Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/raziabdulrahiman-beep/post-festival-urban-recovery-system.git
```

### 2. Navigate to the project directory

```bash
cd post-festival-urban-recovery-system/urban_recovery_project_gps_location
```

### 3. Create a virtual environment

```bash
python -m venv .venv
```

### 4. Activate the environment (Windows)

```powershell
.venv\Scripts\Activate.ps1
```

### 5. Install dependencies

```bash
pip install -r requirements.txt
```

### 6. Run the Flask application

```bash
python app.py
```

### 7. Open in your browser

```text
http://127.0.0.1:5000
```

## 📊 Current Development Status

- Flask backend implemented.
- SQLite database integration implemented.
- Interactive dashboard implemented.
- Historical sensor data storage implemented.
- GPS-based complaint reporting implemented.
- Admin and staff portals implemented.
- ESP32 hardware integration awaiting final testing.

## 🚀 Future Enhancements

- Complete real-time ESP32 sensor integration.
- Automated cleanup alerts.
- Advanced data analytics.
- Improved urban recovery reporting.
- Expanded smart-city monitoring capabilities.

## 👨‍💻 Project Information

**Project:** Post-Festival Urban Recovery System

**Repository:** [GitHub Repository](https://github.com/raziabdulrahiman-beep/post-festival-urban-recovery-system)

**Developer:** Abdul Rahiman Razi

---

*Building smarter, cleaner and more sustainable urban environments through IoT and technology.*
