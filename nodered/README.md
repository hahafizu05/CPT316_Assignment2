# CPT316 Assignment 2 — Smart Farming Node-RED Gateway & Dashboard (Members 1 & 3)

**End-to-End 3-Tier Pipeline:**
`Tier 1: Java 17 Functional Edge Sensor (:8081)` $\rightarrow$ `Tier 2: Node-RED JS Event-Driven Gateway & Dashboard (:1880)` $\rightarrow$ `Tier 3: Python 3 FastAPI OOP Engine (:8000)`

---

## Running All 3 Tiers

1. **Terminal 1 — Java 17 Functional Edge Sensor (`Port 8081`):**
   ```powershell
   powershell -ExecutionPolicy Bypass -File java_edge/run_java.ps1
   ```
2. **Terminal 2 — Python 3 OOP Core Backend (`Port 8000`):**
   ```powershell
   C:\Users\HP\AppData\Local\Python\bin\python.exe -m backend.main --host 0.0.0.0 --port 8000
   ```
3. **Terminal 3 — Node-RED & Live Dashboard (`Port 1880`):**
   ```powershell
   .\node_modules\.bin\node-red -u . nodered/flows_dashboard.json
   ```

Open **`http://127.0.0.1:1880/dashboard/farm`** (Live Dashboard) and **`http://127.0.0.1:1880`** (Flow Editor).

---

## Flow Stages (`Smart Farming Bridge`)

| Stage | Node Name & Type | Responsibility |
| :--- | :--- | :--- |
| **Health Checks** | `Check Python Backend Health` (`:8000`) & `Check Java 17 Edge Sensor Health` (`:8081`) | Verifies live HTTP connectivity to both external platforms. |
| **1. Trigger Acquisition** | Dashboard **Step 1 Triggers** (`Zone`, `Auto demo`, `Normal`, `Heatwave`, `Overwatering`, `Acidic soil`, `Sensor fault`) & 4 Editor `inject` nodes | Requests a fresh 6-channel hardware sensor acquisition cycle for the target zone and scenario. |
| **2. Java 17 Edge DSP (`:8081`)** | `1. POST Java 17 Edge Sensor (:8081)` (`/api/v1/edge/acquire`) $\rightarrow$ `2. Unpack Java Signal & DSP Trace (JS)` | Java synthesizes 7-sample noisy bursts with relay EMI spikes, filters them via `DoubleStream.sorted().skip(1).limit(5).average()`, renders the raw-vs-clean DSP table on the Dashboard, and forwards `telemetry_request` downstream. |
| **3. Python OOP Evaluation (`:8000`)** | `Prepare Telemetry (JS)` $\rightarrow$ `POST Python OOP Engine` (`/api/v1/telemetry/evaluate`) | Python updates encapsulated `Sensor` objects, calculates Tetens VPD, runs polymorphic `CropProfile` & `Actuator` strategies, and returns `TelemetryEvaluationResponse`. |
| **4. Event-Driven Router & UI** | `Route OOP Decision (JS)` $\rightarrow$ Actuators, Critical Alerts & `Dashboard Data (JS)` | Fans out actuator commands, conditional critical alerts, and updates all 15 upstairs zone gauges, charts, and alert logs. |
