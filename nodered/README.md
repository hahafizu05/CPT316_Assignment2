# CPT316 Assignment 2 — Smart Farming (Member 1 Deliverables)

**Role:** Member 1 — Node-RED & Integration Lead (JavaScript + Event-Driven / Flow-Based Programming)  
**Scope:** Smart Farming Telemetry Gateway, Event-Driven Routing & HTTP/REST Integration Bridge  
**Integration:** Connects upstream/simulated farm sensor events over HTTP/REST (`JSON`) to Member 2's Python OOP backend (`FastAPI`, Port `8000`) and routes structured outputs to actuators, critical alerts, and Member 3's SQL/Dashboard layer.

---

## Folder Structure

```text
nodered/
├── flows.json    # Complete exported Node-RED flow ("Smart Farming Bridge" tab)
└── README.md     # Setup, import, testing, and Member 3 integration guide
```

---

## Prerequisites

1. **Node.js (v18+ LTS)** and **Node-RED** installed:
   ```bash
   npm install -g --unsafe-perm node-red
   ```
2. **Member 2's Python OOP Backend** running on Port `8000` (from the repository root):
   ```bash
   pip install -r backend/requirements.txt
   python -m backend.main --host 0.0.0.0 --port 8000
   ```
   Verify the backend is live at `http://127.0.0.1:8000/api/v1/health` (`"status": "UP"`).

---

## Quick Start: Running & Importing the Flow

1. **Start Node-RED** in a separate terminal:
   ```bash
   node-red
   ```
2. Open the Node-RED editor in your browser at `http://127.0.0.1:1880`.
3. Click the **Menu (`☰`)** in the top-right corner $\rightarrow$ **Import**.
4. Click **select a file to import**, choose `nodered/flows.json`, and click **Import**.
5. Click the red **Deploy** button in the top-right corner.
6. Open the **Debug sidebar (`🐞`)** on the right (ensure it is **not paused**).

---

## Flow Architecture (`Smart Farming Bridge`)

The flow implements a non-blocking **Event-Driven / Flow-Based** pipeline from left to right:

| Stage | Node Name & Type | Responsibility |
| :--- | :--- | :--- |
| **Health Check** | `Check Python Backend Health` (`inject`) $\rightarrow$ `GET /api/v1/health` (`http request`) | Verifies live connectivity and registered farm zones (`zone-a`, `zone-b`, `zone-c`) on Port `8000`. |
| **1. Sensor Ingestion** | 4 Scenario `inject` Nodes | Emits schema-compliant JSON sensor payloads (`soil_moisture_pct`, `ambient_temp_c`, `relative_humidity_pct`, `soil_ph`, `electrical_conductivity_ms`, `light_intensity_lux`). |
| **2. Pre-Processing (JS)** | `Prepare Telemetry (JS)` (`function`) | Attaches `Content-Type: application/json`, defaults `source` to `"node-red-gateway"`, and stamps an ISO-8601 UTC `timestamp`. |
| **3. HTTP/REST Bridge** | `POST Python OOP Engine` (`http request`) | Sends `POST http://127.0.0.1:8000/api/v1/telemetry/evaluate` and parses the JSON response from Member 2's `SmartFarmEngine`. |
| **4. Event-Driven Router (JS)** | `Route OOP Decision (JS)` (`function`, 3 outputs) | Validates HTTP `200 OK` and splits the response into 3 decoupled event tracks:<br>• **Output 1 (`farm/{zone_id}/actuators`):** `actuator_commands`<br>• **Output 2 (`farm/{zone_id}/alerts`):** `alerts` *(fires **only** when `overall_status === "CRITICAL_ACTION"`)*<br>• **Output 3 (`farm/{zone_id}/persistence`):** Flat `persistence_record` + `full_evaluation` for Member 3 |
| **5. Error Handling** | `Catch Bridge Errors` (`catch`) $\rightarrow$ `Bridge Error Log` (`debug`) | Captures HTTP timeouts, offline backend errors, or non-200 status codes without crashing the flow. |

---

## Demo & Verification Scenarios

Click each `inject` button in Node-RED and confirm the expected Debug output:

| Inject Trigger | Target Zone & Crop | Expected `overall_status` | Outputs Fired |
| :--- | :--- | :--- | :--- |
| **Check Python Backend Health** | System (`GET /api/v1/health`) | `"UP"` | `Backend Health Status` |
| **Zone A - Optimal Lettuce** | `zone-a` (`Butterhead Lettuce`) | `OPTIMAL` | Outputs 1 & 3 only *(Output 2 silent)* |
| **Zone B - Drought & Heatwave** | `zone-b` (`Cili Kulai`) | `CRITICAL_ACTION` | All 3 outputs (`IRRIGATE`, `MIST_COOLING_ON`, `DOSE_AB_NUTRIENTS`, `CHILI_BLOSSOM_END_ROT_LOCKOUT`) |
| **Zone C - Durian Waterlogging (81%)** | `zone-c` (`Musang King Durian`) | `CRITICAL_ACTION` | All 3 outputs (`VALVE_CLOSED`, `VENTILATE_DRY_ONLY`, `PHYTOPHTHORA_WATERLOGGING_RISK`) |
| **Zone B - Sensor Fault (-18.5%)** | `zone-b` (`Cili Kulai`) | `CRITICAL_ACTION` | All 3 outputs (`SENSOR_FAULT_SOIL_MOISTURE`; drip valve locked safely off) |

---

## Integration Notes for Member 3 (Database & Dashboard)

**Output 3** of `Route OOP Decision (JS)` is pre-wired to emit Member 2's flat `persistence_record` on `msg.payload` (with the complete response also available on `msg.full_evaluation`):

- **If using Node-RED Dashboard / SQLite nodes:** Wire directly from **Output 3** of `Route OOP Decision (JS)` into your SQLite insert node and Dashboard gauge/chart nodes.
- **If using a separate web/SQL backend:** Wire **Output 3** into an `http request` (`POST`) node pointing to your ingestion endpoint.

---

## Multi-Laptop Demo Note (LAN)

If Node-RED and Member 2's Python backend run on **different laptops** during the live presentation:
1. Connect both laptops to the same Wi-Fi/hotspot.
2. Start Member 2's backend with `--host 0.0.0.0 --port 8000`.
3. Update the URL in `GET /api/v1/health` and `POST Python OOP Engine` from `127.0.0.1` to Member 2's LAN IP address (e.g., `http://192.168.x.x:8000/...`) and click **Deploy**.