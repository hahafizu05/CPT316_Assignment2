"""
FastAPI HTTP/REST Application Layer for Node-RED Integration (Member 2).

Exposes a clean, stateless RESTful JSON interface backed by the stateful
Object-Oriented `SmartFarmEngine` domain model.
"""

from __future__ import annotations

from datetime import datetime, timezone
import os
from typing import Dict, List

from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware

from backend import __version__
from backend.engine import KeyNotFoundError, SmartFarmEngine
from backend.schemas import (
    CropUpdateRequest,
    SimulationTickRequest,
    TelemetryEvaluateRequest,
    TelemetryEvaluationResponse,
    ZoneSummarySchema,
)


def create_app() -> FastAPI:
    """Application factory creating and configuring the FastAPI service."""
    engine = SmartFarmEngine()

    app = FastAPI(
        title="CPT316 Smart Farming OOP Core Backend",
        description=(
            "Second Platform (Python + OOP) Agronomic Decision & Simulation API "
            "designed for seamless HTTP/REST integration with Node-RED (Member 1) "
            "Java 17 Functional Stream Analytics, and live Dashboard UI (Member 3)."
        ),
        version=__version__,
    )

    # Enable CORS so Node-RED Dashboard or custom web UIs can query directly
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.state.engine = engine

    @app.get("/", tags=["System"])
    def root_index() -> Dict[str, object]:
        """Root landing endpoint pointing to interactive docs and health check."""
        return {
            "service": "CPT316 Smart Farming OOP Core Backend (Python + FastAPI)",
            "status": "UP",
            "docs_url": "/docs",
            "health_url": "/api/v1/health",
            "zones_url": "/api/v1/zones",
        }

    @app.get("/api/v1/health", tags=["System"])
    def health_check() -> Dict[str, object]:
        """Heartbeat endpoint for Node-RED connection monitoring."""
        return {
            "status": "UP",
            "service": "smart-farming-python-oop-backend",
            "pid": os.getpid(),
            "paradigm": "Object-Oriented Programming (OOP)",
            "version": __version__,
            "registered_zones": [z.zone_id for z in engine.list_zones()],
            "simulation_ticks_run": engine.simulator.tick_count,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    @app.get(
        "/api/v1/zones",
        response_model=List[ZoneSummarySchema],
        tags=["Farm Zones"],
    )
    def list_farm_zones() -> List[ZoneSummarySchema]:
        """Returns current state snapshots of all instrumented Smart Farm zones."""
        return engine.list_zones()

    @app.get(
        "/api/v1/zones/{zone_id}",
        response_model=ZoneSummarySchema,
        tags=["Farm Zones"],
    )
    def get_farm_zone(zone_id: str) -> ZoneSummarySchema:
        """Returns detailed OOP state for a single farm zone."""
        try:
            return engine.get_zone(zone_id).to_summary()
        except KeyNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
            ) from exc

    @app.post(
        "/api/v1/telemetry/evaluate",
        response_model=TelemetryEvaluationResponse,
        tags=["Node-RED Telemetry Bridge"],
    )
    def evaluate_telemetry(
        payload: TelemetryEvaluateRequest,
    ) -> TelemetryEvaluationResponse:
        """
        Primary Node-RED integration endpoint.
        Ingests sensor telemetry JSON, updates encapsulated Sensor objects, runs
        polymorphic CropProfile & Actuator decision rules, and returns actionable
        commands, alerts, and persistence records.
        """
        try:
            return engine.evaluate_telemetry(payload)
        except KeyNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
            ) from exc

    @app.post(
        "/api/v1/simulation/tick",
        response_model=TelemetryEvaluationResponse,
        tags=["Simulation & Live Demo"],
    )
    def simulate_telemetry_tick(
        payload: SimulationTickRequest,
    ) -> TelemetryEvaluationResponse:
        """
        Generates realistic mock telemetry for a chosen scenario ('normal',
        'drought_heatwave', 'overwatering', 'nutrient_acidic_drift', 'sensor_fault')
        and evaluates it through the exact same OOP pipeline.
        Ideal for live Node-RED inject triggers during the Week 14/15 demo.
        """
        try:
            return engine.run_simulation_tick(
                zone_id=payload.zone_id, scenario=payload.scenario
            )
        except KeyNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
            ) from exc

    @app.put(
        "/api/v1/zones/{zone_id}/crop",
        response_model=ZoneSummarySchema,
        tags=["Farm Zones"],
    )
    def update_zone_crop(
        zone_id: str, payload: CropUpdateRequest
    ) -> ZoneSummarySchema:
        """Swaps a zone's polymorphic CropProfile object at runtime."""
        try:
            return engine.update_zone_crop(
                zone_id=zone_id,
                crop_key=payload.crop_type,
                growth_stage=payload.growth_stage,
            )
        except KeyNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
            ) from exc

    @app.post(
        "/api/v1/zones/{zone_id}/reset",
        response_model=ZoneSummarySchema,
        tags=["Farm Zones"],
    )
    def reset_farm_zone(zone_id: str) -> ZoneSummarySchema:
        """Resets zone sensor history and actuator state for repeatable QA testing."""
        try:
            return engine.reset_zone(zone_id)
        except KeyNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
            ) from exc

    return app


app = create_app()
