# CPT316 Assignment 2 — Smart Farming Multi-Language & Multi-Paradigm System

**Course:** CPT316 — Programming Language Implementation and Paradigms (Semester 1 2026/2027)  
**Project Scope:** `#2 Smart Farming` (Malaysian Precision Agriculture: Butterhead Lettuce, Cili Kulai & Musang King Durian)

---

## 3 Programming Languages & 3 Paradigms Applied

| Platform Tier | Programming Language | Runtime / Implementation | Programming Paradigm | Team Role |
| :--- | :--- | :--- | :--- | :--- |
| **1. IoT Telemetry Gateway & Live Dashboard** | **JavaScript** *(Compulsory)* | **Node-RED** (Node.js V8 + FlowFuse Dashboard 2.0, `Port 1880`) | **Event-Driven / Flow-Based Programming** (asynchronous message routing & reactive UI streams) | **Member 1 & Member 3** |
| **2. Agronomic Decision & Simulation Engine** | **Python 3** | CPython + `FastAPI` & `Pydantic v2` (`Port 8000`) | **Object-Oriented Programming (OOP)** (`ABC` abstraction, encapsulation, inheritance, runtime polymorphism) | **Member 2** |
| **3. Rolling Farm Analytics Microservice** | **Java 17** | HotSpot JVM + JDK `HttpServer` (`Port 8081`, zero external JARs) | **Functional Programming** (immutable `record`s, `Predicate`/`Function` lambdas, declarative `Stream` pipelines) | **Member 3** |
| **4. Cross-Platform QA & Contract Verification** | **Python + Java** | `unittest` + Java 17 Automated Test Suite | End-to-End Multi-Platform Contract & Fault-Isolation Verification | **Member 4** |

---

## Repository Structure

```text
CPT316_Assignment2/
├── nodered/                                        # Platform 1: Compulsory JavaScript on Node-RED + Dashboard
│   ├── flows.json                                  # Complete Node-RED flow (Python REST + Java 17 REST + UI)
│   ├── flows_dashboard.json                        # Mirror export of the complete flow & Dashboard 2.0 layout
│   └── README.md                                   # Node-RED setup, flow stages & live demo scenario guide
├── backend/                                        # Platform 2: Python 3 Object-Oriented Agronomic Engine
│   ├── __init__.py
│   ├── models.py                                   # OOP Domain Classes (Sensor, CropProfile, Actuator, FarmZone)
│   ├── engine.py                                   # SmartFarmEngine & MockTelemetrySimulator
│   ├── schemas.py                                  # Pydantic v2 Request/Response JSON Contracts
│   ├── app.py                                      # FastAPI REST Endpoints & CORS configuration
│   ├── main.py                                     # CLI & HTTP Server Entrypoint
│   ├── requirements.txt                            # Python dependencies
│   └── test_backend.py                             # OOP, FastAPI & Cross-Language Python->Java Tests (10 tests)
├── java_analytics/                                 # Platform 3: Java 17 Functional Stream Analytics Service
│   ├── src/farm/analytics/FarmAnalyticsEngine.java # Immutable records, Predicates & Stream reduce pipelines
│   ├── src/farm/analytics/FarmAnalyticsServer.java # Zero-dependency JDK 17 HttpServer REST microservice
│   ├── src/farm/analytics/FarmAnalyticsTest.java   # Automated Java 17 Functional Stream & HTTP unit tests
│   ├── run_java.ps1                                # One-command build, test & run helper (Port 8081)
│   └── README.md                                   # Cross-platform Windows / macOS / Linux Java 17 guide
├── contracts/                                      # Cross-Platform JSON Interface Contracts
│   ├── API_CONTRACT_FOR_MEMBER1_AND_MEMBER3.md     # End-to-end Node-RED <-> Python <-> Java 17 contract spec
│   ├── telemetry_request.schema.json               # Formal Draft 2020-12 Inbound JSON Schema
│   └── evaluation_response.schema.json             # Formal Draft 2020-12 Outbound JSON Schema
├── docs/                                           # Technical Documentation
│   └── MEMBER2_REPORT_SECTION.md                   # Python OOP & Comparative Language/Paradigm Analysis
└── package.json                                    # Node-RED Project & FlowFuse Dashboard 2.0 manifest
```

---

## Quick Start Commands (3 Terminals)

```powershell
# Terminal 1 — Start Python 3 OOP Core Backend (Port 8000)
python -m backend.main --host 0.0.0.0 --port 8000

# Terminal 2 — Compile & Start Java 17 Functional Stream Analytics (Port 8081)
powershell -ExecutionPolicy Bypass -File java_analytics/run_java.ps1

# Terminal 3 — Start Node-RED & Live Smart Farm Dashboard (Port 1880)
.\node_modules\.bin\node-red -u . nodered/flows.json
```

Open **`http://127.0.0.1:1880/dashboard/farm`** to use the live Dashboard Demo Controls and watch both the Python OOP decisions and Java 17 Functional Stream Analytics update in real time!

---

## Automated Unit & Cross-Language Tests

```powershell
# Run Java 17 Functional Stream & HTTP microservice tests
powershell -ExecutionPolicy Bypass -File java_analytics/run_java.ps1 -TestOnly

# Run Python OOP + FastAPI + Live Python->Java 17 cross-language integration tests
python -m unittest discover -s backend -p "test_*.py" -v
```
