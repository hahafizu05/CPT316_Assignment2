# CPT316 Assignment 2 — Smart Farming Node-RED Gateway & Dashboard (Members 1 & 3)

**Roles:**
- **Member 1:** Node-RED & Integration Lead (**JavaScript + Event-Driven / Flow-Based Programming**)
- **Member 3:** Third Platform & Dashboard UI Lead (**Java 17 Functional Stream Analytics** + **FlowFuse Dashboard 2.0**)

**Integration:** Connects live Dashboard demo controls and simulated farm sensor events over HTTP/REST (`JSON`) to Member 2's **Python OOP Backend** (`FastAPI`, Port `8000`), fans out actuator commands and critical alerts, updates real-time Dashboard gauges/charts, and streams evaluated telemetry records to Member 3's **Java 17 Functional Stream Analytics Microservice** (`Port 8081`) to render rolling per-zone & farm-wide KPIs.

---

## Quick Start: Running All 3 Platforms

1. **Terminal 1 — Python 3 OOP Core Backend (`Port 8000`):**
   ```powershell
   python -m backend.main --host 0.0.0.0 --port 8000
   ```
2. **Terminal 2 — Java 17 Functional Stream Analytics (`Port 8081`):**
   ```powershell
   powershell -ExecutionPolicy Bypass -File java_analytics/run_java.ps1
   ```
3. **Terminal 3 — Node-RED & Live Dashboard (`Port 1880`):**
   ```powershell
   .\node_modules\.bin\node-red -u . nodered/flows.json
   ```

Open in your browser:
- **Live Smart Farm Monitor Dashboard:** `http://127.0.0.1:1880/dashboard/farm`
- **Node-RED Flow Editor:** `http://127.0.0.1:1880`

---

## Flow Architecture (`Smart Farming Bridge`)

| Stage | Node Name & Type | Responsibility |
| :--- | :--- | :--- |
| **Health Checks** | `Check Python Backend Health` & `Check Java 17 Analytics Health` | Verifies live HTTP connectivity to Python (`Port 8000`) and Java 17 (`Port 8081`). |
| **1. Event Ingestion** | 4 Node-RED Scenario `inject` Nodes + Dashboard **Demo Controls** (`Zone`, `Auto demo`, `Normal`, `Heatwave`, `Overwatering`, `Acidic soil`, `Sensor fault`) | Emits environmental sensor payloads or scenario simulation ticks. |
| **2. Python OOP Bridge** | `POST Python OOP Engine` (`/telemetry/evaluate`) & `POST Simulator Tick` (`/simulation/tick`) | Evaluates readings through Member 2's polymorphic `SmartFarmEngine`. |
| **3. Event-Driven Router (JS)** | `Route OOP Decision (JS)` (`function`, 3 outputs) | Splits the OOP evaluation into 3 decoupled event streams:<br>• **Output 1 (`farm/{zone_id}/actuators`):** `actuator_commands`<br>• **Output 2 (`farm/{zone_id}/alerts`):** `alerts` *(fires **only** on `CRITICAL_ACTION`)*<br>• **Output 3 (`farm/{zone_id}/summary`):** Feeds `Dashboard Data (JS)` **and** `POST Java 17 Stream Analytics` |
| **4. Java 17 Functional Analytics Bridge** | `POST Java 17 Stream Analytics` (`POST http://127.0.0.1:8081/api/v1/analytics/ingest`) + `Reset Analytics Window` (`POST /reset`) | Aggregates rolling per-zone averages, water budgets, and stability scores via Java 17 `record`s + `Stream` pipelines and updates the live Dashboard KPI panel. |
| **5. Error Handling** | `Catch Bridge Errors` (`catch`) $\rightarrow$ `Bridge Error Log` (`debug`) | Captures HTTP timeouts or offline service errors gracefully without crashing the flow. |
