"""
Pydantic v2 Data Contracts for Node-RED (Member 1) and Data/UI Layer (Member 3).

Defines strict request and response models for HTTP/REST JSON communication
between Node-RED flows, the Python OOP backend, and the Java 17 Functional Analytics & Dashboard UI layer.
"""

from __future__ import annotations

from datetime import datetime
from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field


SeverityLevel = Literal["INFO", "WARNING", "CRITICAL"]
OverallStatus = Literal["OPTIMAL", "ATTENTION_REQUIRED", "CRITICAL_ACTION"]
CropTypeKey = Literal["leafy_lettuce", "chili_fertigation", "durian_sapling"]
SimulationScenario = Literal[
    "normal",
    "drought_heatwave",
    "overwatering",
    "nutrient_acidic_drift",
    "sensor_fault",
]


class TelemetryReadingsPayload(BaseModel):
    """Raw environmental and soil telemetry values sent from Node-RED."""

    model_config = ConfigDict(extra="forbid")

    soil_moisture_pct: float = Field(
        ...,
        description="Volumetric soil water content percentage (expected physical range: 0.0 - 100.0).",
        examples=[41.5],
    )
    ambient_temp_c: float = Field(
        ...,
        description="Ambient air temperature in degrees Celsius (expected physical range: -10.0 - 65.0).",
        examples=[33.4],
    )
    relative_humidity_pct: float = Field(
        ...,
        description="Ambient relative humidity percentage (expected physical range: 0.0 - 100.0).",
        examples=[52.0],
    )
    soil_ph: float = Field(
        ...,
        description="Soil or substrate pH level (expected physical range: 0.0 - 14.0).",
        examples=[6.3],
    )
    electrical_conductivity_ms: float = Field(
        ...,
        description="Soil/nutrient electrical conductivity in mS/cm (expected physical range: 0.0 - 15.0).",
        examples=[1.85],
    )
    light_intensity_lux: float = Field(
        ...,
        description="Photosynthetic solar/grow-light illuminance in Lux (expected physical range: 0.0 - 150000.0).",
        examples=[42500.0],
    )


class TelemetryEvaluateRequest(BaseModel):
    """Inbound JSON contract from Member 1 (Node-RED HTTP Request node)."""

    model_config = ConfigDict(extra="forbid")

    zone_id: str = Field(
        ...,
        min_length=1,
        max_length=64,
        description="Unique identifier of the target smart farm zone (e.g., 'zone-a', 'zone-b', 'zone-c').",
        examples=["zone-b"],
    )
    source: str = Field(
        default="node-red-gateway",
        description="Identifier of the upstream publisher (e.g., 'node-red-gateway', 'java-stream-client').",
        examples=["node-red-gateway"],
    )
    timestamp: Optional[datetime] = Field(
        default=None,
        description="ISO-8601 UTC reading timestamp. Defaults to backend UTC clock if omitted.",
        examples=["2026-12-23T14:30:00Z"],
    )
    readings: TelemetryReadingsPayload


class SimulationTickRequest(BaseModel):
    """Request payload for triggering synthetic OOP farm telemetry simulation."""

    model_config = ConfigDict(extra="forbid")

    zone_id: str = Field(
        default="zone-a",
        description="Target zone ID to simulate ('zone-a', 'zone-b', or 'zone-c').",
        examples=["zone-a"],
    )
    scenario: SimulationScenario = Field(
        default="normal",
        description="Environmental preset controlling simulated weather and soil drift.",
        examples=["drought_heatwave"],
    )


class CropUpdateRequest(BaseModel):
    """Request payload for swapping a zone's polymorphic CropProfile at runtime."""

    model_config = ConfigDict(extra="forbid")

    crop_type: CropTypeKey = Field(
        ...,
        description="Registered polymorphic crop profile key.",
        examples=["chili_fertigation"],
    )
    growth_stage: str = Field(
        default="vegetative",
        min_length=2,
        max_length=40,
        description="Current phenological growth stage (e.g., 'seedling', 'vegetative', 'flowering', 'fruiting').",
        examples=["fruiting"],
    )


class SensorSnapshotSchema(BaseModel):
    """Serialized state of an encapsulated Sensor object."""

    sensor_id: str
    sensor_type: str
    unit: str
    current_value: float
    trend_delta: float = Field(
        description="Difference between latest reading and sliding-window historical mean."
    )
    status: Literal["OK", "FAULT"]
    secondary_metrics: Dict[str, float] = Field(default_factory=dict)


class ComputedAgronomicMetricsSchema(BaseModel):
    """Derived agronomic metrics computed by the OOP backend."""

    vapor_pressure_deficit_kpa: float = Field(
        description="Calculated atmospheric Vapor Pressure Deficit (VPD) in kPa."
    )
    moisture_trend_delta_pct: float = Field(
        description="Recent soil moisture change rate relative to moving window."
    )
    crop_health_index: float = Field(
        ge=0.0,
        le=100.0,
        description="Composite 0-100 agronomic health index computed polymorphically by CropProfile.",
    )
    evapotranspiration_stress_level: Literal["LOW", "MODERATE", "HIGH", "EXTREME"]


class ActuatorCommandSchema(BaseModel):
    """Actionable control command returned to Node-RED for downstream routing."""

    actuator_id: str
    actuator_type: Literal["DRIP_IRRIGATION", "MICRO_MIST_COOLER", "FERTIGATION_DOSER"]
    action: str = Field(
        description="Discrete command verb for Node-RED switch routing (e.g., 'IRRIGATE', 'STANDBY', 'MIST_ON', 'DOSE_NUTRIENTS')."
    )
    is_active: bool
    duty_cycle_pct: float = Field(ge=0.0, le=100.0)
    duration_seconds: int = Field(ge=0)
    estimated_resource_amount: float = Field(
        ge=0.0,
        description="Estimated water volume (Liters) or nutrient dose (mL) for this cycle.",
    )
    resource_unit: Literal["L", "mL", "none"]
    reason: str


class AlertSchema(BaseModel):
    """Structured agronomic or hardware fault alert for Node-RED and Dashboard UI."""

    code: str = Field(examples=["HIGH_VPD_HEAT_STRESS"])
    severity: SeverityLevel
    category: Literal["IRRIGATION", "CLIMATE", "NUTRIENT", "HARDWARE"]
    message: str
    recommended_action: str


class PersistenceRecordSchema(BaseModel):
    """Flat telemetry summary tailored for Member 3's Java 17 Functional Stream Analytics & Dashboard UI charts."""

    zone_id: str
    crop_name: str
    recorded_at: datetime
    soil_moisture_pct: float
    ambient_temp_c: float
    relative_humidity_pct: float
    vpd_kpa: float
    soil_ph: float
    ec_ms: float
    light_lux: float
    crop_health_index: float
    irrigation_active: bool
    water_dispensed_liters: float
    overall_status: OverallStatus
    alert_count: int


class TelemetryEvaluationResponse(BaseModel):
    """Outbound JSON contract returned to Member 1 (Node-RED) and Member 3 (Java 17 Analytics & Dashboard UI)."""

    zone_id: str
    zone_name: str
    crop_profile: str
    growth_stage: str
    source: str
    evaluated_at: datetime
    overall_status: OverallStatus
    agronomic_metrics: ComputedAgronomicMetricsSchema
    actuator_commands: List[ActuatorCommandSchema]
    alerts: List[AlertSchema]
    sensor_snapshots: Dict[str, SensorSnapshotSchema]
    persistence_record: PersistenceRecordSchema


class ZoneSummarySchema(BaseModel):
    """Current state representation of a FarmZone entity."""

    zone_id: str
    zone_name: str
    area_sq_meters: float
    crop_key: CropTypeKey
    crop_name: str
    scientific_name: str
    growth_stage: str
    optimal_ranges: Dict[str, List[float]]
    overall_status: OverallStatus
    evaluation_count: int
    cumulative_water_liters: float
    last_updated: Optional[datetime]
    sensors: Dict[str, SensorSnapshotSchema]
