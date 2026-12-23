# Smart Farming JSON Interface Contract & Team Integration Guide

**Course:** CPT316 Programming Language Implementation and Paradigms (Assignment 2)  
**Author:** Member 2 (Core Backend / Second Platform Lead — Python + OOP)  
**Target Consumers:**
- **Member 1 (Node-RED & Integration Lead — JavaScript):** HTTP/REST bridge, event-driven routing, actuator command dispatching.
- **Member 3 (Data Layer, Third Language & Dashboard Lead):** SQL database persistence (`persistence_record`), C++ sensor simulator input formatting, and real-time UI bindings.
- **Member 4 (QA, Testing & Coordination Lead):** Edge-case validation, deterministic zone reset, and automated endpoint verification.

Formal Draft 2020-12 JSON Schemas generated directly from the backend Pydantic models are included alongside this document:
- Inbound Request Schema: [`telemetry_request.schema.json`](./telemetry_request.schema.json)
- Outbound Response Schema: [`evaluation_response.schema.json`](./evaluation_response.schema.json)

---

## 1. Running the Python Second Platform

From the repository root (`cpt/`):

```powershell
# Start the HTTP/REST server (bind 0.0.0.0 if Node-RED runs on another laptop on the same Wi-Fi)
python -m backend.main --host 0.0.0.0 --port 8000
```

- **Base URL (Same Machine):** `http://127.0.0.1:8000`
- **Interactive Swagger UI:** `http://127.0.0.1:8000/docs`

---

## 2. REST Endpoint Summary

| Method | Endpoint | Purpose | Primary Consumer |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/health` | Service heartbeat, paradigm metadata, registered zone IDs | Member 1 (Node-RED status check) |
| `GET` | `/api/v1/zones` | Snapshot of all 3 Smart Farm zones & optimal crop thresholds | Member 3 (Dashboard init) |
| `GET` | `/api/v1/zones/{zone_id}` | Single zone OOP state (`zone-a`, `zone-b`, `zone-c`) | Member 3 (Zone detail panel) |
| `POST` | `/api/v1/telemetry/evaluate` | **Primary Bridge:** Ingests sensor readings & returns OOP decisions | Member 1 (Node-RED flow) |
| `POST` | `/api/v1/simulation/tick` | Generates scenario telemetry & evaluates via the same OOP pipeline | Member 1 & 2 (Live Demo inject) |
| `PUT` | `/api/v1/zones/{zone_id}/crop` | Dynamically swaps a zone's polymorphic `CropProfile` at runtime | Member 2 & 3 (Live Demo / UI) |
| `POST` | `/api/v1/zones/{zone_id}/reset` | Resets sensor sliding history & water totals to clean baseline | Member 4 (Repeatable QA tests) |

### Pre-Configured Farm Zones

| `zone_id` | Zone Name | Default Polymorphic `CropProfile` (`crop_key`) | Area ($\text{m}^2$) | Key Agronomic Trait |
| :--- | :--- | :--- | :--- | :--- |
| `zone-a` | Zone A - Hydroponic Greenhouse | `LeafyGreenCrop` (`leafy_lettuce`) | `120.0` | Shallow roots; high VPD/heat triggers pulse irrigation + mist cooling to prevent tip-burn/bolting |
| `zone-b` | Zone B - Lowland Chili Fertigation Plot | `ChiliFertigationCrop` (`chili_fertigation`) | `250.0` | Controlled deficit fruiting strategy; high EC need (`2.0–3.2 mS/cm`); detects Blossom-End Rot lockout |
| `zone-c` | Zone C - Musang King Durian Nursery | `DurianSaplingCrop` (`durian_sapling`) | `180.0` | Strict waterlogging lockout (`> 74%` moisture) to prevent *Phytophthora* root rot |

---

## 3. Exact JSON Payloads

### 3.1 Inbound Request: `POST /api/v1/telemetry/evaluate`

**Headers:** `Content-Type: application/json`

```json
{
  "zone_id": "zone-b",
  "source": "node-red-gateway",
  "timestamp": "2026-12-23T14:30:00Z",
  "readings": {
    "soil_moisture_pct": 38.5,
    "ambient_temp_c": 34.2,
    "relative_humidity_pct": 48.0,
    "soil_ph": 5.5,
    "electrical_conductivity_ms": 1.65,
    "light_intensity_lux": 54000.0
  }
}
```

> **Notes for Member 1 & Member 3:**
> - `timestamp` is optional (ISO-8601 string); if omitted or `null`, the Python backend stamps current UTC time automatically.
> - Physical sensor boundaries enforced by OOP `Sensor` encapsulation:
>   - `soil_moisture_pct`: `0.0` to `100.0`
>   - `ambient_temp_c`: `-10.0` to `65.0`
>   - `relative_humidity_pct`: `0.0` to `100.0`
>   - `soil_ph`: `0.0` to `14.0`
>   - `electrical_conductivity_ms`: `0.0` to `15.0`
>   - `light_intensity_lux`: `0.0` to `150000.0`
> - If an out-of-range hardware value (e.g., `soil_moisture_pct: -18.5`) is sent, the backend **does not crash**: it isolates the faulty sensor (`status: "FAULT"`), preserves the last valid reading, blocks unsafe blind watering, and emits a `CRITICAL` `SENSOR_FAULT_*` alert in `alerts[]`.

---

### 3.2 Alternative Inbound Request for Live Demo: `POST /api/v1/simulation/tick`

Allows Node-RED `inject` buttons to trigger realistic farm scenarios without typing raw numbers during the presentation:

```json
{
  "zone_id": "zone-b",
  "scenario": "drought_heatwave"
}
```

Supported `scenario` values:
- `"normal"` — Optimal diurnal conditions (`overall_status: "OPTIMAL"`)
- `"drought_heatwave"` — Low moisture, high temp & VPD; triggers drip irrigation + mist cooling
- `"overwatering"` — Saturated soil (`>82%`); triggers waterlogging lockout & drainage alert
- `"nutrient_acidic_drift"` — Acidic pH + low EC; triggers `FERTIGATION_DOSER` pump
- `"sensor_fault"` — Injects `-18.5%` probe fault; demonstrates OOP encapsulation & safety interlock

*(Returns the exact same `TelemetryEvaluationResponse` JSON structure shown below!)*

---

### 3.3 Outbound Response (`200 OK` from `/telemetry/evaluate` & `/simulation/tick`)

```json
{
  "zone_id": "zone-b",
  "zone_name": "Zone B - Lowland Chili Fertigation Plot",
  "crop_profile": "Cili Kulai (Fertigation Chili)",
  "growth_stage": "fruiting",
  "source": "node-red-gateway",
  "evaluated_at": "2026-12-23T14:30:00Z",
  "overall_status": "CRITICAL_ACTION",
  "agronomic_metrics": {
    "vapor_pressure_deficit_kpa": 2.793,
    "moisture_trend_delta_pct": -18.0,
    "crop_health_index": 37.9,
    "evapotranspiration_stress_level": "EXTREME"
  },
  "actuator_commands": [
    {
      "actuator_id": "zone-b-drip-valve",
      "actuator_type": "DRIP_IRRIGATION",
      "action": "IRRIGATE",
      "is_active": true,
      "duty_cycle_pct": 75.0,
      "duration_seconds": 260,
      "estimated_resource_amount": 146.25,
      "resource_unit": "L",
      "reason": "Scheduled drip fertigation cycle for fruiting chili (moisture=38.5%, trend=-18.0%)."
    },
    {
      "actuator_id": "zone-b-mist-cooler",
      "actuator_type": "MICRO_MIST_COOLER",
      "action": "MIST_COOLING_ON",
      "is_active": true,
      "duty_cycle_pct": 90.0,
      "duration_seconds": 120,
      "estimated_resource_amount": 7.0,
      "resource_unit": "L",
      "reason": "Active canopy VPD/heat moderation (temp=34.2 C, VPD=2.79 kPa > 1.35 kPa)."
    },
    {
      "actuator_id": "zone-b-nutrient-doser",
      "actuator_type": "FERTIGATION_DOSER",
      "action": "DOSE_AB_NUTRIENTS",
      "is_active": true,
      "duty_cycle_pct": 52.2,
      "duration_seconds": 45,
      "estimated_resource_amount": 39.4,
      "resource_unit": "mL",
      "reason": "Soil EC (1.65 mS/cm) below crop target 2.00 mS/cm."
    }
  ],
  "alerts": [
    {
      "code": "CHILI_BLOSSOM_END_ROT_LOCKOUT",
      "severity": "CRITICAL",
      "category": "NUTRIENT",
      "message": "Low moisture (38.5%) combined with pH=5.50/EC=1.65 inhibits calcium transport, causing Chili Blossom-End Rot.",
      "recommended_action": "Flush drip lines with clean water and apply Cal-Mag buffer."
    },
    {
      "code": "FLOWER_ABORTION_HEAT_STRESS",
      "severity": "WARNING",
      "category": "CLIMATE",
      "message": "Extreme canopy heat (34.2 C, VPD 2.79 kPa) risks chili blossom drop.",
      "recommended_action": "Run evaporative misting bursts to lower canopy VPD."
    },
    {
      "code": "IRRIGATION_CYCLE_TRIGGERED",
      "severity": "INFO",
      "category": "IRRIGATION",
      "message": "Scheduled drip fertigation cycle for fruiting chili (moisture=38.5%, trend=-18.0%).",
      "recommended_action": "Node-RED: open drip solenoid for 260s at 75% duty cycle."
    }
  ],
  "sensor_snapshots": {
    "soil_moisture": {
      "sensor_id": "zone-b-moisture",
      "sensor_type": "SOIL_MOISTURE",
      "unit": "%",
      "current_value": 38.5,
      "trend_delta": -18.0,
      "status": "OK",
      "secondary_metrics": {
        "depletion_rate_pct": 18.0
      }
    },
    "temp_humidity": {
      "sensor_id": "zone-b-climate",
      "sensor_type": "TEMP_HUMIDITY",
      "unit": "C",
      "current_value": 34.2,
      "trend_delta": 7.2,
      "status": "OK",
      "secondary_metrics": {
        "relative_humidity_pct": 48.0,
        "vpd_kpa": 2.793
      }
    },
    "soil_ph_ec": {
      "sensor_id": "zone-b-ph-ec",
      "sensor_type": "SOIL_PH_EC",
      "unit": "pH",
      "current_value": 5.5,
      "trend_delta": -0.9,
      "status": "OK",
      "secondary_metrics": {
        "electrical_conductivity_ms": 1.65
      }
    },
    "light_intensity": {
      "sensor_id": "zone-b-light",
      "sensor_type": "LIGHT_LUX",
      "unit": "lx",
      "current_value": 54000.0,
      "trend_delta": 28000.0,
      "status": "OK",
      "secondary_metrics": {
        "estimated_par_umol": 999.0
      }
    }
  },
  "persistence_record": {
    "zone_id": "zone-b",
    "crop_name": "Cili Kulai (Fertigation Chili)",
    "recorded_at": "2026-12-23T14:30:00Z",
    "soil_moisture_pct": 38.5,
    "ambient_temp_c": 34.2,
    "relative_humidity_pct": 48.0,
    "vpd_kpa": 2.793,
    "soil_ph": 5.5,
    "ec_ms": 1.65,
    "light_lux": 54000.0,
    "crop_health_index": 37.9,
    "irrigation_active": true,
    "water_dispensed_liters": 153.25,
    "overall_status": "CRITICAL_ACTION",
    "alert_count": 3
  }
}
```

---

## 4. Quick Integration Recipes

### 4.1 For Member 1 (Node-RED JavaScript Flows)

1. **`http request` Node Configuration:**
   - **Method:** `POST`
   - **URL:** `http://127.0.0.1:8000/api/v1/telemetry/evaluate` *(or `/api/v1/simulation/tick` for scenario inject buttons)*
   - **Return:** `a parsed JSON object`
2. **Downstream `function` Node (Splitting Outputs for Actuators, Alerts, and Member 3's DB/UI):**
   ```javascript
   // Node-RED Function Node (3 outputs: [Actuators, Critical Alerts, Persistence/UI])
   const res = msg.payload;

   const actuatorMsg = {
       topic: `farm/${res.zone_id}/actuators`,
       payload: res.actuator_commands
   };

   const alertMsg = res.overall_status === "CRITICAL_ACTION"
       ? { topic: `farm/${res.zone_id}/alerts`, payload: res.alerts }
       : null;

   const dbAndUiMsg = {
       topic: `farm/${res.zone_id}/persistence`,
       payload: res.persistence_record,
       full_evaluation: res
   };

   return [actuatorMsg, alertMsg, dbAndUiMsg];
   ```

### 4.2 For Member 3 (SQL Database Schema & Dashboard Gauges)

The `persistence_record` object in every response is pre-flattened so Member 3 can insert it directly into SQLite / MySQL / PostgreSQL without nested JSON parsing:

```sql
CREATE TABLE IF NOT EXISTS farm_telemetry_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    zone_id VARCHAR(32) NOT NULL,
    crop_name VARCHAR(64) NOT NULL,
    recorded_at TIMESTAMP NOT NULL,
    soil_moisture_pct REAL NOT NULL,
    ambient_temp_c REAL NOT NULL,
    relative_humidity_pct REAL NOT NULL,
    vpd_kpa REAL NOT NULL,
    soil_ph REAL NOT NULL,
    ec_ms REAL NOT NULL,
    light_lux REAL NOT NULL,
    crop_health_index REAL NOT NULL,
    irrigation_active BOOLEAN NOT NULL,
    water_dispensed_liters REAL NOT NULL,
    overall_status VARCHAR(24) NOT NULL,
    alert_count INTEGER NOT NULL
);
```
