# Smart Farming Cross-Platform JSON Interface Contract & Team Integration Guide

**Course:** CPT316 Programming Language Implementation and Paradigms (Assignment 2)  
**Architecture:** 3 Languages & 3 Paradigms (JavaScript on Node-RED Event-Driven $\leftrightarrow$ Python 3 FastAPI OOP $\leftrightarrow$ Java 17 Functional Stream Analytics)  
**Team Integration Roles:**
- **Member 1 (Node-RED & Integration Lead — JavaScript / Event-Driven & Flow-Based):** HTTP/REST bridge, asynchronous event routing, and actuator/alert/analytics stream fan-out.
- **Member 2 (Core Backend / Second Platform Lead — Python 3 / Object-Oriented):** Stateful `FarmZone` OOP domain model, polymorphic Malaysian `CropProfile` evaluations, Tetens VPD microclimate physics, and FastAPI/Pydantic v2 REST service (`Port 8000`).
- **Member 3 (Third Platform & Dashboard UI Lead — Java 17 / Functional Stream Programming + FlowFuse Dashboard 2.0):** Immutable Java 17 `record`s + `java.util.stream.Stream` rolling farm analytics microservice (`Port 8081`) and interactive live Dashboard UI (`Port 1880`).
- **Member 4 (QA, Testing & Coordination Lead):** Cross-language contract validation (`Python <-> Node-RED <-> Java 17`), hardware fault-injection testing, deterministic resets, and end-to-end verification.

Formal Draft 2020-12 JSON Schemas generated directly from the backend Pydantic v2 models are included alongside this document:
- Inbound Request Schema: [`telemetry_request.schema.json`](./telemetry_request.schema.json)
- Outbound Response Schema: [`evaluation_response.schema.json`](./evaluation_response.schema.json)

---

## 1. Running All 3 Platforms

From the repository root (`CPT316_Assignment2`):

```powershell
# Terminal 1 — Python 3 OOP Core Backend (Port 8000)
python -m backend.main --host 0.0.0.0 --port 8000

# Terminal 2 — Java 17 Functional Stream Analytics Microservice (Port 8081)
powershell -ExecutionPolicy Bypass -File java_analytics/run_java.ps1

# Terminal 3 — Node-RED Event-Driven Gateway & Live Dashboard (Port 1880)
.\node_modules\.bin\node-red -u . nodered/flows.json
```

- **Python OOP Swagger UI:** `http://127.0.0.1:8000/docs`
- **Java 17 Functional Analytics Health:** `http://127.0.0.1:8081/api/v1/analytics/health`
- **Node-RED Flow Editor:** `http://127.0.0.1:1880`
- **Live Smart Farm Monitor Dashboard:** `http://127.0.0.1:1880/dashboard/farm`

---

## 2. REST Endpoint Summary

### Platform 2: Python 3 OOP Core Backend (`Port 8000`)

| Method | Endpoint | Purpose | Primary Consumer |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/health` | Service heartbeat, paradigm metadata, registered zone IDs | Member 1 (Node-RED status check) |
| `GET` | `/api/v1/zones` | Snapshot of all 3 Smart Farm zones & optimal crop thresholds | Member 3 (Dashboard inspection) |
| `GET` | `/api/v1/zones/{zone_id}` | Single zone OOP state (`zone-a`, `zone-b`, `zone-c`) | Member 3 & 4 (Zone detail check) |
| `POST` | `/api/v1/telemetry/evaluate` | **Primary Bridge:** Ingests sensor readings & returns OOP decisions | Member 1 (Node-RED flow) |
| `POST` | `/api/v1/simulation/tick` | Generates scenario telemetry & evaluates via the same OOP pipeline | Member 1 & 3 (Dashboard Demo controls) |
| `PUT` | `/api/v1/zones/{zone_id}/crop` | Dynamically swaps a zone's polymorphic `CropProfile` at runtime | Member 2 (Runtime polymorphism) |
| `POST` | `/api/v1/zones/{zone_id}/reset` | Resets sensor sliding history & water totals to clean baseline | Member 4 (Repeatable QA tests) |

### Platform 3: Java 17 Functional Stream Analytics Microservice (`Port 8081`)

| Method | Endpoint | Purpose | Primary Consumer |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/analytics/health` | JVM heartbeat, Java version, Functional Stream paradigm metadata | Member 1 (Node-RED status check) |
| `POST` | `/api/v1/analytics/ingest` | Appends immutable `TelemetryRecord` & returns functional `Stream` KPIs | Member 1 & 3 (Node-RED Output 3 $\rightarrow$ UI) |
| `GET` | `/api/v1/analytics/summary` | Queries rolling per-zone & farm-wide KPIs (`?zone_id=zone-b` optional) | Member 3 & 4 (Analytics verification) |
| `POST` | `/api/v1/analytics/reset` | Resets sliding window to an empty immutable list | Member 3 & 4 (Dashboard Reset button) |

### Pre-Configured Farm Zones

| `zone_id` | Zone Name | Default Polymorphic `CropProfile` (`crop_key`) | Area ($\text{m}^2$) | Key Agronomic Trait |
| :--- | :--- | :--- | :--- | :--- |
| `zone-a` | Zone A - Hydroponic Greenhouse | `LeafyGreenCrop` (`leafy_lettuce`) | `120.0` | Shallow roots; high VPD/heat triggers pulse irrigation + mist cooling to prevent tip-burn/bolting |
| `zone-b` | Zone B - Lowland Chili Fertigation Plot | `ChiliFertigationCrop` (`chili_fertigation`) | `250.0` | Controlled deficit fruiting strategy; high EC need (`2.0–3.2 mS/cm`); detects Blossom-End Rot lockout |
| `zone-c` | Zone C - Musang King Durian Nursery | `DurianSaplingCrop` (`durian_sapling`) | `180.0` | Strict waterlogging lockout (`> 74%` moisture) to prevent *Phytophthora* root rot |

---

## 3. Exact JSON Payloads

### 3.1 Inbound Request to Python (`POST /api/v1/telemetry/evaluate`)

```json
{
  "zone_id": "zone-b",
  "source": "node-red-gateway",
  "timestamp": "2026-12-27T15:30:00Z",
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

### 3.2 Outbound `persistence_record` Forwarded from Node-RED Output 3 to Java 17 (`POST /api/v1/analytics/ingest`)

```json
{
  "zone_id": "zone-b",
  "crop_name": "Cili Kulai (Fertigation Chili)",
  "recorded_at": "2026-12-27T15:30:00Z",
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
```

### 3.3 Outbound Response from Java 17 Functional Stream Service (`200 OK`)

```json
{
  "service": "java17-functional-stream-analytics",
  "paradigm": "Functional Programming (Java 17 Records + Stream API)",
  "total_events_processed": 1,
  "active_zones_count": 1,
  "farm_avg_health_index": 37.9,
  "farm_total_water_liters": 153.25,
  "farm_total_critical_events": 1,
  "zone_summaries": [
    {
      "zone_id": "zone-b",
      "crop_name": "Cili Kulai (Fertigation Chili)",
      "total_readings": 1,
      "avg_health_index": 37.9,
      "avg_moisture_pct": 38.5,
      "avg_temp_c": 34.2,
      "avg_vpd_kpa": 2.793,
      "total_water_liters": 153.25,
      "irrigation_cycles": 1,
      "critical_events": 1,
      "stability_score_pct": 0.0,
      "latest_status": "CRITICAL_ACTION"
    }
  ]
}
```
