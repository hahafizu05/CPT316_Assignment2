# Smart Farming Cross-Platform JSON Interface Contract & Team Integration Guide

**Course:** CPT316 Programming Language Implementation and Paradigms (Assignment 2)  
**Pipeline:** `Java 17 Functional Edge Sensor (:8081)` $\rightarrow$ `JavaScript on Node-RED Event-Driven Gateway (:1880)` $\rightarrow$ `Python 3 FastAPI OOP Engine (:8000)`

Formal Draft 2020-12 JSON Schemas generated directly from the backend Pydantic v2 models:
- Inbound Request Schema (emitted by Java 17 $\rightarrow$ routed by Node-RED $\rightarrow$ consumed by Python): [`telemetry_request.schema.json`](./telemetry_request.schema.json)
- Outbound Response Schema (emitted by Python $\rightarrow$ routed by Node-RED to Actuators, Alerts & Dashboard): [`evaluation_response.schema.json`](./evaluation_response.schema.json)

---

## 1. Tier 1 REST Contract — Java 17 Functional Edge Sensor (`Port 8081`)

| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `GET` | `/api/v1/edge/health` | JVM heartbeat, Java version, Functional `DoubleStream` paradigm metadata, frames acquired |
| `POST` | `/api/v1/edge/acquire` | Simulates 7-sample noisy hardware bursts across 6 channels, filters relay EMI spikes via `DoubleStream`, and returns `{ telemetry_request, dsp_traces }` |

### Request to `POST /api/v1/edge/acquire`
```json
{
  "zone_id": "zone-b",
  "scenario": "drought_heatwave"
}
```

### Response from `POST /api/v1/edge/acquire`
```json
{
  "service": "java17-functional-edge-sensor",
  "paradigm": "Functional Programming (Java 17 Records + DoubleStream DSP)",
  "sequence_id": 1,
  "zone_id": "zone-b",
  "scenario": "drought_heatwave",
  "window_size": 7,
  "telemetry_request": {
    "zone_id": "zone-b",
    "source": "java17-functional-edge:drought_heatwave",
    "timestamp": "2026-12-27T17:10:00Z",
    "readings": {
      "soil_moisture_pct": 38.50,
      "ambient_temp_c": 34.40,
      "relative_humidity_pct": 47.50,
      "soil_ph": 5.50,
      "electrical_conductivity_ms": 1.65,
      "light_intensity_lux": 55000.0
    }
  },
  "dsp_traces": [
    {
      "channel": "Soil Moisture",
      "unit": "%",
      "raw_burst": "[38.21, 38.64, 80.50, 38.49, 38.55, 38.31, 38.70]",
      "unfiltered_corrupted_mean": 44.49,
      "filtered_clean_value": 38.50,
      "emi_error_rejected": 5.99,
      "wire_fault": false
    }
  ]
}
```

---

## 2. Tier 3 REST Contract — Python 3 OOP Core Agronomic Engine (`Port 8000`)

| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `GET` | `/api/v1/health` | Service heartbeat, OOP paradigm metadata, registered zone IDs |
| `GET` | `/api/v1/zones` | Snapshot of all 3 Smart Farm zones & optimal crop thresholds |
| `POST` | `/api/v1/telemetry/evaluate` | **Primary Bridge:** Consumes `telemetry_request` produced by Java 17 and returns polymorphic `CropProfile` & `Actuator` decisions |
| `PUT` | `/api/v1/zones/{zone_id}/crop` | Dynamically swaps a zone's polymorphic `CropProfile` at runtime |
| `POST` | `/api/v1/zones/{zone_id}/reset` | Resets sensor sliding history & cumulative water totals |
