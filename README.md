# CPT316 Assignment 2 — Smart Farming (Member 2 Deliverables)

**Role:** Member 2 — Core Backend / Second Platform Lead (Python + Object-Oriented Programming)  
**Scope:** Smart Farming Agronomic Decision & Simulation Engine  
**Integration:** HTTP/REST JSON Bridge (`FastAPI` + `Pydantic v2`) connecting to Member 1's compulsory JavaScript on Node-RED flows and Member 3's SQL/C++/Dashboard layer.

---

## Repository Structure

```text
cpt/
├── backend/                                        # Deliverable 1: Runnable Python OOP Backend
│   ├── __init__.py
│   ├── models.py                                   # OOP Domain Classes (Sensor, CropProfile, Actuator, FarmZone)
│   ├── engine.py                                   # SmartFarmEngine & MockTelemetrySimulator
│   ├── schemas.py                                  # Pydantic v2 Request/Response JSON Contracts
│   ├── app.py                                      # FastAPI REST Endpoints & CORS configuration
│   ├── main.py                                     # CLI & HTTP Server Entrypoint
│   ├── requirements.txt                            # Python dependencies
│   └── test_backend.py                             # Automated Unit & API Integration Tests (9 tests)
├── contracts/                                      # Team JSON Interface Contracts (for Members 1, 3, 4)
│   ├── API_CONTRACT_FOR_MEMBER1_AND_MEMBER3.md     # Node-RED & SQL/Dashboard Integration Guide
│   ├── telemetry_request.schema.json               # Formal Draft 2020-12 Inbound JSON Schema
│   └── evaluation_response.schema.json             # Formal Draft 2020-12 Outbound JSON Schema
└── docs/                                           # Written Report & Presentation Deliverables
    ├── MEMBER2_REPORT_SECTION.md                   # Deliverable 2: Complete Report Section (CLO2/CLO3)
    └── MEMBER2_PRESENTATION_SLIDES_AND_SCRIPT.md   # Deliverable 3: Slide Bullets, Script & Q&A (CLO4)
```

---

## Quick Start Commands

```powershell
# 1. Run automated OOP unit & FastAPI integration tests
python -m unittest discover -s backend -p "test_*.py" -v

# 2. Run standalone console OOP polymorphism & scenario showcase
python -m backend.main --demo

# 3. Start live HTTP/REST server for Node-RED integration (Port 8000)
python -m backend.main --host 0.0.0.0 --port 8000
```
