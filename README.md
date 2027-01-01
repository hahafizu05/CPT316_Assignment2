# CPT316 Assignment 2 — Smart Farming Digital Plant

**Course:** CPT316 — Programming Language Implementation and Paradigms (Semester 1 2026/2027)  
**Project Scope:** `#2 Smart Farming` — Malaysian Precision Agriculture (Butterhead Lettuce, Cili Kulai & Musang King Durian)

## 3-Tier Architecture (3 Languages, 3 Paradigms)

```text
[Tier 1: Java 17 (:8081)]              [Tier 2: Node-RED JS (:1880)]            [Tier 3: Python 3 (:8000)]
Functional Edge Sensor & DSP    --->   Event-Driven Gateway & Dashboard  --->   OOP Agronomic Decision Engine
(7-sample bursts + EMI spike           (Routes clean telemetry, fans out        (Encapsulated Sensors, Tetens VPD,
 DoubleStream trimmed-mean filter)      actuators/alerts & renders live UI)      Polymorphic Crops & Actuators)
```

| Tier | Language | Runtime / Implementation | Paradigm | Responsibility |
| :--- | :--- | :--- | :--- | :--- |
| **Tier 1 (`java_edge/`)** | Java 17 | JDK `HttpServer` (`:8081`, zero external JARs) | Functional (`record`s + `DoubleStream` DSP) | Synthesizes noisy 7-sample bursts, filters relay EMI spikes, serves clean telemetry |
| **Tier 2 (`nodered/`)** | JavaScript | Node-RED + FlowFuse Dashboard 2.0 (`:1880`) | Event-Driven / Flow-Based | Orchestrates HTTP handoffs, alert routing, and multi-zone live UI |
| **Tier 3 (`backend/`)** | Python 3 | FastAPI + Pydantic v2 (`:8000`) | Object-Oriented (`ABC`, inheritance, polymorphism) | Maintains `FarmZone` histories, computes Tetens VPD, enforces interlocks, issues actuator commands |

## Repository Structure

```text
CPT316_Assignment2/
├── java_edge/         # Tier 1: Java 17 source + run_java.ps1
├── nodered/           # Tier 2: flows_dashboard.json (single flow source of truth) + README
├── backend/           # Tier 3: Python 3 OOP FastAPI engine + tests
├── contracts/         # Cross-platform API contract & JSON schemas
├── docs/              # Report sections, slides, architecture diagrams, dashboard screenshots
├── .vscode/           # VS Code interpreter settings & one-click launch/test tasks
├── package.json       # Node-RED / Dashboard 2.0 manifest
├── start_all.ps1      # Optional all-in-one launcher (3 terminal windows)
└── README.md
```

## Startup (3 Terminals, from repo root)

Use the standard Windows Python interpreter (`C:\Users\HP\AppData\Local\Python\bin\python.exe`); do **not** use an MSYS2/MinGW `.venv` (pydantic-core fails there).

```powershell
# Terminal 1 — Tier 1: Java 17 Functional Edge Sensor & DSP Filter (Port 8081)
powershell -ExecutionPolicy Bypass -File java_edge/run_java.ps1

# Terminal 2 — Tier 3: Python 3 OOP Agronomic Backend (Port 8000)
C:\Users\HP\AppData\Local\Python\bin\python.exe -m backend.main --host 0.0.0.0 --port 8000

# Terminal 3 — Tier 2: Node-RED Gateway & Live Dashboard (Port 1880)
.\node_modules\.bin\node-red -u . nodered/flows_dashboard.json
```

Alternatively, run `.\start_all.ps1` to launch all three in separate windows, or use **VS Code → Terminal → Run Task** for each tier.

**Live Dashboard:** `http://127.0.0.1:1880/dashboard/farm`  
**Node-RED Editor:** `http://127.0.0.1:1880`  
**Java Health:** `http://127.0.0.1:8081/api/v1/edge/health`  
**Python API Docs:** `http://127.0.0.1:8000/docs`

On the dashboard, use **Normal**, **Heatwave**, **Overwatering**, **Acidic soil**, **Sensor fault**, or **Auto demo (every 5 s)** to exercise the full Java → Node-RED → Python pipeline.

## Automated Tests

```powershell
# Java 17 Edge Sensor & DoubleStream DSP unit tests (5 tests)
powershell -ExecutionPolicy Bypass -File java_edge/run_java.ps1 -TestOnly

# Python 3 OOP + FastAPI + Live Java 17 -> Python integration tests (10 tests)
C:\Users\HP\AppData\Local\Python\bin\python.exe -m unittest discover -s backend -p "test_*.py" -v
```
