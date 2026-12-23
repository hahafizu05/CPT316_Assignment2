"""
Automated Unit & REST Integration Test Suite for CPT316 Smart Farming Backend.

Verifies:
1. OOP Abstraction: Abstract Base Classes cannot be instantiated directly.
2. OOP Encapsulation: Physical boundary invariants reject invalid values and
   preserve last safe state on fault.
3. OOP Polymorphism: Identical telemetry produces distinct crop-specific
   decisions across Lettuce, Cili Kulai, and Musang King Durian profiles.
4. REST JSON Contract: FastAPI endpoints validate payloads, simulate ticks,
   support runtime crop swapping, and return schema-compliant JSON for Node-RED.

Run with:
    python -m unittest discover -s backend -p "test_*.py" -v
"""

from __future__ import annotations

import unittest
from fastapi.testclient import TestClient

from backend.app import create_app
from backend.models import (
    Actuator,
    ChiliFertigationCrop,
    CropProfile,
    DurianSaplingCrop,
    FarmZone,
    LeafyGreenCrop,
    Sensor,
    SensorValidationError,
    SoilMoistureSensor,
    TemperatureHumiditySensor,
)
from backend.schemas import TelemetryEvaluateRequest, TelemetryReadingsPayload


class TestOOPDomainPrinciples(unittest.TestCase):
    """Tests core OOP pillars required by CPT316 CLO2/CLO3 rubric."""

    def test_abstract_base_classes_cannot_be_instantiated(self) -> None:
        with self.assertRaises(TypeError):
            Sensor("s1", "GENERIC", "%", 0.0, 100.0, 50.0)  # type: ignore[abstract]
        with self.assertRaises(TypeError):
            CropProfile(  # type: ignore[abstract]
                "leafy_lettuce",
                "Test",
                "Testus",
                "veg",
                (50, 70),
                (20, 30),
                (0.5, 1.0),
                (5.5, 6.5),
                (1.0, 2.0),
            )
        with self.assertRaises(TypeError):
            Actuator("a1", "VALVE")  # type: ignore[abstract]

    def test_sensor_encapsulation_and_sliding_trend(self) -> None:
        sensor = SoilMoistureSensor(sensor_id="m-01", initial_moisture_pct=60.0)
        sensor.update_reading(55.0)
        sensor.update_reading(49.0)

        # Depletion trend relative to prior readings [60.0, 55.0] (mean 57.5) -> -8.5
        self.assertAlmostEqual(sensor.get_trend_delta(), -8.5, places=2)

        # History property returns defensive immutable tuple
        history_copy = sensor.reading_history
        self.assertIsInstance(history_copy, tuple)
        self.assertEqual(len(history_copy), 3)

        # Out-of-range value raises SensorValidationError and preserves 49.0
        with self.assertRaises(SensorValidationError):
            sensor.update_reading(-5.0)
        self.assertEqual(sensor.current_value, 49.0)

    def test_vpd_tetens_calculation(self) -> None:
        climate = TemperatureHumiditySensor(
            sensor_id="th-01", initial_temp_c=30.0, initial_humidity_pct=50.0
        )
        # At 30 C, SVP ~= 4.243 kPa; at 50% RH, VPD ~= 2.121 kPa
        vpd = climate.calculate_vpd_kpa()
        self.assertAlmostEqual(vpd, 2.121, delta=0.02)

    def test_polymorphic_crop_decisions_on_identical_telemetry(self) -> None:
        """
        Proves true polymorphism: identical tropical telemetry (52% moisture, 30.5 C,
        72% RH -> VPD ~1.22 kPa) triggers irrigation, mist cooling, and bolting alert
        on LeafyGreenCrop, while ChiliFertigationCrop remains OPTIMAL in standby.
        """
        shared_readings = TelemetryReadingsPayload(
            soil_moisture_pct=52.0,
            ambient_temp_c=30.5,
            relative_humidity_pct=72.0,
            soil_ph=6.2,
            electrical_conductivity_ms=2.0,
            light_intensity_lux=38000.0,
        )

        lettuce_zone = FarmZone("z-let", "Lettuce Zone", 100.0, LeafyGreenCrop())
        chili_zone = FarmZone("z-chi", "Chili Zone", 100.0, ChiliFertigationCrop())

        lettuce_res = lettuce_zone.process_telemetry(
            TelemetryEvaluateRequest(zone_id="z-let", readings=shared_readings)
        )
        chili_res = chili_zone.process_telemetry(
            TelemetryEvaluateRequest(zone_id="z-chi", readings=shared_readings)
        )

        # Lettuce triggers drip irrigation and climate bolting warning
        self.assertTrue(lettuce_res.persistence_record.irrigation_active)
        self.assertTrue(
            any(a.code == "LETTUCE_BOLTING_TIPBURN_RISK" for a in lettuce_res.alerts)
        )

        # Chili keeps drip irrigation closed and reports OPTIMAL status
        self.assertFalse(chili_res.persistence_record.irrigation_active)
        self.assertEqual(chili_res.overall_status, "OPTIMAL")

    def test_durian_waterlogging_safety_lockout(self) -> None:
        durian_zone = FarmZone("z-dur", "Durian Zone", 150.0, DurianSaplingCrop())
        waterlogged_req = TelemetryEvaluateRequest(
            zone_id="z-dur",
            readings=TelemetryReadingsPayload(
                soil_moisture_pct=81.0,
                ambient_temp_c=34.0,
                relative_humidity_pct=80.0,
                soil_ph=6.0,
                electrical_conductivity_ms=1.4,
                light_intensity_lux=20000.0,
            ),
        )
        res = durian_zone.process_telemetry(waterlogged_req)
        self.assertEqual(res.overall_status, "CRITICAL_ACTION")
        self.assertFalse(res.persistence_record.irrigation_active)
        self.assertTrue(
            any(a.code == "PHYTOPHTHORA_WATERLOGGING_RISK" for a in res.alerts)
        )


class TestFastAPINodeRedEndpoints(unittest.TestCase):
    """Tests HTTP/REST endpoints used by Member 1 (Node-RED) and Member 3 (UI/DB)."""

    def setUp(self) -> None:
        self.client = TestClient(create_app())

    def test_health_and_zone_listing(self) -> None:
        health = self.client.get("/api/v1/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.json()["status"], "UP")

        zones = self.client.get("/api/v1/zones")
        self.assertEqual(zones.status_code, 200)
        self.assertEqual(len(zones.json()), 3)

    def test_telemetry_evaluate_endpoint_and_fault_isolation(self) -> None:
        # 1. Valid drought payload on Zone B
        resp = self.client.post(
            "/api/v1/telemetry/evaluate",
            json={
                "zone_id": "zone-b",
                "source": "node-red-flow-1",
                "readings": {
                    "soil_moisture_pct": 31.5,
                    "ambient_temp_c": 36.2,
                    "relative_humidity_pct": 42.0,
                    "soil_ph": 5.4,
                    "electrical_conductivity_ms": 3.5,
                    "light_intensity_lux": 64000.0,
                },
            },
        )
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["overall_status"], "CRITICAL_ACTION")
        self.assertTrue(body["persistence_record"]["irrigation_active"])
        self.assertGreater(body["persistence_record"]["water_dispensed_liters"], 0.0)

        # 2. Hardware sensor fault payload (-25% moisture): isolates fault & blocks blind watering
        fault_resp = self.client.post(
            "/api/v1/telemetry/evaluate",
            json={
                "zone_id": "zone-b",
                "source": "node-red-flow-1",
                "readings": {
                    "soil_moisture_pct": -25.0,
                    "ambient_temp_c": 29.0,
                    "relative_humidity_pct": 65.0,
                    "soil_ph": 6.3,
                    "electrical_conductivity_ms": 2.4,
                    "light_intensity_lux": 25000.0,
                },
            },
        )
        self.assertEqual(fault_resp.status_code, 200)
        fault_body = fault_resp.json()
        self.assertEqual(
            fault_body["sensor_snapshots"]["soil_moisture"]["status"], "FAULT"
        )
        # Retains previous valid reading (31.5%) and blocks automated drip valve
        self.assertEqual(
            fault_body["sensor_snapshots"]["soil_moisture"]["current_value"], 31.5
        )
        self.assertFalse(fault_body["persistence_record"]["irrigation_active"])

    def test_simulation_tick_and_runtime_crop_swap(self) -> None:
        sim_resp = self.client.post(
            "/api/v1/simulation/tick",
            json={"zone_id": "zone-a", "scenario": "drought_heatwave"},
        )
        self.assertEqual(sim_resp.status_code, 200)
        self.assertIn(
            sim_resp.json()["overall_status"],
            ["ATTENTION_REQUIRED", "CRITICAL_ACTION"],
        )

        # Runtime polymorphic crop swap on zone-a
        swap_resp = self.client.put(
            "/api/v1/zones/zone-a/crop",
            json={"crop_type": "durian_sapling", "growth_stage": "vegetative"},
        )
        self.assertEqual(swap_resp.status_code, 200)
        self.assertEqual(swap_resp.json()["crop_key"], "durian_sapling")

        # Reset zone-a
        reset_resp = self.client.post("/api/v1/zones/zone-a/reset")
        self.assertEqual(reset_resp.status_code, 200)
        self.assertEqual(reset_resp.json()["evaluation_count"], 0)

    def test_unknown_zone_returns_404(self) -> None:
        resp = self.client.get("/api/v1/zones/zone-unknown")
        self.assertEqual(resp.status_code, 404)


if __name__ == "__main__":
    unittest.main()
