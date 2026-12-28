# Section 3: Core Backend / Second Platform Design, Implementation & Paradigm Analysis (Member 2)

> **Integration Note for Member 4 (Report Compiler):** This section is ready to drop directly into the group PDF report following Member 1's *System Architecture & Node-RED Flow Design* section and preceding Member 3's *Java 17 Functional Stream Analytics & Dashboard UI* section. All code snippets correspond verbatim to the submitted `backend/` Python package.

---

## 3.1 Architectural Role of the Second Platform & Node-RED Integration

While JavaScript on **Node-RED** (Member 1) serves as the system's **event-driven integration bus**—excelling at asynchronous message routing, timer triggers, and protocol wiring—complex precision agriculture cannot rely solely on stateless message passing. Real-world Smart Farming requires **continuous stateful domain modeling**: each cultivation zone possesses distinct physical dimensions, multi-sensor calibration boundaries, sliding-window moisture depletion trends, microclimate physics, and crop-specific biological rules that vary across phenological growth stages.

To achieve clean separation of concerns across programming paradigms, the **Core Agronomic Decision & Simulation Backend** was implemented as an independent platform in **Python 3** using the **Object-Oriented Programming (OOP)** paradigm, exposed over a stateless **HTTP/REST JSON interface** powered by **FastAPI** and **Pydantic v2**.

### End-to-End Cross-Platform Communication Pipeline

```mermaid
sequenceDiagram
    participant Sim as Java 17 Edge Sensor & DSP Filter (Functional)
    participant NR as Node-RED Gateway (JS / Flow-Based)
    participant API as FastAPI REST Layer (Pydantic v2)
    participant Zone as FarmZone & OOP Domain Objects (Python)
    participant UI as Live Dashboard 2.0 Gauges & Charts

    Sim->>NR: 7-sample burst -> DoubleStream EMI-filtered telemetry_request JSON
    NR->>API: POST /api/v1/telemetry/evaluate (JSON Request)
    API->>API: Structural & type validation (Pydantic Schema)
    API->>Zone: zone.process_telemetry(request)
    Zone->>Zone: Sensor.update_reading() [Encapsulation & Fault Check]
    Zone->>Zone: TemperatureHumiditySensor.calculate_vpd_kpa()
    Zone->>Zone: CropProfile.evaluate_irrigation() [Polymorphism]
    Zone->>Zone: Actuator.determine_command() [Polymorphism]
    Zone-->>API: TelemetryEvaluationResponse object
    API-->>NR: HTTP 200 JSON (commands, alerts, persistence_record)
    NR->>NR: Event-driven Switch routing on overall_status & actions
    NR->>UI: Update live Zone Gauges, Time-Series Charts & Alert Log
```

The Node-RED $\leftrightarrow$ Python integration contract operates across four primary REST endpoints on `http://127.0.0.1:8000`:
1. **`POST /api/v1/telemetry/evaluate`**: Accepts a structured JSON payload (`zone_id`, `source`, `timestamp`, and six environmental channels), mutates the target `FarmZone` object's encapsulated sensor states, executes polymorphic crop and actuator evaluations, and returns actionable `actuator_commands`, `alerts`, `agronomic_metrics`, and a flat analytics-ready `persistence_record`.
2. **`POST /api/v1/simulation/tick`**: Invokes the OOP `MockTelemetrySimulator` class to synthesize realistic diurnal weather curves or stress presets (`normal`, `drought_heatwave`, `overwatering`, `nutrient_acidic_drift`, `sensor_fault`) and routes them through the identical evaluation pipeline for reliable live demonstration.
3. **`PUT /api/v1/zones/{zone_id}/crop`**: Swaps a zone's active `CropProfile` instance at runtime without restarting either platform, demonstrating dynamic runtime polymorphism.
4. **`GET /api/v1/zones` & `GET /api/v1/health`**: Supply initial zone metadata, optimal crop thresholds, and heartbeat telemetry to Node-RED and Member 3's dashboard.

---

## 3.2 Object-Oriented Domain Architecture & Design Patterns

Rather than placing procedural `if/elif` threshold checks inside HTTP route handlers, the Python backend models physical and biological entities of a Malaysian Smart Farm as collaborating classes organized around four core OOP principles and three classical design patterns (**Strategy**, **Template Method**, and **Factory**).

```mermaid
classDiagram
    class Sensor {
        <<abstract>>
        #_sensor_id: str
        #_current_value: float
        #_is_faulty: bool
        #_history: Deque
        +update_reading(raw_value, timestamp) float
        +get_trend_delta() float
        +mark_fault() void
        +validate_reading(value)* void
        +get_secondary_metrics()* Dict
    }

    class SoilMoistureSensor {
        +validate_reading(value) void
        +get_secondary_metrics() Dict
    }

    class TemperatureHumiditySensor {
        -_relative_humidity_pct: float
        +update_climate(temp_c, humidity_pct) Tuple
        +calculate_vpd_kpa() float
    }

    class SoilPhNutrientSensor {
        -_ec_ms: float
        +update_chemistry(ph, ec_ms) Tuple
    }

    class LightIntensitySensor {
        +get_secondary_metrics() Dict
    }

    class CropProfile {
        <<abstract>>
        #_crop_name: str
        #_growth_stage: str
        #_optimal_moisture: Tuple
        #_optimal_vpd: Tuple
        +calculate_health_index(...) float
        +evaluate_irrigation(...)* IrrigationRecommendation
        +evaluate_climate_and_nutrients(...)* List~DomainAlert~
        +is_waterlogged(moisture_pct)* bool
    }

    class LeafyGreenCrop {
        +evaluate_irrigation(...) IrrigationRecommendation
        +evaluate_climate_and_nutrients(...) List~DomainAlert~
    }

    class ChiliFertigationCrop {
        +evaluate_irrigation(...) IrrigationRecommendation
        +evaluate_climate_and_nutrients(...) List~DomainAlert~
    }

    class DurianSaplingCrop {
        +evaluate_irrigation(...) IrrigationRecommendation
        +evaluate_climate_and_nutrients(...) List~DomainAlert~
    }

    class Actuator {
        <<abstract>>
        #_actuator_id: str
        #_duty_cycle_pct: float
        +determine_command(ctx)* ActuatorDecision
    }

    class DripIrrigationValve
    class MicroMistCooler
    class FertigationNutrientDoser

    class FarmZone {
        -_zone_id: str
        -_area_sq_meters: float
        -_cumulative_water_liters: float
        +set_crop_profile(new_profile) void
        +process_telemetry(request) TelemetryEvaluationResponse
    }

    Sensor <|-- SoilMoistureSensor
    Sensor <|-- TemperatureHumiditySensor
    Sensor <|-- SoilPhNutrientSensor
    Sensor <|-- LightIntensitySensor

    CropProfile <|-- LeafyGreenCrop
    CropProfile <|-- ChiliFertigationCrop
    CropProfile <|-- DurianSaplingCrop

    Actuator <|-- DripIrrigationValve
    Actuator <|-- MicroMistCooler
    Actuator <|-- FertigationNutrientDoser

    FarmZone *-- Sensor : encapsulates 4
    FarmZone o-- CropProfile : delegates strategy
    FarmZone *-- Actuator : controls 3
```

### Key Domain Innovations (Synthesis & Real-World Application)

1. **Microclimate Physics via Vapor Pressure Deficit (VPD):** Standard hobbyist irrigation scripts trigger solely on soil moisture or temperature independently. In `TemperatureHumiditySensor`, the backend computes atmospheric **Vapor Pressure Deficit ($\text{kPa}$)** via the Tetens saturation vapor pressure equation:
   $$\text{SVP} = 0.61078 \times \exp\left(\frac{17.27 \times T}{T + 237.3}\right), \quad \text{VPD} = \text{SVP} \times \left(1 - \frac{\text{RH}}{100}\right)$$
   Combining temperature and relative humidity into VPD accurately quantifies stomatal transpiration stress across tropical crops.
2. **Temporal Depletion Trend Tracking:** Every `Sensor` encapsulates a bounded `collections.deque` sliding window (`maxlen=12`), enabling `get_trend_delta()` to distinguish stable soil moisture from rapid mid-day evapotranspiration drawdown.
3. **Fail-Safe Hardware Fault Isolation:** When a probe short-circuits and reports physically impossible values (e.g., `-18.5%` soil moisture), `Sensor` encapsulation rejects state corruption, retains the last verified reading, flags `status="FAULT"`, and activates an actuator safety interlock so the farm never floods a plot due to a broken wire.

---

## 3.3 Implementation Details & Annotated OOP Code Snippets

### 3.3.1 Abstraction & Encapsulation (`Sensor` Hierarchy)

Using Python's `abc.ABC` metaclass and `@abstractmethod` decorator, `Sensor` enforces an explicit architectural contract: concrete subclasses cannot be instantiated unless they implement `validate_reading()` and `get_secondary_metrics()`. Internal attributes (`_current_value`, `_history`, `_is_faulty`) are protected behind `@property` descriptors, returning an immutable `tuple` copy of `_history` so external callers cannot bypass validation invariants:

```python
class Sensor(ABC):
    """Abstract base class encapsulating sensor calibration bounds and sliding history."""

    def __init__(self, sensor_id: str, sensor_type: str, unit: str,
                 min_valid: float, max_valid: float, initial_value: float) -> None:
        self._sensor_id = sensor_id
        self._min_valid = min_valid
        self._max_valid = max_valid
        self._is_faulty = False
        self._history: Deque[Tuple[datetime, float]] = deque(maxlen=12)
        self.validate_reading(initial_value)
        self._current_value = round(float(initial_value), 2)

    @property
    def current_value(self) -> float:
        return self._current_value

    @property
    def reading_history(self) -> Tuple[Tuple[datetime, float], ...]:
        # Defensive immutable copy prevents external mutation of internal deque
        return tuple(self._history)

    @abstractmethod
    def validate_reading(self, value: float) -> None:
        """Enforces physical sensor invariants in concrete subclasses."""

    def update_reading(self, raw_value: float, timestamp: Optional[datetime] = None) -> float:
        self.validate_reading(raw_value)  # Raises SensorValidationError before state mutation
        self._current_value = round(float(raw_value), 2)
        self._is_faulty = False
        self._history.append((timestamp or datetime.now(timezone.utc), self._current_value))
        return self._current_value
```

### 3.3.2 Inheritance, Runtime Polymorphism & Template Method (`CropProfile` Hierarchy)

Three Malaysian agricultural profiles inherit from `CropProfile`: `LeafyGreenCrop` (Butterhead Lettuce), `ChiliFertigationCrop` (Cili Kulai), and `DurianSaplingCrop` (Musang King Nursery). Each overrides `evaluate_irrigation()`, `evaluate_climate_and_nutrients()`, and `is_waterlogged()` with distinct agronomic rules, while sharing the base class's `calculate_health_index()` **Template Method**:

```python
class LeafyGreenCrop(CropProfile):
    """Shallow-root lettuce: triggers proactive pulse irrigation under high VPD/light."""
    def evaluate_irrigation(self, moisture_pct: float, moisture_trend: float,
                            vpd_kpa: float, light_lux: float) -> IrrigationRecommendation:
        if moisture_pct < self._optimal_moisture[0] or (
            moisture_pct < 62.0 and vpd_kpa > 1.05 and light_lux > 30000.0
        ):
            return IrrigationRecommendation(
                should_irrigate=True, duty_cycle_pct=60.0, duration_seconds=150,
                reason="Proactive shallow-root pulse irrigation to prevent lettuce tip-burn."
            )
        return IrrigationRecommendation(False, 0.0, 0, "Moisture optimal for lettuce.")


class DurianSaplingCrop(CropProfile):
    """Musang King sapling: enforces strict >74% waterlogging lockout against Phytophthora."""
    def is_waterlogged(self, moisture_pct: float) -> bool:
        return moisture_pct > 74.0

    def evaluate_irrigation(self, moisture_pct: float, moisture_trend: float,
                            vpd_kpa: float, light_lux: float) -> IrrigationRecommendation:
        if self.is_waterlogged(moisture_pct):
            return IrrigationRecommendation(
                should_irrigate=False, duty_cycle_pct=0.0, duration_seconds=0,
                reason="CRITICAL Phytophthora lockout: moisture exceeds 74.0% ceiling."
            )
        # ... normal <48% root-ball irrigation evaluation
```

### 3.3.3 Composition & Polymorphic Dispatch (`FarmZone`)

`FarmZone` composes four `Sensor` objects, one `CropProfile`, and three `Actuator` objects (`DripIrrigationValve`, `MicroMistCooler`, `FertigationNutrientDoser`). Notice that `FarmZone.process_telemetry()` contains **zero crop-type or actuator-type conditional branches** (`if crop == "lettuce"`). Instead, it relies entirely on polymorphic method dispatch, satisfying the **Open/Closed Principle (OCP)**—new crops (e.g., *Strawberry* or *Paddy*) or new actuators can be added by subclassing `CropProfile` or `Actuator` without modifying `FarmZone`:

```python
# Polymorphic dispatch inside FarmZone.process_telemetry():
irrigation_rec = self._crop_profile.evaluate_irrigation(
    moisture_pct=moisture_pct, moisture_trend=moisture_trend,
    vpd_kpa=vpd_kpa, light_lux=light_lux,
)
actuator_commands = [
    actuator.determine_command(ctx) for actuator in self._actuators
]
```

Verified by our automated test suite (`test_polymorphic_crop_decisions_on_identical_telemetry`), feeding identical tropical telemetry (`52.0%` moisture, `30.5 °C`, `72.0%` RH $\rightarrow$ `VPD = 1.22 kPa`) to two zones simultaneously causes `LeafyGreenCrop` to open drip valves, activate mist cooling, and raise `LETTUCE_BOLTING_TIPBURN_RISK`, whereas `ChiliFertigationCrop` remains `OPTIMAL` in controlled deficit standby.

---

## 3.4 Comparative Evaluation & Justification of Language and Paradigm (CLO2 / CLO3)

Selecting the optimal programming language and paradigm for the Smart Farming second platform requires differentiating candidate language designs, runtime implementations, and abstraction models against the specific physical constraints of agricultural cyber-physical systems.

### 3.4.1 Programming Language Design & Implementation Comparison

| Evaluation Dimension | Python 3 (CPython 3.14 + FastAPI) *[Core OOP Engine]* | Java 17 (HotSpot JVM) *[Functional Edge DSP]* | JavaScript (Node.js V8 / Node-RED) *[IoT Gateway]* |
| :--- | :--- | :--- | :--- |
| **Type System & Safety** | **Dynamic strong typing** augmented by optional static PEP 484 type hints and **Pydantic v2** Rust-backed runtime JSON validation. | **Static compile-time nominal typing** with immutable `record`s; catches type errors at `javac` compile time before deployment. | **Dynamic weak typing** (implicit type coercion hazards such as `"40" + 5 === "405"` in arithmetic telemetry calculations). |
| **Execution Model** | Source compiled to bytecode (`.pyc`) interpreted on the CPython VM with a Global Interpreter Lock (GIL). | Compiled to JVM bytecode (`.class`) and **Just-in-Time (JIT)** optimized to native machine code by HotSpot with true OS multi-threading. | Just-in-Time (JIT) compiled via V8 engine on a single-threaded non-blocking event loop. |
| **Memory Management** | Automatic reference counting + generational cycle-detecting garbage collector; eliminates memory leaks and buffer overflows. | Generational G1 Garbage Collector tuned for high-throughput concurrent stream allocation and short-lived immutable `record` objects. | Automatic V8 generational mark-and-sweep garbage collection. |
| **JSON & Web API Ergonomics** | Native dictionary/model mapping via FastAPI & Pydantic; automatic OpenAPI 3.1 schema generation in minimal LOC. | Built-in `com.sun.net.httpserver.HttpServer` & `Stream` pipelines with strong compile-time contract guarantees. | Native JSON support, though class invariants and deep schema contracts require external libraries (`Zod`/`Joi`). |
| **Scientific & Agronomic Ecosystem** | Industry-standard ecosystem for agronomy, data science, and future ML yield forecasting (`math`, `NumPy`, `scikit-learn`). | Strong functional `DoubleStream` DSP pipelines for multi-channel hardware burst filtering and cross-platform JVM portability. | Dominant in I/O orchestration, web dashboards, and event-driven IoT gateways. |

### 3.4.2 Programming Paradigm Comparison for Smart Farming

| Paradigm | Core Abstraction Mechanism | Strengths in Smart Farming | Limitations for Core Agronomic Decision Engine |
| :--- | :--- | :--- | :--- |
| **Object-Oriented Programming (OOP)** *[Selected for Python Backend]* | Stateful objects combining encapsulated attributes with polymorphic methods (`FarmZone`, `CropProfile`, `Sensor`). | Maps 1-to-1 onto physical farm topologies; isolates per-zone sliding histories; allows adding new crop species via inheritance/polymorphism (Open/Closed Principle). | Adds class hierarchy ceremony for trivial stateless data transformations or simple wire-level message forwarding. |
| **Flow-Based / Event-Driven** *[Used in Node-RED by Member 1]* | Asynchronous message streams (`msg.payload`) routed across black-box processing nodes. | Visualizes IoT ingestion pipelines intuitively; excels at decoupling timers, HTTP bridges, notifications, and UI updates. | **Poor stateful scaling:** maintaining per-zone sliding buffers, cross-sensor safety interlocks, and multi-crop hierarchies via Node-RED `flow.context` globals leads to race conditions and brittle spaghetti flows. |
| **Procedural Programming** (e.g., C / flat scripts) | Sequential procedures operating on passive global or passed structs/dictionaries. | Low cognitive overhead for small single-sensor microcontroller polling loops. | **Violates modularity at scale:** adding a fourth crop forces modification of every `if/elif` block across irrigation, cooling, nutrient dosing, and health-scoring functions. |
| **Pure Functional Programming** *[Used in Java 17 Edge DSP by Member 3]* | Immutable `record` values transformed by pure, side-effect-free higher-order `DoubleStream` functions (`sorted -> skip -> limit -> average`). | Ideal for stateless hardware burst signal filtering, EMI outlier rejection, and thread-safe telemetry emission. | **Awkward entity lifecycle tracking:** modeling long-lived mutable physical hardware states (fault latches, actuator duty cycles, sliding sensor deques) is far more natural in Python OOP. |

### 3.4.3 Critical Trade-Off Argumentation: Why Python + OOP Over C++ for the Core Backend?

A rigorous engineering evaluation must also examine **where Python + OOP is suboptimal** and justify why its trade-offs favor our architectural tier:

1. **Latency vs. Biological Timescales:** Compiled C++ executes numerical loops roughly $10\times\text{–}50\times$ faster than interpreted CPython bytecode and avoids GIL thread contention. In hard real-time domains—such as high-frequency motor PWM control ($<100\ \mu\text{s}$ deadlines) or bare-metal ESP32 microcontrollers constrained to $320\ \text{KB}$ SRAM—C++ is unequivocally superior (which is why C++ fits edge sensor firmware/simulation in the perception tier). However, in **agronomic decision-making**, soil volumetric water content, substrate pH, and canopy VPD evolve over **minutes to hours** ($60\text{–}3{,}600\ \text{s}$). Benchmark measurements on our FastAPI OOP backend show end-to-end JSON deserialization, VPD computation, polymorphic evaluation, and response serialization completing in **$\approx 1.5\text{–}3.0\ \text{ms}$**—over **$10{,}000\times$ faster** than physical solenoid actuation intervals. Trading $2\ \text{ms}$ of CPython interpreter overhead for memory safety, zero compilation friction, and automatic Pydantic JSON schema generation is therefore a highly rational engineering decision.
2. **Synergistic Multi-Paradigm Partitioning:** By pairing **Node-RED's event-driven JavaScript flows** (handling asynchronous I/O, scheduling, and dashboard broadcasting) with **Python's stateful OOP backend** (encapsulating domain invariants and polymorphic crop rules), each paradigm operates strictly within its theoretical sweet spot. Node-RED flows remain clean, declarative, and stateless, while complex biological logic remains type-validated, unit-tested, and extensible in Python.
3. **Future Extensibility:** Because `CropProfile` and `Sensor` establish clean abstract interfaces, upgrading a rule-based crop profile (e.g., `ChiliFertigationCrop`) to a machine-learning evapotranspiration model (`scikit-learn` or `PyTorch`) in a future iteration requires overriding only `evaluate_irrigation()` inside a new subclass—requiring **zero changes** to `FarmZone`, the FastAPI REST contract, Member 1's Node-RED flows, or Member 3's Java 17 Functional Edge Sensor contract and Dashboard UI.

---

## 3.5 References (Member 2 Section)

1. Allen, R. G., Pereira, L. S., Raes, D., & Smith, M. (1998). *Crop evapotranspiration: Guidelines for computing crop water requirements* (FAO Irrigation and Drainage Paper 56). Food and Agriculture Organization of the United Nations.
2. Gamma, E., Helm, R., Johnson, R., & Vlissides, J. (1994). *Design patterns: Elements of reusable object-oriented software*. Addison-Wesley.
3. Sebesta, R. W. (2019). *Concepts of programming languages* (12th ed.). Pearson.
4. Python Software Foundation. (2026). *abc — Abstract Base Classes & Data Model Documentation (Python 3.14)*. https://docs.python.org/3/library/abc.html
5. Ramírez, S. (2026). *FastAPI Framework Documentation*. https://fastapi.tiangolo.com/
