"""
Object-Oriented Domain Model for the Smart Farming Backend (Member 2).

Demonstrates core OOP pillars in contrast to Node-RED's event-driven flows:
1. Abstraction: Abstract Base Classes (Sensor, CropProfile, Actuator) via `abc.ABC`.
2. Encapsulation: Private attributes (`_attr`), `@property` accessors, invariant
   checks (`SensorValidationError`), and defensive history copies.
3. Inheritance & Polymorphism: Specialized Sensor, CropProfile, and Actuator
   subclasses overriding agronomic evaluation and control strategies without
   procedural `if/elif` type-switching.
4. Composition: `FarmZone` aggregates sensors, actuators, and a swappable
   `CropProfile` strategy object to maintain stateful agronomic context.
"""

from __future__ import annotations

import math
from abc import ABC, abstractmethod
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Deque, Dict, List, Optional, Tuple

from backend.schemas import (
    ActuatorCommandSchema,
    AlertSchema,
    ComputedAgronomicMetricsSchema,
    CropTypeKey,
    OverallStatus,
    PersistenceRecordSchema,
    SensorSnapshotSchema,
    SeverityLevel,
    TelemetryEvaluateRequest,
    TelemetryEvaluationResponse,
    ZoneSummarySchema,
)


class SensorValidationError(ValueError):
    """Raised when a sensor receives a physically impossible reading."""


@dataclass(frozen=True)
class DomainAlert:
    """Immutable value object representing an agronomic or hardware alert."""

    code: str
    severity: SeverityLevel
    category: str  # IRRIGATION | CLIMATE | NUTRIENT | HARDWARE
    message: str
    recommended_action: str


@dataclass(frozen=True)
class IrrigationRecommendation:
    """Immutable value object produced polymorphically by a CropProfile."""

    should_irrigate: bool
    duty_cycle_pct: float
    duration_seconds: int
    reason: str


@dataclass(frozen=True)
class ZoneEvaluationContext:
    """Aggregated physical snapshot passed to polymorphic Actuator controllers."""

    area_sq_meters: float
    moisture_pct: float
    moisture_trend: float
    temp_c: float
    humidity_pct: float
    vpd_kpa: float
    soil_ph: float
    ec_ms: float
    light_lux: float
    optimal_temp_max: float
    optimal_vpd_max: float
    optimal_ph_range: Tuple[float, float]
    optimal_ec_range: Tuple[float, float]
    waterlogged_lockout: bool
    irrigation_rec: IrrigationRecommendation


@dataclass(frozen=True)
class ActuatorDecision:
    """Immutable command emitted by an Actuator instance."""

    actuator_id: str
    actuator_type: str
    action: str
    is_active: bool
    duty_cycle_pct: float
    duration_seconds: int
    estimated_resource_amount: float
    resource_unit: str
    reason: str


# ============================================================================
# 1. SENSOR HIERARCHY (Abstraction, Encapsulation, Inheritance)
# ============================================================================


class Sensor(ABC):
    """
    Abstract base class representing a calibrated physical farm sensor.

    Encapsulates reading state, calibration bounds, fault status, and a bounded
    sliding-window history to compute temporal trends (rates of change).
    """

    def __init__(
        self,
        sensor_id: str,
        sensor_type: str,
        unit: str,
        min_valid: float,
        max_valid: float,
        initial_value: float,
        history_window: int = 12,
    ) -> None:
        self._sensor_id = sensor_id
        self._sensor_type = sensor_type
        self._unit = unit
        self._min_valid = min_valid
        self._max_valid = max_valid
        self._is_faulty = False
        self._history: Deque[Tuple[datetime, float]] = deque(maxlen=history_window)
        self.validate_reading(initial_value)
        self._current_value = round(float(initial_value), 2)
        self._history.append((datetime.now(timezone.utc), self._current_value))

    @property
    def sensor_id(self) -> str:
        return self._sensor_id

    @property
    def sensor_type(self) -> str:
        return self._sensor_type

    @property
    def unit(self) -> str:
        return self._unit

    @property
    def current_value(self) -> float:
        return self._current_value

    @property
    def is_faulty(self) -> bool:
        return self._is_faulty

    @property
    def reading_history(self) -> Tuple[Tuple[datetime, float], ...]:
        """Returns an immutable copy of reading history to preserve encapsulation."""
        return tuple(self._history)

    def _check_bounds(self, value: float, label: str, low: float, high: float) -> None:
        if math.isnan(value) or math.isinf(value) or not (low <= value <= high):
            raise SensorValidationError(
                f"{label} reading {value} out of physical bounds [{low}, {high}] "
                f"on sensor '{self._sensor_id}'."
            )

    @abstractmethod
    def validate_reading(self, value: float) -> None:
        """Validates raw value against physical sensor invariants."""

    @abstractmethod
    def get_secondary_metrics(self) -> Dict[str, float]:
        """Returns sensor-specific derived or multi-channel measurements."""

    def update_reading(
        self, raw_value: float, timestamp: Optional[datetime] = None
    ) -> float:
        """
        Validates and records a new sensor reading.
        Preserves prior valid state if validation fails.
        """
        self.validate_reading(raw_value)
        ts = timestamp or datetime.now(timezone.utc)
        self._current_value = round(float(raw_value), 2)
        self._is_faulty = False
        self._history.append((ts, self._current_value))
        return self._current_value

    def mark_fault(self) -> None:
        """Flags hardware/telemetry fault without overwriting last safe state."""
        self._is_faulty = True

    def get_trend_delta(self) -> float:
        """
        Calculates difference between latest value and mean of preceding window.
        Negative values on soil moisture indicate active water depletion.
        """
        if len(self._history) < 2:
            return 0.0
        previous_values = [val for _, val in list(self._history)[:-1]]
        baseline_mean = sum(previous_values) / len(previous_values)
        return round(self._current_value - baseline_mean, 2)

    def reset_state(self, initial_value: float) -> None:
        """Resets history and fault flag for deterministic testing."""
        self.validate_reading(initial_value)
        self._history.clear()
        self._current_value = round(float(initial_value), 2)
        self._is_faulty = False
        self._history.append((datetime.now(timezone.utc), self._current_value))

    def to_snapshot(self) -> SensorSnapshotSchema:
        return SensorSnapshotSchema(
            sensor_id=self._sensor_id,
            sensor_type=self._sensor_type,
            unit=self._unit,
            current_value=self._current_value,
            trend_delta=self.get_trend_delta(),
            status="FAULT" if self._is_faulty else "OK",
            secondary_metrics=self.get_secondary_metrics(),
        )


class SoilMoistureSensor(Sensor):
    """Capacitive Volumetric Water Content (VWC) soil moisture sensor."""

    def __init__(self, sensor_id: str, initial_moisture_pct: float = 58.0) -> None:
        super().__init__(
            sensor_id=sensor_id,
            sensor_type="SOIL_MOISTURE",
            unit="%",
            min_valid=0.0,
            max_valid=100.0,
            initial_value=initial_moisture_pct,
        )

    def validate_reading(self, value: float) -> None:
        self._check_bounds(value, "Soil moisture", self._min_valid, self._max_valid)

    def get_secondary_metrics(self) -> Dict[str, float]:
        return {"depletion_rate_pct": round(-min(0.0, self.get_trend_delta()), 2)}


class TemperatureHumiditySensor(Sensor):
    """
    Dual-channel thermo-hygrometer that encapsulates ambient temperature,
    relative humidity, and atmospheric Vapor Pressure Deficit (VPD) physics.
    """

    def __init__(
        self,
        sensor_id: str,
        initial_temp_c: float = 27.5,
        initial_humidity_pct: float = 70.0,
    ) -> None:
        self._relative_humidity_pct = 70.0
        super().__init__(
            sensor_id=sensor_id,
            sensor_type="TEMP_HUMIDITY",
            unit="C",
            min_valid=-10.0,
            max_valid=65.0,
            initial_value=initial_temp_c,
        )
        self._validate_humidity(initial_humidity_pct)
        self._relative_humidity_pct = round(float(initial_humidity_pct), 2)

    @property
    def relative_humidity_pct(self) -> float:
        return self._relative_humidity_pct

    def validate_reading(self, value: float) -> None:
        self._check_bounds(value, "Ambient temperature", self._min_valid, self._max_valid)

    def _validate_humidity(self, humidity_pct: float) -> None:
        self._check_bounds(humidity_pct, "Relative humidity", 0.0, 100.0)

    def update_climate(
        self,
        temp_c: float,
        humidity_pct: float,
        timestamp: Optional[datetime] = None,
    ) -> Tuple[float, float]:
        """Atomically validates both channels before mutating internal state."""
        self.validate_reading(temp_c)
        self._validate_humidity(humidity_pct)
        self.update_reading(temp_c, timestamp=timestamp)
        self._relative_humidity_pct = round(float(humidity_pct), 2)
        return self._current_value, self._relative_humidity_pct

    def calculate_vpd_kpa(self) -> float:
        """
        Computes Vapor Pressure Deficit (kPa) via the Tetens equation:
        SVP = 0.61078 * exp((17.27 * T) / (T + 237.3))
        VPD = SVP * (1 - RH / 100)
        """
        temp = self._current_value
        rh = self._relative_humidity_pct
        svp_kpa = 0.61078 * math.exp((17.27 * temp) / (temp + 237.3))
        avp_kpa = svp_kpa * (rh / 100.0)
        return round(max(0.0, svp_kpa - avp_kpa), 3)

    def get_secondary_metrics(self) -> Dict[str, float]:
        return {
            "relative_humidity_pct": self._relative_humidity_pct,
            "vpd_kpa": self.calculate_vpd_kpa(),
        }


class SoilPhNutrientSensor(Sensor):
    """Electrochemical probe measuring substrate pH and Electrical Conductivity (EC)."""

    def __init__(
        self,
        sensor_id: str,
        initial_ph: float = 6.2,
        initial_ec_ms: float = 1.8,
    ) -> None:
        self._ec_ms = 1.8
        super().__init__(
            sensor_id=sensor_id,
            sensor_type="SOIL_PH_EC",
            unit="pH",
            min_valid=0.0,
            max_valid=14.0,
            initial_value=initial_ph,
        )
        self._validate_ec(initial_ec_ms)
        self._ec_ms = round(float(initial_ec_ms), 2)

    @property
    def electrical_conductivity_ms(self) -> float:
        return self._ec_ms

    def validate_reading(self, value: float) -> None:
        self._check_bounds(value, "Soil pH", self._min_valid, self._max_valid)

    def _validate_ec(self, ec_ms: float) -> None:
        self._check_bounds(ec_ms, "Electrical conductivity", 0.0, 15.0)

    def update_chemistry(
        self,
        ph: float,
        ec_ms: float,
        timestamp: Optional[datetime] = None,
    ) -> Tuple[float, float]:
        """Atomically validates pH and EC before updating internal state."""
        self.validate_reading(ph)
        self._validate_ec(ec_ms)
        self.update_reading(ph, timestamp=timestamp)
        self._ec_ms = round(float(ec_ms), 2)
        return self._current_value, self._ec_ms

    def get_secondary_metrics(self) -> Dict[str, float]:
        return {"electrical_conductivity_ms": self._ec_ms}


class LightIntensitySensor(Sensor):
    """Photometric irradiance sensor measuring Lux and estimating PAR."""

    def __init__(self, sensor_id: str, initial_lux: float = 24000.0) -> None:
        super().__init__(
            sensor_id=sensor_id,
            sensor_type="LIGHT_LUX",
            unit="lx",
            min_valid=0.0,
            max_valid=150000.0,
            initial_value=initial_lux,
        )

    def validate_reading(self, value: float) -> None:
        self._check_bounds(value, "Light intensity", self._min_valid, self._max_valid)

    def get_secondary_metrics(self) -> Dict[str, float]:
        # Approximate sunlight conversion factor: ~0.0185 umol/m^2/s per Lux
        return {"estimated_par_umol": round(self._current_value * 0.0185, 1)}


# ============================================================================
# 2. CROP PROFILE HIERARCHY (Abstraction, Inheritance, Runtime Polymorphism)
# ============================================================================


class CropProfile(ABC):
    """
    Abstract agronomic model defining crop-specific thresholds and decision logic.

    Subclasses override `evaluate_irrigation`, `evaluate_climate_and_nutrients`,
    and `is_waterlogged` so `FarmZone` can evaluate diverse crops polymorphically.
    """

    def __init__(
        self,
        crop_key: CropTypeKey,
        crop_name: str,
        scientific_name: str,
        growth_stage: str,
        optimal_moisture: Tuple[float, float],
        optimal_temp: Tuple[float, float],
        optimal_vpd: Tuple[float, float],
        optimal_ph: Tuple[float, float],
        optimal_ec: Tuple[float, float],
    ) -> None:
        self._crop_key = crop_key
        self._crop_name = crop_name
        self._scientific_name = scientific_name
        self._growth_stage = ""
        self.growth_stage = growth_stage
        self._optimal_moisture = optimal_moisture
        self._optimal_temp = optimal_temp
        self._optimal_vpd = optimal_vpd
        self._optimal_ph = optimal_ph
        self._optimal_ec = optimal_ec

    @property
    def crop_key(self) -> CropTypeKey:
        return self._crop_key

    @property
    def crop_name(self) -> str:
        return self._crop_name

    @property
    def scientific_name(self) -> str:
        return self._scientific_name

    @property
    def growth_stage(self) -> str:
        return self._growth_stage

    @growth_stage.setter
    def growth_stage(self, stage: str) -> None:
        cleaned = stage.strip().lower()
        if not cleaned:
            raise ValueError("Growth stage cannot be empty.")
        self._growth_stage = cleaned

    @property
    def optimal_moisture(self) -> Tuple[float, float]:
        return self._optimal_moisture

    @property
    def optimal_temp(self) -> Tuple[float, float]:
        return self._optimal_temp

    @property
    def optimal_vpd(self) -> Tuple[float, float]:
        return self._optimal_vpd

    @property
    def optimal_ph(self) -> Tuple[float, float]:
        return self._optimal_ph

    @property
    def optimal_ec(self) -> Tuple[float, float]:
        return self._optimal_ec

    def get_optimal_ranges_dict(self) -> Dict[str, List[float]]:
        return {
            "soil_moisture_pct": list(self._optimal_moisture),
            "ambient_temp_c": list(self._optimal_temp),
            "vpd_kpa": list(self._optimal_vpd),
            "soil_ph": list(self._optimal_ph),
            "ec_ms": list(self._optimal_ec),
        }

    @abstractmethod
    def evaluate_irrigation(
        self,
        moisture_pct: float,
        moisture_trend: float,
        vpd_kpa: float,
        light_lux: float,
    ) -> IrrigationRecommendation:
        """Determines crop-specific irrigation duty cycle and duration."""

    @abstractmethod
    def evaluate_climate_and_nutrients(
        self,
        moisture_pct: float,
        temp_c: float,
        humidity_pct: float,
        vpd_kpa: float,
        ph: float,
        ec_ms: float,
        light_lux: float,
    ) -> List[DomainAlert]:
        """Generates crop-specific climate, root-zone, and fertigation alerts."""

    @abstractmethod
    def is_waterlogged(self, moisture_pct: float) -> bool:
        """Returns True if soil moisture exceeds crop root-oxygen safety ceiling."""

    def _extra_health_penalty(
        self, moisture_pct: float, temp_c: float, vpd_kpa: float, ph: float, ec_ms: float
    ) -> float:
        """Hook method for subclass-specific health deductions (Template Method)."""
        return 0.0

    @staticmethod
    def _range_penalty(
        value: float, bounds: Tuple[float, float], weight_per_unit: float
    ) -> float:
        low, high = bounds
        if value < low:
            return (low - value) * weight_per_unit
        if value > high:
            return (value - high) * weight_per_unit
        return 0.0

    def calculate_health_index(
        self,
        moisture_pct: float,
        temp_c: float,
        vpd_kpa: float,
        ph: float,
        ec_ms: float,
    ) -> float:
        """
        Template method computing a composite 0-100 agronomic health index
        combining baseline range deviations with polymorphic crop stress hooks.
        """
        penalty = 0.0
        penalty += self._range_penalty(moisture_pct, self._optimal_moisture, 1.8)
        penalty += self._range_penalty(temp_c, self._optimal_temp, 3.2)
        penalty += self._range_penalty(vpd_kpa, self._optimal_vpd, 18.0)
        penalty += self._range_penalty(ph, self._optimal_ph, 16.0)
        penalty += self._range_penalty(ec_ms, self._optimal_ec, 12.0)
        penalty += self._extra_health_penalty(moisture_pct, temp_c, vpd_kpa, ph, ec_ms)
        return round(max(0.0, min(100.0, 100.0 - penalty)), 1)


class LeafyGreenCrop(CropProfile):
    """
    Greenhouse Leafy Greens (Butterhead Lettuce / Pak Choy).

    Characteristics: Shallow root zone, high transpiration sensitivity, prone to
    leaf tip-burn and premature bolting under high VPD (> 1.1 kPa) or heat (> 28 C).
    Requires frequent, gentle pulse irrigation.
    """

    def __init__(self, growth_stage: str = "vegetative") -> None:
        super().__init__(
            crop_key="leafy_lettuce",
            crop_name="Butterhead Lettuce",
            scientific_name="Lactuca sativa",
            growth_stage=growth_stage,
            optimal_moisture=(58.0, 76.0),
            optimal_temp=(18.0, 26.0),
            optimal_vpd=(0.45, 0.90),
            optimal_ph=(5.8, 6.5),
            optimal_ec=(1.2, 2.0),
        )

    def is_waterlogged(self, moisture_pct: float) -> bool:
        return moisture_pct > 85.0

    def evaluate_irrigation(
        self,
        moisture_pct: float,
        moisture_trend: float,
        vpd_kpa: float,
        light_lux: float,
    ) -> IrrigationRecommendation:
        if self.is_waterlogged(moisture_pct):
            return IrrigationRecommendation(
                should_irrigate=False,
                duty_cycle_pct=0.0,
                duration_seconds=0,
                reason="Root substrate saturated (>85%); irrigation locked out.",
            )

        low_target, _ = self._optimal_moisture
        if moisture_pct < 45.0:
            return IrrigationRecommendation(
                should_irrigate=True,
                duty_cycle_pct=85.0,
                duration_seconds=240,
                reason=(
                    f"Severe shallow-root moisture deficit ({moisture_pct:.1f}% < 45.0%) "
                    "for Leafy Lettuce."
                ),
            )

        # Polymorphic rule: proactive pulse irrigation under high VPD + strong light
        if moisture_pct < low_target or (
            moisture_pct < 62.0 and vpd_kpa > 1.05 and light_lux > 30000.0
        ):
            duration = 150 if moisture_trend >= -2.0 else 190
            return IrrigationRecommendation(
                should_irrigate=True,
                duty_cycle_pct=60.0,
                duration_seconds=duration,
                reason=(
                    f"Proactive shallow-root pulse irrigation (moisture={moisture_pct:.1f}%, "
                    f"VPD={vpd_kpa:.2f} kPa) to prevent lettuce tip-burn."
                ),
            )

        return IrrigationRecommendation(
            should_irrigate=False,
            duty_cycle_pct=0.0,
            duration_seconds=0,
            reason=f"Moisture ({moisture_pct:.1f}%) within optimal lettuce band.",
        )

    def evaluate_climate_and_nutrients(
        self,
        moisture_pct: float,
        temp_c: float,
        humidity_pct: float,
        vpd_kpa: float,
        ph: float,
        ec_ms: float,
        light_lux: float,
    ) -> List[DomainAlert]:
        alerts: List[DomainAlert] = []
        if temp_c > 29.0 or vpd_kpa > 1.25:
            alerts.append(
                DomainAlert(
                    code="LETTUCE_BOLTING_TIPBURN_RISK",
                    severity="CRITICAL" if temp_c > 32.0 else "WARNING",
                    category="CLIMATE",
                    message=(
                        f"High heat/VPD stress ({temp_c:.1f} C, {vpd_kpa:.2f} kPa) "
                        "risks premature bolting and calcium tip-burn in Butterhead Lettuce."
                    ),
                    recommended_action="Activate micro-mist cooling and deploy shade cloth.",
                )
            )
        if ph < 5.5 or ph > 6.8:
            alerts.append(
                DomainAlert(
                    code="PH_NUTRIENT_DRIFT",
                    severity="WARNING",
                    category="NUTRIENT",
                    message=f"Substrate pH {ph:.2f} outside lettuce target [5.8, 6.5].",
                    recommended_action="Buffer nutrient reservoir toward pH 6.1.",
                )
            )
        if ec_ms < 1.0 or ec_ms > 2.4:
            alerts.append(
                DomainAlert(
                    code="EC_CONCENTRATION_IMBALANCE",
                    severity="WARNING",
                    category="NUTRIENT",
                    message=f"Nutrient EC {ec_ms:.2f} mS/cm outside lettuce range [1.2, 2.0].",
                    recommended_action=(
                        "Dose A/B hydroponic solution."
                        if ec_ms < 1.0
                        else "Dilute feed line with fresh water."
                    ),
                )
            )
        return alerts

    def _extra_health_penalty(
        self, moisture_pct: float, temp_c: float, vpd_kpa: float, ph: float, ec_ms: float
    ) -> float:
        # Lettuce degrades sharply when heat > 30 C
        return 10.0 if temp_c > 30.0 else 0.0


class ChiliFertigationCrop(CropProfile):
    """
    Malaysian Lowland Chili Fertigation (Cili Kulai / Capsicum annuum).

    Characteristics: Heat-tolerant fruiting crop with deeper roots, high nutrient
    EC demand during flowering/fruiting (2.0 - 3.2 mS/cm), and susceptibility to
    Blossom-End Rot when low soil moisture coincides with high salinity (EC) or low pH.
    """

    def __init__(self, growth_stage: str = "fruiting") -> None:
        super().__init__(
            crop_key="chili_fertigation",
            crop_name="Cili Kulai (Fertigation Chili)",
            scientific_name="Capsicum annuum",
            growth_stage=growth_stage,
            optimal_moisture=(45.0, 68.0),
            optimal_temp=(22.0, 32.0),
            optimal_vpd=(0.75, 1.35),
            optimal_ph=(6.0, 6.8),
            optimal_ec=(2.0, 3.2),
        )

    def is_waterlogged(self, moisture_pct: float) -> bool:
        return moisture_pct > 78.0

    def evaluate_irrigation(
        self,
        moisture_pct: float,
        moisture_trend: float,
        vpd_kpa: float,
        light_lux: float,
    ) -> IrrigationRecommendation:
        if self.is_waterlogged(moisture_pct):
            return IrrigationRecommendation(
                should_irrigate=False,
                duty_cycle_pct=0.0,
                duration_seconds=0,
                reason="Coco-peat media saturated (>78%); preventing chili root hypoxia.",
            )

        # Controlled deficit threshold during fruiting boosts capsaicin & fruit set
        trigger_threshold = 43.0 if self._growth_stage == "fruiting" else 47.0

        if moisture_pct < 34.0:
            return IrrigationRecommendation(
                should_irrigate=True,
                duty_cycle_pct=95.0,
                duration_seconds=360,
                reason=(
                    f"Critical root-zone drought ({moisture_pct:.1f}%) in Cili Kulai plot; "
                    "deep drip cycle triggered."
                ),
            )

        if moisture_pct < trigger_threshold or (
            moisture_pct < 48.0 and moisture_trend <= -3.5 and vpd_kpa > 1.4
        ):
            return IrrigationRecommendation(
                should_irrigate=True,
                duty_cycle_pct=75.0,
                duration_seconds=260,
                reason=(
                    f"Scheduled drip fertigation cycle for {self._growth_stage} chili "
                    f"(moisture={moisture_pct:.1f}%, trend={moisture_trend:+.1f}%)."
                ),
            )

        return IrrigationRecommendation(
            should_irrigate=False,
            duty_cycle_pct=0.0,
            duration_seconds=0,
            reason=(
                f"Moisture ({moisture_pct:.1f}%) satisfies controlled deficit strategy "
                f"for {self._growth_stage} chili."
            ),
        )

    def evaluate_climate_and_nutrients(
        self,
        moisture_pct: float,
        temp_c: float,
        humidity_pct: float,
        vpd_kpa: float,
        ph: float,
        ec_ms: float,
        light_lux: float,
    ) -> List[DomainAlert]:
        alerts: List[DomainAlert] = []
        # Polymorphic compound rule: Blossom-End Rot (calcium uptake lockout)
        if moisture_pct < 42.0 and (ec_ms > 3.3 or ph < 5.6):
            alerts.append(
                DomainAlert(
                    code="CHILI_BLOSSOM_END_ROT_LOCKOUT",
                    severity="CRITICAL",
                    category="NUTRIENT",
                    message=(
                        f"Low moisture ({moisture_pct:.1f}%) combined with pH={ph:.2f}/EC={ec_ms:.2f} "
                        "inhibits calcium transport, causing Chili Blossom-End Rot."
                    ),
                    recommended_action="Flush drip lines with clean water and apply Cal-Mag buffer.",
                )
            )
        elif ec_ms < 1.8:
            alerts.append(
                DomainAlert(
                    code="FERTIGATION_EC_DEFICIT",
                    severity="WARNING",
                    category="NUTRIENT",
                    message=(
                        f"EC ({ec_ms:.2f} mS/cm) below Cili Kulai {self._growth_stage} target [2.0, 3.2]."
                    ),
                    recommended_action="Inject concentrated A/B fertigation stock during drip cycle.",
                )
            )

        if temp_c > 35.0 or vpd_kpa > 1.75:
            alerts.append(
                DomainAlert(
                    code="FLOWER_ABORTION_HEAT_STRESS",
                    severity="CRITICAL" if temp_c > 37.0 else "WARNING",
                    category="CLIMATE",
                    message=(
                        f"Extreme canopy heat ({temp_c:.1f} C, VPD {vpd_kpa:.2f} kPa) "
                        "risks chili blossom drop."
                    ),
                    recommended_action="Run evaporative misting bursts to lower canopy VPD.",
                )
            )
        if self.is_waterlogged(moisture_pct):
            alerts.append(
                DomainAlert(
                    code="COCOPEAT_OVERWATERING",
                    severity="WARNING",
                    category="IRRIGATION",
                    message=f"Polybag moisture ({moisture_pct:.1f}%) exceeds drainage threshold.",
                    recommended_action="Suspend drip schedule and inspect emitter solenoids.",
                )
            )
        return alerts


class DurianSaplingCrop(CropProfile):
    """
    Tropical Orchard Nursery (Musang King Durian Sapling / Durio zibethinus).

    Characteristics: Thrives in warm humid microclimates, but is acutely
    vulnerable to *Phytophthora palmivora* root/stem rot when soil moisture
    exceeds 74%. Prioritizes strict drainage safety over aggressive watering.
    """

    def __init__(self, growth_stage: str = "seedling") -> None:
        super().__init__(
            crop_key="durian_sapling",
            crop_name="Musang King Durian Sapling",
            scientific_name="Durio zibethinus",
            growth_stage=growth_stage,
            optimal_moisture=(50.0, 68.0),
            optimal_temp=(24.0, 33.0),
            optimal_vpd=(0.50, 1.15),
            optimal_ph=(5.5, 6.5),
            optimal_ec=(1.0, 1.8),
        )

    def is_waterlogged(self, moisture_pct: float) -> bool:
        return moisture_pct > 74.0

    def evaluate_irrigation(
        self,
        moisture_pct: float,
        moisture_trend: float,
        vpd_kpa: float,
        light_lux: float,
    ) -> IrrigationRecommendation:
        if self.is_waterlogged(moisture_pct):
            return IrrigationRecommendation(
                should_irrigate=False,
                duty_cycle_pct=0.0,
                duration_seconds=0,
                reason=(
                    f"CRITICAL Phytophthora prevention lockout: soil moisture {moisture_pct:.1f}% "
                    "exceeds 74.0% safety ceiling for Musang King saplings."
                ),
            )

        # Suppress irrigation near upper bound if soil isn't draining
        if moisture_pct > 64.0 and moisture_trend >= 0.0:
            return IrrigationRecommendation(
                should_irrigate=False,
                duty_cycle_pct=0.0,
                duration_seconds=0,
                reason="Drainage protection hold: sufficient root moisture with non-declining trend.",
            )

        if moisture_pct < 48.0:
            duty = 70.0 if moisture_pct >= 38.0 else 90.0
            duration = 200 if moisture_pct >= 38.0 else 300
            return IrrigationRecommendation(
                should_irrigate=True,
                duty_cycle_pct=duty,
                duration_seconds=duration,
                reason=(
                    f"Durian nursery root-ball moisture ({moisture_pct:.1f}%) below 48% threshold."
                ),
            )

        return IrrigationRecommendation(
            should_irrigate=False,
            duty_cycle_pct=0.0,
            duration_seconds=0,
            reason=f"Well-aerated root moisture ({moisture_pct:.1f}%) optimal for Durian sapling.",
        )

    def evaluate_climate_and_nutrients(
        self,
        moisture_pct: float,
        temp_c: float,
        humidity_pct: float,
        vpd_kpa: float,
        ph: float,
        ec_ms: float,
        light_lux: float,
    ) -> List[DomainAlert]:
        alerts: List[DomainAlert] = []
        if self.is_waterlogged(moisture_pct):
            alerts.append(
                DomainAlert(
                    code="PHYTOPHTHORA_WATERLOGGING_RISK",
                    severity="CRITICAL",
                    category="IRRIGATION",
                    message=(
                        f"Waterlogged soil ({moisture_pct:.1f}% > 74.0%) creates severe "
                        "Phytophthora root-rot risk for Musang King saplings."
                    ),
                    recommended_action="Halt all irrigation immediately and open drainage trenches.",
                )
            )
        if humidity_pct < 55.0 or vpd_kpa > 1.40:
            alerts.append(
                DomainAlert(
                    code="SAPLING_LEAF_SCORCH_DRY_AIR",
                    severity="WARNING",
                    category="CLIMATE",
                    message=(
                        f"Low ambient humidity ({humidity_pct:.1f}%, VPD {vpd_kpa:.2f} kPa) "
                        "risks juvenile durian leaf-margin scorch."
                    ),
                    recommended_action="Run brief canopy humidification mist if soil is not waterlogged.",
                )
            )
        if ec_ms > 2.1:
            alerts.append(
                DomainAlert(
                    code="SAPLING_FERTILIZER_BURN_RISK",
                    severity="CRITICAL" if ec_ms > 2.8 else "WARNING",
                    category="NUTRIENT",
                    message=(
                        f"Soil EC ({ec_ms:.2f} mS/cm) too concentrated for sensitive durian roots."
                    ),
                    recommended_action="Suspend nutrient dosing; apply low-EC organic humate only.",
                )
            )
        if ph < 5.2 or ph > 6.8:
            alerts.append(
                DomainAlert(
                    code="SOIL_PH_OUT_OF_BAND",
                    severity="WARNING",
                    category="NUTRIENT",
                    message=f"Soil pH {ph:.2f} outside Musang King target [5.5, 6.5].",
                    recommended_action=(
                        "Apply dolomitic lime top-dressing."
                        if ph < 5.2
                        else "Amend with elemental sulfur / peat."
                    ),
                )
            )
        return alerts

    def _extra_health_penalty(
        self, moisture_pct: float, temp_c: float, vpd_kpa: float, ph: float, ec_ms: float
    ) -> float:
        # Heavy health penalty when waterlogged due to fungal root rot hazard
        return 18.0 if moisture_pct > 76.0 else 0.0


def create_crop_profile(
    crop_key: CropTypeKey, growth_stage: Optional[str] = None
) -> CropProfile:
    """Factory function instantiating the requested polymorphic CropProfile."""
    registry = {
        "leafy_lettuce": (LeafyGreenCrop, "vegetative"),
        "chili_fertigation": (ChiliFertigationCrop, "fruiting"),
        "durian_sapling": (DurianSaplingCrop, "seedling"),
    }
    if crop_key not in registry:
        raise ValueError(f"Unsupported crop_key '{crop_key}'.")
    cls, default_stage = registry[crop_key]
    return cls(growth_stage=growth_stage or default_stage)


# ============================================================================
# 3. ACTUATOR HIERARCHY (Abstraction, Encapsulation, Polymorphic Control)
# ============================================================================


class Actuator(ABC):
    """Abstract base class for controllable physical farm actuators."""

    def __init__(self, actuator_id: str, actuator_type: str) -> None:
        self._actuator_id = actuator_id
        self._actuator_type = actuator_type
        self._is_active = False
        self._duty_cycle_pct = 0.0

    @property
    def actuator_id(self) -> str:
        return self._actuator_id

    @property
    def actuator_type(self) -> str:
        return self._actuator_type

    @property
    def is_active(self) -> bool:
        return self._is_active

    @property
    def duty_cycle_pct(self) -> float:
        return self._duty_cycle_pct

    @duty_cycle_pct.setter
    def duty_cycle_pct(self, value: float) -> None:
        if not (0.0 <= value <= 100.0):
            raise ValueError(f"Actuator duty cycle must be in [0, 100], got {value}.")
        self._duty_cycle_pct = round(float(value), 1)
        self._is_active = self._duty_cycle_pct > 0.0

    def reset_actuator(self) -> None:
        self.duty_cycle_pct = 0.0

    @abstractmethod
    def determine_command(self, ctx: ZoneEvaluationContext) -> ActuatorDecision:
        """Computes next control command from the current zone evaluation context."""


class DripIrrigationValve(Actuator):
    """Precision solenoid drip valve estimating dispensed water volume in Liters."""

    def __init__(self, actuator_id: str, max_flow_lpm_per_100sqm: float = 18.0) -> None:
        super().__init__(actuator_id=actuator_id, actuator_type="DRIP_IRRIGATION")
        self._max_flow_lpm_per_100sqm = max_flow_lpm_per_100sqm

    def determine_command(self, ctx: ZoneEvaluationContext) -> ActuatorDecision:
        rec = ctx.irrigation_rec
        if ctx.waterlogged_lockout or not rec.should_irrigate:
            self.duty_cycle_pct = 0.0
            return ActuatorDecision(
                actuator_id=self._actuator_id,
                actuator_type=self._actuator_type,
                action="VALVE_CLOSED",
                is_active=False,
                duty_cycle_pct=0.0,
                duration_seconds=0,
                estimated_resource_amount=0.0,
                resource_unit="L",
                reason=rec.reason,
            )

        self.duty_cycle_pct = rec.duty_cycle_pct
        area_factor = ctx.area_sq_meters / 100.0
        liters = (
            self._max_flow_lpm_per_100sqm
            * area_factor
            * (self._duty_cycle_pct / 100.0)
            * (rec.duration_seconds / 60.0)
        )
        return ActuatorDecision(
            actuator_id=self._actuator_id,
            actuator_type=self._actuator_type,
            action="IRRIGATE",
            is_active=True,
            duty_cycle_pct=self._duty_cycle_pct,
            duration_seconds=rec.duration_seconds,
            estimated_resource_amount=round(liters, 2),
            resource_unit="L",
            reason=rec.reason,
        )


class MicroMistCooler(Actuator):
    """Canopy micro-misting & circulation fan controller moderating VPD and heat."""

    def __init__(self, actuator_id: str) -> None:
        super().__init__(actuator_id=actuator_id, actuator_type="MICRO_MIST_COOLER")

    def determine_command(self, ctx: ZoneEvaluationContext) -> ActuatorDecision:
        # Interlock: avoid adding moisture via misting if root zone is waterlogged
        if ctx.waterlogged_lockout:
            if ctx.temp_c > ctx.optimal_temp_max + 2.0:
                self.duty_cycle_pct = 70.0
                return ActuatorDecision(
                    actuator_id=self._actuator_id,
                    actuator_type=self._actuator_type,
                    action="VENTILATE_DRY_ONLY",
                    is_active=True,
                    duty_cycle_pct=70.0,
                    duration_seconds=180,
                    estimated_resource_amount=0.0,
                    resource_unit="L",
                    reason="High temperature while soil is waterlogged; running fans without mist.",
                )
            self.duty_cycle_pct = 0.0
            return ActuatorDecision(
                actuator_id=self._actuator_id,
                actuator_type=self._actuator_type,
                action="STANDBY",
                is_active=False,
                duty_cycle_pct=0.0,
                duration_seconds=0,
                estimated_resource_amount=0.0,
                resource_unit="L",
                reason="Misting suppressed due to soil waterlogging safety interlock.",
            )

        if ctx.vpd_kpa > ctx.optimal_vpd_max + 0.25 or ctx.temp_c > ctx.optimal_temp_max + 2.0:
            severe = ctx.vpd_kpa > ctx.optimal_vpd_max + 0.55 or ctx.temp_c > ctx.optimal_temp_max + 4.5
            self.duty_cycle_pct = 90.0 if severe else 65.0
            duration = 120 if severe else 75
            mist_liters = round((ctx.area_sq_meters / 100.0) * 1.4 * (duration / 60.0), 2)
            return ActuatorDecision(
                actuator_id=self._actuator_id,
                actuator_type=self._actuator_type,
                action="MIST_COOLING_ON",
                is_active=True,
                duty_cycle_pct=self._duty_cycle_pct,
                duration_seconds=duration,
                estimated_resource_amount=mist_liters,
                resource_unit="L",
                reason=(
                    f"Active canopy VPD/heat moderation (temp={ctx.temp_c:.1f} C, "
                    f"VPD={ctx.vpd_kpa:.2f} kPa > {ctx.optimal_vpd_max:.2f} kPa)."
                ),
            )

        self.duty_cycle_pct = 0.0
        return ActuatorDecision(
            actuator_id=self._actuator_id,
            actuator_type=self._actuator_type,
            action="STANDBY",
            is_active=False,
            duty_cycle_pct=0.0,
            duration_seconds=0,
            estimated_resource_amount=0.0,
            resource_unit="L",
            reason="Canopy microclimate within acceptable VPD and thermal bounds.",
        )


class FertigationNutrientDoser(Actuator):
    """Peristaltic nutrient & pH buffer dosing pump controller."""

    def __init__(self, actuator_id: str) -> None:
        super().__init__(actuator_id=actuator_id, actuator_type="FERTIGATION_DOSER")

    def determine_command(self, ctx: ZoneEvaluationContext) -> ActuatorDecision:
        ec_low, ec_high = ctx.optimal_ec_range
        ph_low, ph_high = ctx.optimal_ph_range

        if ctx.waterlogged_lockout:
            self.duty_cycle_pct = 0.0
            return ActuatorDecision(
                actuator_id=self._actuator_id,
                actuator_type=self._actuator_type,
                action="STANDBY",
                is_active=False,
                duty_cycle_pct=0.0,
                duration_seconds=0,
                estimated_resource_amount=0.0,
                resource_unit="mL",
                reason="Liquid dosing suspended while soil drainage lockout is active.",
            )

        if ctx.ec_ms < ec_low - 0.15:
            deficit = ec_low - ctx.ec_ms
            self.duty_cycle_pct = min(100.0, round(40.0 + deficit * 35.0, 1))
            dose_ml = round(deficit * (ctx.area_sq_meters * 0.45), 1)
            return ActuatorDecision(
                actuator_id=self._actuator_id,
                actuator_type=self._actuator_type,
                action="DOSE_AB_NUTRIENTS",
                is_active=True,
                duty_cycle_pct=self._duty_cycle_pct,
                duration_seconds=45,
                estimated_resource_amount=dose_ml,
                resource_unit="mL",
                reason=(
                    f"Soil EC ({ctx.ec_ms:.2f} mS/cm) below crop target {ec_low:.2f} mS/cm."
                ),
            )

        if ctx.soil_ph < ph_low - 0.25 or ctx.soil_ph > ph_high + 0.25:
            action = "DOSE_PH_UP_BUFFER" if ctx.soil_ph < ph_low else "DOSE_PH_DOWN_BUFFER"
            deviation = (ph_low - ctx.soil_ph) if ctx.soil_ph < ph_low else (ctx.soil_ph - ph_high)
            self.duty_cycle_pct = min(85.0, round(35.0 + deviation * 30.0, 1))
            dose_ml = round(deviation * (ctx.area_sq_meters * 0.25), 1)
            return ActuatorDecision(
                actuator_id=self._actuator_id,
                actuator_type=self._actuator_type,
                action=action,
                is_active=True,
                duty_cycle_pct=self._duty_cycle_pct,
                duration_seconds=30,
                estimated_resource_amount=dose_ml,
                resource_unit="mL",
                reason=(
                    f"Soil pH ({ctx.soil_ph:.2f}) drifted outside [{ph_low:.1f}, {ph_high:.1f}]."
                ),
            )

        self.duty_cycle_pct = 0.0
        return ActuatorDecision(
            actuator_id=self._actuator_id,
            actuator_type=self._actuator_type,
            action="STANDBY",
            is_active=False,
            duty_cycle_pct=0.0,
            duration_seconds=0,
            estimated_resource_amount=0.0,
            resource_unit="mL",
            reason="Substrate EC and pH within optimal crop fertility window.",
        )


# ============================================================================
# 4. COMPOSITE ENTITY: FARM ZONE (Composition & Stateful Orchestration)
# ============================================================================


class FarmZone:
    """
    Composite domain entity representing an instrumented Smart Farm Zone.

    Composes:
    - Multiple specialized `Sensor` objects
    - One polymorphic `CropProfile` object (swappable at runtime)
    - Multiple specialized `Actuator` objects
    """

    def __init__(
        self,
        zone_id: str,
        zone_name: str,
        area_sq_meters: float,
        crop_profile: CropProfile,
    ) -> None:
        self._zone_id = zone_id
        self._zone_name = zone_name
        self._area_sq_meters = float(area_sq_meters)
        self._crop_profile = crop_profile

        # Encapsulated sensor suite
        self._moisture_sensor = SoilMoistureSensor(
            sensor_id=f"{zone_id}-moisture",
            initial_moisture_pct=sum(crop_profile.optimal_moisture) / 2.0,
        )
        self._climate_sensor = TemperatureHumiditySensor(
            sensor_id=f"{zone_id}-climate",
            initial_temp_c=sum(crop_profile.optimal_temp) / 2.0,
            initial_humidity_pct=70.0,
        )
        self._chemistry_sensor = SoilPhNutrientSensor(
            sensor_id=f"{zone_id}-ph-ec",
            initial_ph=sum(crop_profile.optimal_ph) / 2.0,
            initial_ec_ms=sum(crop_profile.optimal_ec) / 2.0,
        )
        self._light_sensor = LightIntensitySensor(
            sensor_id=f"{zone_id}-light",
            initial_lux=26000.0,
        )

        # Encapsulated actuator suite
        self._actuators: List[Actuator] = [
            DripIrrigationValve(actuator_id=f"{zone_id}-drip-valve"),
            MicroMistCooler(actuator_id=f"{zone_id}-mist-cooler"),
            FertigationNutrientDoser(actuator_id=f"{zone_id}-nutrient-doser"),
        ]

        self._evaluation_count = 0
        self._cumulative_water_liters = 0.0
        self._last_updated: Optional[datetime] = None
        self._overall_status: OverallStatus = "OPTIMAL"

    @property
    def zone_id(self) -> str:
        return self._zone_id

    @property
    def zone_name(self) -> str:
        return self._zone_name

    @property
    def area_sq_meters(self) -> float:
        return self._area_sq_meters

    @property
    def crop_profile(self) -> CropProfile:
        return self._crop_profile

    def set_crop_profile(self, new_profile: CropProfile) -> None:
        """Dynamically swaps the polymorphic CropProfile strategy at runtime."""
        self._crop_profile = new_profile

    def reset_zone(self) -> None:
        """Resets sensors, actuators, and counters to clean baseline values."""
        self._moisture_sensor.reset_state(sum(self._crop_profile.optimal_moisture) / 2.0)
        self._climate_sensor.reset_state(sum(self._crop_profile.optimal_temp) / 2.0)
        self._climate_sensor.update_climate(
            sum(self._crop_profile.optimal_temp) / 2.0, 70.0
        )
        self._chemistry_sensor.reset_state(sum(self._crop_profile.optimal_ph) / 2.0)
        self._chemistry_sensor.update_chemistry(
            sum(self._crop_profile.optimal_ph) / 2.0,
            sum(self._crop_profile.optimal_ec) / 2.0,
        )
        self._light_sensor.reset_state(26000.0)
        for actuator in self._actuators:
            actuator.reset_actuator()
        self._evaluation_count = 0
        self._cumulative_water_liters = 0.0
        self._last_updated = None
        self._overall_status = "OPTIMAL"

    def get_sensor_map(self) -> Dict[str, Sensor]:
        return {
            "soil_moisture": self._moisture_sensor,
            "temp_humidity": self._climate_sensor,
            "soil_ph_ec": self._chemistry_sensor,
            "light_intensity": self._light_sensor,
        }

    @staticmethod
    def _classify_et_stress(
        vpd_kpa: float, light_lux: float
    ) -> str:
        if vpd_kpa >= 1.65 or (vpd_kpa >= 1.35 and light_lux > 55000.0):
            return "EXTREME"
        if vpd_kpa >= 1.20:
            return "HIGH"
        if vpd_kpa >= 0.70:
            return "MODERATE"
        return "LOW"

    def process_telemetry(
        self, request: TelemetryEvaluateRequest
    ) -> TelemetryEvaluationResponse:
        """
        Ingests raw telemetry from Node-RED, updates encapsulated Sensor states
        (isolating hardware faults safely), executes polymorphic CropProfile and
        Actuator decisions, and returns the structured JSON response contract.
        """
        eval_ts = request.timestamp or datetime.now(timezone.utc)
        readings = request.readings
        alerts: List[DomainAlert] = []

        # 1. Update each encapsulated sensor with physical boundary protection
        try:
            self._moisture_sensor.update_reading(
                readings.soil_moisture_pct, timestamp=eval_ts
            )
        except SensorValidationError as exc:
            self._moisture_sensor.mark_fault()
            alerts.append(
                DomainAlert(
                    code="SENSOR_FAULT_SOIL_MOISTURE",
                    severity="CRITICAL",
                    category="HARDWARE",
                    message=str(exc),
                    recommended_action=(
                        "Inspect capacitive moisture probe wiring; retaining last safe value "
                        f"({self._moisture_sensor.current_value:.1f}%)."
                    ),
                )
            )

        try:
            self._climate_sensor.update_climate(
                readings.ambient_temp_c,
                readings.relative_humidity_pct,
                timestamp=eval_ts,
            )
        except SensorValidationError as exc:
            self._climate_sensor.mark_fault()
            alerts.append(
                DomainAlert(
                    code="SENSOR_FAULT_CLIMATE",
                    severity="CRITICAL",
                    category="HARDWARE",
                    message=str(exc),
                    recommended_action=(
                        "Inspect thermo-hygrometer bus; retaining last safe climate state."
                    ),
                )
            )

        try:
            self._chemistry_sensor.update_chemistry(
                readings.soil_ph,
                readings.electrical_conductivity_ms,
                timestamp=eval_ts,
            )
        except SensorValidationError as exc:
            self._chemistry_sensor.mark_fault()
            alerts.append(
                DomainAlert(
                    code="SENSOR_FAULT_PH_EC",
                    severity="CRITICAL",
                    category="HARDWARE",
                    message=str(exc),
                    recommended_action=(
                        "Recalibrate pH/EC probe; dosing locked to last verified chemistry."
                    ),
                )
            )

        try:
            self._light_sensor.update_reading(
                readings.light_intensity_lux, timestamp=eval_ts
            )
        except SensorValidationError as exc:
            self._light_sensor.mark_fault()
            alerts.append(
                DomainAlert(
                    code="SENSOR_FAULT_LIGHT",
                    severity="CRITICAL",
                    category="HARDWARE",
                    message=str(exc),
                    recommended_action="Check lux photodiode connection.",
                )
            )

        # 2. Extract validated physical state & derived metrics
        moisture_pct = self._moisture_sensor.current_value
        moisture_trend = self._moisture_sensor.get_trend_delta()
        temp_c = self._climate_sensor.current_value
        humidity_pct = self._climate_sensor.relative_humidity_pct
        vpd_kpa = self._climate_sensor.calculate_vpd_kpa()
        soil_ph = self._chemistry_sensor.current_value
        ec_ms = self._chemistry_sensor.electrical_conductivity_ms
        light_lux = self._light_sensor.current_value

        # 3. Polymorphic agronomic evaluation via CropProfile
        irrigation_rec = self._crop_profile.evaluate_irrigation(
            moisture_pct=moisture_pct,
            moisture_trend=moisture_trend,
            vpd_kpa=vpd_kpa,
            light_lux=light_lux,
        )
        alerts.extend(
            self._crop_profile.evaluate_climate_and_nutrients(
                moisture_pct=moisture_pct,
                temp_c=temp_c,
                humidity_pct=humidity_pct,
                vpd_kpa=vpd_kpa,
                ph=soil_ph,
                ec_ms=ec_ms,
                light_lux=light_lux,
            )
        )
        health_index = self._crop_profile.calculate_health_index(
            moisture_pct=moisture_pct,
            temp_c=temp_c,
            vpd_kpa=vpd_kpa,
            ph=soil_ph,
            ec_ms=ec_ms,
        )

        # Safety interlock: if moisture sensor faulted, block automated irrigation
        has_moisture_fault = self._moisture_sensor.is_faulty
        if has_moisture_fault and irrigation_rec.should_irrigate:
            irrigation_rec = IrrigationRecommendation(
                should_irrigate=False,
                duty_cycle_pct=0.0,
                duration_seconds=0,
                reason="Safety interlock: automated irrigation blocked while moisture sensor is in FAULT state.",
            )

        # 4. Polymorphic actuator command calculation
        ctx = ZoneEvaluationContext(
            area_sq_meters=self._area_sq_meters,
            moisture_pct=moisture_pct,
            moisture_trend=moisture_trend,
            temp_c=temp_c,
            humidity_pct=humidity_pct,
            vpd_kpa=vpd_kpa,
            soil_ph=soil_ph,
            ec_ms=ec_ms,
            light_lux=light_lux,
            optimal_temp_max=self._crop_profile.optimal_temp[1],
            optimal_vpd_max=self._crop_profile.optimal_vpd[1],
            optimal_ph_range=self._crop_profile.optimal_ph,
            optimal_ec_range=self._crop_profile.optimal_ec,
            waterlogged_lockout=self._crop_profile.is_waterlogged(moisture_pct),
            irrigation_rec=irrigation_rec,
        )

        actuator_schemas: List[ActuatorCommandSchema] = []
        water_dispensed_this_cycle = 0.0
        irrigation_active = False

        for actuator in self._actuators:
            decision = actuator.determine_command(ctx)
            if decision.resource_unit == "L" and decision.is_active:
                water_dispensed_this_cycle += decision.estimated_resource_amount
            if decision.actuator_type == "DRIP_IRRIGATION" and decision.is_active:
                irrigation_active = True

            actuator_schemas.append(
                ActuatorCommandSchema(
                    actuator_id=decision.actuator_id,
                    actuator_type=decision.actuator_type,  # type: ignore[arg-type]
                    action=decision.action,
                    is_active=decision.is_active,
                    duty_cycle_pct=decision.duty_cycle_pct,
                    duration_seconds=decision.duration_seconds,
                    estimated_resource_amount=decision.estimated_resource_amount,
                    resource_unit=decision.resource_unit,  # type: ignore[arg-type]
                    reason=decision.reason,
                )
            )

        if irrigation_active and not any(a.category == "IRRIGATION" for a in alerts):
            alerts.append(
                DomainAlert(
                    code="IRRIGATION_CYCLE_TRIGGERED",
                    severity="INFO",
                    category="IRRIGATION",
                    message=irrigation_rec.reason,
                    recommended_action=(
                        f"Node-RED: open drip solenoid for {irrigation_rec.duration_seconds}s "
                        f"at {irrigation_rec.duty_cycle_pct:.0f}% duty cycle."
                    ),
                )
            )

        # 5. Update zone operational state
        if any(a.severity == "CRITICAL" for a in alerts):
            overall_status: OverallStatus = "CRITICAL_ACTION"
        elif any(a.severity == "WARNING" for a in alerts) or irrigation_active:
            overall_status = "ATTENTION_REQUIRED"
        else:
            overall_status = "OPTIMAL"

        self._evaluation_count += 1
        self._cumulative_water_liters = round(
            self._cumulative_water_liters + water_dispensed_this_cycle, 2
        )
        self._last_updated = eval_ts
        self._overall_status = overall_status

        sensor_snapshots = {
            key: sensor.to_snapshot() for key, sensor in self.get_sensor_map().items()
        }
        alert_schemas = [
            AlertSchema(
                code=a.code,
                severity=a.severity,
                category=a.category,  # type: ignore[arg-type]
                message=a.message,
                recommended_action=a.recommended_action,
            )
            for a in alerts
        ]

        persistence_record = PersistenceRecordSchema(
            zone_id=self._zone_id,
            crop_name=self._crop_profile.crop_name,
            recorded_at=eval_ts,
            soil_moisture_pct=moisture_pct,
            ambient_temp_c=temp_c,
            relative_humidity_pct=humidity_pct,
            vpd_kpa=vpd_kpa,
            soil_ph=soil_ph,
            ec_ms=ec_ms,
            light_lux=light_lux,
            crop_health_index=health_index,
            irrigation_active=irrigation_active,
            water_dispensed_liters=round(water_dispensed_this_cycle, 2),
            overall_status=overall_status,
            alert_count=len(alert_schemas),
        )

        return TelemetryEvaluationResponse(
            zone_id=self._zone_id,
            zone_name=self._zone_name,
            crop_profile=self._crop_profile.crop_name,
            growth_stage=self._crop_profile.growth_stage,
            source=request.source,
            evaluated_at=eval_ts,
            overall_status=overall_status,
            agronomic_metrics=ComputedAgronomicMetricsSchema(
                vapor_pressure_deficit_kpa=vpd_kpa,
                moisture_trend_delta_pct=moisture_trend,
                crop_health_index=health_index,
                evapotranspiration_stress_level=self._classify_et_stress(
                    vpd_kpa, light_lux
                ),  # type: ignore[arg-type]
            ),
            actuator_commands=actuator_schemas,
            alerts=alert_schemas,
            sensor_snapshots=sensor_snapshots,
            persistence_record=persistence_record,
        )

    def to_summary(self) -> ZoneSummarySchema:
        return ZoneSummarySchema(
            zone_id=self._zone_id,
            zone_name=self._zone_name,
            area_sq_meters=self._area_sq_meters,
            crop_key=self._crop_profile.crop_key,
            crop_name=self._crop_profile.crop_name,
            scientific_name=self._crop_profile.scientific_name,
            growth_stage=self._crop_profile.growth_stage,
            optimal_ranges=self._crop_profile.get_optimal_ranges_dict(),
            overall_status=self._overall_status,
            evaluation_count=self._evaluation_count,
            cumulative_water_liters=self._cumulative_water_liters,
            last_updated=self._last_updated,
            sensors={k: s.to_snapshot() for k, s in self.get_sensor_map().items()},
        )
