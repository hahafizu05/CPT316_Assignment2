# CPT316 Assignment 2 — Java 17 Functional IoT Edge Sensor & DSP Filter (Tier 1)

**Role:** Member 3 — Upstream Edge Sensor Simulation & Functional Signal Processing Lead (**Java 17 + Functional Programming**)  
**Position in Pipeline:** **Tier 1 (Start of Pipeline)**  
`Java 17 Edge Sensor (:8081)` $\rightarrow$ `Node-RED JS Gateway & Dashboard (:1880)` $\rightarrow$ `Python 3 OOP Agronomic Engine (:8000)`

---

## What Essential Job Does Java 17 Perform?

Real agricultural IoT probes suffer from **electromagnetic interference (EMI) spikes** whenever nearby solenoid valves or pumps switch on/off. Instead of feeding raw corrupted sensor numbers directly into agronomic control logic:
1. **7-Sample Multi-Channel Burst Acquisition:** Simulates raw 7-sample hardware bursts across all 6 farm channels (`soil_moisture_pct`, `ambient_temp_c`, `relative_humidity_pct`, `soil_ph`, `electrical_conductivity_ms`, `light_intensity_lux`), injecting realistic thermal ADC jitter and relay EMI spikes.
2. **Pure Functional `DoubleStream` Trimmed-Mean Filtering:** Uses immutable Java 17 `record`s and side-effect-free `DoubleStream.of(burst).sorted().skip(1).limit(5).average()` pipelines to reject impulse noise spikes before serializing a clean `TelemetryEvaluateRequest` JSON payload for Node-RED and Python.
3. **Hardware Wire-Fault Sentinel Passthrough:** On `sensor_fault`, emits `-18.50%` moisture so Python's downstream OOP `SoilMoistureSensor` encapsulation and actuator safety interlock engage end-to-end.

---

## Quick Start Commands

```powershell
# 1. Compile & run automated Java 17 DSP & HTTP unit tests
powershell -ExecutionPolicy Bypass -File java_edge/run_java.ps1 -TestOnly

# 2. Start the live Java 17 Edge Sensor Server on Port 8081
powershell -ExecutionPolicy Bypass -File java_edge/run_java.ps1
```
