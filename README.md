# CPT316 Assignment 2 — Smart Farming Multi-Language & Multi-Paradigm System

**Course:** CPT316 — Programming Language Implementation and Paradigms (Semester 1 2026/2027)  
**Project Scope:** `#2 Smart Farming` (Malaysian Precision Agriculture: Butterhead Lettuce, Cili Kulai & Musang King Durian)

---

## End-to-End 3-Language & 3-Paradigm Pipeline

```text
[Tier 1: Java 17 (:8081)]              [Tier 2: Node-RED JS (:1880)]            [Tier 3: Python 3 (:8000)]
Functional Edge Sensor & DSP    --->   Event-Driven Gateway & Dashboard  --->   OOP Agronomic Decision Engine
(7-sample noisy bursts +               (Routes clean telemetry, fans out        (Encapsulated Sensors, Tetens VPD,
 DoubleStream EMI spike filter)         actuators/alerts & renders UI)           Polymorphic Crops & Actuators)
```

| Architectural Tier | Programming Language | Runtime / Implementation | Programming Paradigm | Essential Responsibility |
| :--- | :--- | :--- | :--- | :--- |
| **Tier 1: Edge Sensor & Signal Filter** | **Java 17** | HotSpot JVM + JDK `HttpServer` (`Port 8081`, zero external JARs) | **Functional Programming** (immutable `record`s + `DoubleStream` trimmed-mean DSP) | Simulates 7-sample raw hardware bursts with relay EMI spikes and filters out noise before data enters the farm bus |
| **Tier 2: IoT Gateway & Live UI** | **JavaScript** *(Compulsory)* | **Node-RED** (Node.js V8 + FlowFuse Dashboard 2.0, `Port 1880`) | **Event-Driven / Flow-Based Programming** | Orchestrates asynchronous HTTP handoffs, conditional critical-alert routing, and real-time multi-zone UI rendering |
| **Tier 3: Core Agronomic Engine** | **Python 3** | CPython + `FastAPI` & `Pydantic v2` (`Port 8000`) | **Object-Oriented Programming (OOP)** (`ABC` abstraction, encapsulation, inheritance, runtime polymorphism) | Maintains stateful `FarmZone` histories, computes Tetens VPD physics, enforces fault interlocks, and issues polymorphic crop/actuator commands |

---

## Repository Structure

```text
CPT316_Assignment2/
├── java_edge/                                      # Tier 1: Java 17 Functional Edge Sensor & DSP Filter
│   ├── src/farm/edge/EdgeSignalFilterEngine.java   # Immutable records & DoubleStream trimmed-mean filter
│   ├── src/farm/edge/EdgeSensorServer.java         # Zero-dependency JDK 17 HttpServer (Port 8081)
│   ├── src/farm/edge/EdgeSensorTest.java           # Automated Java 17 DSP & HTTP unit tests (5 tests)
│   ├── run_java.ps1                                # One-command build, test & run helper
│   └── README.md                                   # Tier 1 edge signal processing guide
├── nodered/                                        # Tier 2: Compulsory JavaScript on Node-RED + Dashboard
│   ├── flows.json                                  # Complete 3-tier flow (Java :8081 -> Node-RED -> Python :8000)
│   ├── flows_dashboard.json                        # Mirror export of the complete flow & Dashboard 2.0 layout
│   └── README.md                                   # Node-RED setup, flow stages & live demo scenario guide
├── backend/                                        # Tier 3: Python 3 Object-Oriented Agronomic Engine
│   ├── __init__.py
│   ├── models.py                                   # OOP Domain Classes (Sensor, CropProfile, Actuator, FarmZone)
│   ├── engine.py                                   # SmartFarmEngine & MockTelemetrySimulator
│   ├── schemas.py                                  # Pydantic v2 Request/Response JSON Contracts
│   ├── app.py                                      # FastAPI REST Endpoints & CORS configuration
│   ├── main.py                                     # CLI & HTTP Server Entrypoint (auto-reclaims Port 8000)
│   ├── requirements.txt                            # Python dependencies
│   └── test_backend.py                             # OOP, FastAPI & Live Java 17->Python Tests (10 tests)
├── contracts/                                      # Cross-Platform JSON Interface Contracts
│   ├── API_CONTRACT_FOR_MEMBER1_AND_MEMBER3.md     # End-to-end Java 17 -> Node-RED -> Python contract spec
│   ├── telemetry_request.schema.json               # Formal Draft 2020-12 Inbound JSON Schema
│   └── evaluation_response.schema.json             # Formal Draft 2020-12 Outbound JSON Schema
├── docs/                                           # Technical Documentation
│   └── MEMBER2_REPORT_SECTION.md                   # Python OOP & Comparative Language/Paradigm Analysis
└── package.json                                    # Node-RED Project & FlowFuse Dashboard 2.0 manifest
```

---

## Quick Start Commands (3 Terminals)

```powershell
# Terminal 1 — Start Tier 1: Java 17 Functional Edge Sensor & DSP Filter (Port 8081)
powershell -ExecutionPolicy Bypass -File java_edge/run_java.ps1

# Terminal 2 — Start Tier 3: Python 3 OOP Core Agronomic Backend (Port 8000)
python -m backend.main --host 0.0.0.0 --port 8000

# Terminal 3 — Start Tier 2: Node-RED Gateway & Live Dashboard (Port 1880)
.\node_modules\.bin\node-red -u . nodered/flows.json
```

Open **`http://127.0.0.1:1880/dashboard/farm`**:
- Click **Normal**, **Heatwave**, **Overwatering**, **Acidic soil**, **Sensor fault**, or toggle **Auto demo (every 5 s)**.
- **Java 17 (`:8081`)** generates noisy 7-sample hardware bursts and filters out relay EMI spikes (shown live in the **Java 17 Functional Edge Sensor & Signal Filter** DSP table), then **Node-RED (`:1880`)** routes the cleaned signal into **Python 3 (`:8000`)** to evaluate crop health, VPD, actuators, and safety alerts!

---

## Automated Unit & Cross-Language Tests

```powershell
# Run Java 17 Edge Sensor & DoubleStream DSP unit tests
powershell -ExecutionPolicy Bypass -File java_edge/run_java.ps1 -TestOnly

# Run Python OOP + FastAPI + Live Java 17 -> Python cross-language integration tests
python -m unittest discover -s backend -p "test_*.py" -v
```
