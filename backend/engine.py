"""
SmartFarmEngine & MockTelemetrySimulator (Member 2 Core Backend Orchestration).

Manages the registry of `FarmZone` entities and provides an OOP telemetry
simulator supporting realistic diurnal conditions as well as repeatable test
and live-demo scenarios for Node-RED (Member 1) and Dashboard/QA (Members 3 & 4).
"""

from __future__ import annotations

import math
import random
from datetime import datetime, timezone
from typing import Dict, List, Optional

from backend.models import (
    ChiliFertigationCrop,
    DurianSaplingCrop,
    FarmZone,
    LeafyGreenCrop,
    create_crop_profile,
)
from backend.schemas import (
    CropTypeKey,
    SimulationScenario,
    TelemetryEvaluateRequest,
    TelemetryEvaluationResponse,
    TelemetryReadingsPayload,
    ZoneSummarySchema,
)


class KeyNotFoundError(KeyError):
    """Raised when a requested zone_id is not registered in the engine."""


class MockTelemetrySimulator:
    """
    Object-Oriented environmental simulator generating realistic Smart Farm
    telemetry payloads across normal diurnal cycles and stress scenarios.
    """

    def __init__(self, seed: Optional[int] = 316) -> None:
        self._rng = random.Random(seed)
        self._tick_count = 0

    @property
    def tick_count(self) -> int:
        return self._tick_count

    def generate_payload(
        self,
        zone: FarmZone,
        scenario: SimulationScenario = "normal",
    ) -> TelemetryEvaluateRequest:
        """Generates a scenario-driven telemetry payload tailored to the target zone."""
        self._tick_count += 1
        crop = zone.crop_profile
        phase = (self._tick_count % 24) / 24.0 * (2.0 * math.pi)
        daylight_wave = max(0.0, math.sin(phase))

        opt_m_low, opt_m_high = crop.optimal_moisture
        opt_t_low, opt_t_high = crop.optimal_temp
        opt_ph_low, opt_ph_high = crop.optimal_ph
        opt_ec_low, opt_ec_high = crop.optimal_ec

        if scenario == "normal":
            moisture = ((opt_m_low + opt_m_high) / 2.0) + self._rng.uniform(-3.0, 3.0)
            temp = ((opt_t_low + opt_t_high) / 2.0) + (daylight_wave * 2.2) + self._rng.uniform(-0.6, 0.6)
            humidity = 72.0 - (daylight_wave * 8.0) + self._rng.uniform(-2.5, 2.5)
            ph = ((opt_ph_low + opt_ph_high) / 2.0) + self._rng.uniform(-0.12, 0.12)
            ec = ((opt_ec_low + opt_ec_high) / 2.0) + self._rng.uniform(-0.12, 0.12)
            lux = 12000.0 + (daylight_wave * 32000.0) + self._rng.uniform(-1000.0, 1000.0)

        elif scenario == "drought_heatwave":
            moisture = max(24.0, opt_m_low - self._rng.uniform(11.0, 17.0))
            temp = opt_t_high + self._rng.uniform(4.2, 6.8)
            humidity = self._rng.uniform(36.0, 46.0)
            ph = (opt_ph_low + opt_ph_high) / 2.0
            ec = opt_ec_high + self._rng.uniform(0.1, 0.35)
            lux = self._rng.uniform(58000.0, 76000.0)

        elif scenario == "overwatering":
            moisture = self._rng.uniform(82.0, 91.0)
            temp = ((opt_t_low + opt_t_high) / 2.0) - 1.0
            humidity = self._rng.uniform(86.0, 94.0)
            ph = ((opt_ph_low + opt_ph_high) / 2.0) - 0.1
            ec = max(0.7, opt_ec_low - 0.35)
            lux = self._rng.uniform(8000.0, 16000.0)

        elif scenario == "nutrient_acidic_drift":
            moisture = opt_m_low - 3.5
            temp = (opt_t_low + opt_t_high) / 2.0
            humidity = 68.0
            ph = max(4.6, opt_ph_low - self._rng.uniform(0.75, 1.15))
            ec = max(0.65, opt_ec_low - self._rng.uniform(0.55, 0.85))
            lux = 31000.0

        elif scenario == "sensor_fault":
            # Deliberately emits out-of-range moisture (-18.5%) to trigger domain fault isolation
            moisture = -18.5
            temp = (opt_t_low + opt_t_high) / 2.0
            humidity = 68.0
            ph = (opt_ph_low + opt_ph_high) / 2.0
            ec = (opt_ec_low + opt_ec_high) / 2.0
            lux = 25000.0

        else:
            raise ValueError(f"Unknown simulation scenario: {scenario}")

        return TelemetryEvaluateRequest(
            zone_id=zone.zone_id,
            source=f"python-oop-simulator:{scenario}",
            timestamp=datetime.now(timezone.utc),
            readings=TelemetryReadingsPayload(
                soil_moisture_pct=round(moisture, 2),
                ambient_temp_c=round(temp, 2),
                relative_humidity_pct=round(humidity, 2),
                soil_ph=round(ph, 2),
                electrical_conductivity_ms=round(ec, 2),
                light_intensity_lux=round(max(0.0, lux), 1),
            ),
        )


class SmartFarmEngine:
    """
    Application service facade managing all `FarmZone` objects and coordinating
    telemetry ingestion, runtime crop polymorphism, and simulation ticks.
    """

    def __init__(self) -> None:
        self._zones: Dict[str, FarmZone] = {
            "zone-a": FarmZone(
                zone_id="zone-a",
                zone_name="Zone A - Hydroponic Greenhouse",
                area_sq_meters=120.0,
                crop_profile=LeafyGreenCrop(growth_stage="vegetative"),
            ),
            "zone-b": FarmZone(
                zone_id="zone-b",
                zone_name="Zone B - Lowland Chili Fertigation Plot",
                area_sq_meters=250.0,
                crop_profile=ChiliFertigationCrop(growth_stage="fruiting"),
            ),
            "zone-c": FarmZone(
                zone_id="zone-c",
                zone_name="Zone C - Musang King Durian Nursery",
                area_sq_meters=180.0,
                crop_profile=DurianSaplingCrop(growth_stage="seedling"),
            ),
        }
        self._simulator = MockTelemetrySimulator(seed=316)

    @property
    def simulator(self) -> MockTelemetrySimulator:
        return self._simulator

    def get_zone(self, zone_id: str) -> FarmZone:
        if zone_id not in self._zones:
            available = ", ".join(sorted(self._zones.keys()))
            raise KeyNotFoundError(
                f"Farm zone '{zone_id}' not found. Registered zones: {available}."
            )
        return self._zones[zone_id]

    def list_zones(self) -> List[ZoneSummarySchema]:
        return [zone.to_summary() for zone in self._zones.values()]

    def evaluate_telemetry(
        self, payload: TelemetryEvaluateRequest
    ) -> TelemetryEvaluationResponse:
        zone = self.get_zone(payload.zone_id)
        return zone.process_telemetry(payload)

    def run_simulation_tick(
        self, zone_id: str = "zone-a", scenario: SimulationScenario = "normal"
    ) -> TelemetryEvaluationResponse:
        zone = self.get_zone(zone_id)
        synthetic_request = self._simulator.generate_payload(
            zone=zone, scenario=scenario
        )
        return zone.process_telemetry(synthetic_request)

    def update_zone_crop(
        self, zone_id: str, crop_key: CropTypeKey, growth_stage: str
    ) -> ZoneSummarySchema:
        zone = self.get_zone(zone_id)
        new_crop = create_crop_profile(crop_key=crop_key, growth_stage=growth_stage)
        zone.set_crop_profile(new_crop)
        return zone.to_summary()

    def reset_zone(self, zone_id: str) -> ZoneSummarySchema:
        zone = self.get_zone(zone_id)
        zone.reset_zone()
        return zone.to_summary()
