package farm.edge;

import java.time.Instant;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Optional;
import java.util.SplittableRandom;
import java.util.function.DoubleUnaryOperator;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.stream.Collectors;
import java.util.stream.DoubleStream;
import java.util.stream.IntStream;

/**
 * CPT316 Assignment 2 — Java 17 Functional IoT Edge Sensor &amp; Signal Filter (Member 3).
 *
 * <p>Architectural Role: <b>Tier 1 Upstream Perception &amp; DSP Layer</b>.
 * Generates multi-sample raw IoT hardware bursts (with realistic solenoid EMI switching
 * spikes and diurnal microclimate drift), cleans them using pure Java 17 Functional
 * {@link DoubleStream} pipelines, and emits schema-compliant telemetry JSON for
 * Node-RED (Tier 2 Event-Driven Gateway) to route into Python FastAPI (Tier 3 OOP Engine).
 */
public final class EdgeSignalFilterEngine {

    public static final int BURST_WINDOW_SIZE = 7;
    public static final int TRIM_OUTLIERS_EACH_SIDE = 1;
    public static final double WIRE_FAULT_SENTINEL = -18.50;

    private EdgeSignalFilterEngine() {
        // Pure static functional module
    }

    // =========================================================================
    // 1. IMMUTABLE DATA RECORDS (Java 17 `record` — zero mutable setters)
    // =========================================================================

    /** Nominal target physical environment prior to hardware noise &amp; EMI injection. */
    public record ZoneSetpoint(
            double moisturePct,
            double tempC,
            double humidityPct,
            double ph,
            double ecMs,
            double lux,
            boolean moistureWireFault
    ) {}

    /** Immutable trace of one sensor channel's raw burst vs. functional DSP output. */
    public record ChannelDspTrace(
            String channelName,
            String unit,
            List<Double> rawSamples,
            double unfilteredMean,
            double filteredValue,
            double noiseErrorRejected,
            boolean wireFault
    ) {}

    /** Clean calibrated readings matching Python's TelemetryReadingsPayload contract. */
    public record FilteredReadings(
            double soilMoisturePct,
            double ambientTempC,
            double relativeHumidityPct,
            double soilPh,
            double electricalConductivityMs,
            double lightIntensityLux
    ) {}

    /** Complete immutable acquisition packet returned to Node-RED. */
    public record EdgeAcquisitionPacket(
            String zoneId,
            String scenario,
            String source,
            String timestampUtc,
            long sequenceId,
            FilteredReadings readings,
            List<ChannelDspTrace> dspTraces
    ) {}

    // =========================================================================
    // 2. ZONE & SCENARIO PHYSICAL PROFILES (Immutable Lookup Table)
    // =========================================================================

    private static final Map<String, ZoneSetpoint> OPTIMAL_BASELINES = Map.of(
            "zone-a", new ZoneSetpoint(66.0, 22.5, 70.0, 6.10, 1.60, 24000.0, false),
            "zone-b", new ZoneSetpoint(54.0, 28.0, 66.0, 6.20, 2.45, 34000.0, false),
            "zone-c", new ZoneSetpoint(58.0, 28.5, 76.0, 5.95, 1.45, 22000.0, false)
    );

    public static ZoneSetpoint resolveSetpoint(String zoneId, String scenario, long tick) {
        ZoneSetpoint base = OPTIMAL_BASELINES.getOrDefault(zoneId, OPTIMAL_BASELINES.get("zone-a"));
        double diurnalWave = Math.max(0.0, Math.sin(((tick % 24) / 24.0) * 2.0 * Math.PI));

        return switch (scenario) {
            case "drought_heatwave" -> "zone-a".equals(zoneId)
                    ? new ZoneSetpoint(41.5, 33.0, 45.0, 6.15, 1.95, 62000.0, false)
                    : new ZoneSetpoint(38.5, 34.4, 47.5, 5.50, 1.65, 55000.0, false);
            case "overwatering" ->
                    new ZoneSetpoint(82.5, 33.8, 84.0, 6.00, 1.38, 19500.0, false);
            case "nutrient_acidic_drift" ->
                    new ZoneSetpoint(47.5, 28.4, 68.0, 4.92, 1.32, 31000.0, false);
            case "sensor_fault" ->
                    new ZoneSetpoint(WIRE_FAULT_SENTINEL, base.tempC(), base.humidityPct(),
                            base.ph(), base.ecMs(), base.lux(), true);
            default -> new ZoneSetpoint(
                    base.moisturePct(),
                    roundTo(base.tempC() + diurnalWave * 1.4, 2),
                    roundTo(base.humidityPct() - diurnalWave * 3.0, 2),
                    base.ph(),
                    base.ecMs(),
                    roundTo(base.lux() + diurnalWave * 8000.0, 1),
                    false
            );
        };
    }

    // =========================================================================
    // 3. PURE FUNCTIONAL STREAM SIGNAL PROCESSING PIPELINES
    // =========================================================================

    /** Higher-order curried rounding function. */
    public static DoubleUnaryOperator rounder(int decimals) {
        double scale = Math.pow(10.0, decimals);
        return val -> Math.round(val * scale) / scale;
    }

    public static double roundTo(double value, int decimals) {
        return rounder(decimals).applyAsDouble(value);
    }

    /**
     * Pure Functional Trimmed-Mean DSP Filter:
     * Sorts the sample stream without mutating the input array, drops lower and upper
     * impulse EMI outliers via {@code skip} and {@code limit}, and computes the clean mean.
     */
    public static double trimmedMeanStreamFilter(double[] rawBurst, int decimals) {
        if (rawBurst == null || rawBurst.length == 0) {
            return 0.0;
        }
        if (rawBurst.length <= 2 * TRIM_OUTLIERS_EACH_SIDE) {
            return roundTo(DoubleStream.of(rawBurst).average().orElse(0.0), decimals);
        }
        long keepCount = rawBurst.length - (2L * TRIM_OUTLIERS_EACH_SIDE);
        double cleanMean = DoubleStream.of(rawBurst)
                .sorted()
                .skip(TRIM_OUTLIERS_EACH_SIDE)
                .limit(keepCount)
                .average()
                .orElse(0.0);
        return roundTo(cleanMean, decimals);
    }

    /**
     * Synthesizes a 7-sample hardware sensor burst with thermal ADC jitter plus
     * a realistic high/low solenoid EMI transient spike, then filters it functionally.
     */
    private static ChannelDspTrace acquireAndFilterChannel(
            String name,
            String unit,
            double nominalTarget,
            double jitterAmplitude,
            double emiSpikeAmplitude,
            int decimals,
            boolean isWireFault,
            SplittableRandom rng
    ) {
        if (isWireFault) {
            List<Double> faultBurst = IntStream.range(0, BURST_WINDOW_SIZE)
                    .mapToObj(i -> WIRE_FAULT_SENTINEL)
                    .toList();
            return new ChannelDspTrace(
                    name, unit, faultBurst, WIRE_FAULT_SENTINEL, WIRE_FAULT_SENTINEL, 0.0, true);
        }

        double[] rawArray = IntStream.range(0, BURST_WINDOW_SIZE)
                .mapToDouble(idx -> {
                    // Sample index 2 receives a strong positive relay EMI spike
                    if (idx == 2) {
                        return roundTo(nominalTarget + emiSpikeAmplitude, decimals);
                    }
                    double jitter = (rng.nextDouble() * 2.0 - 1.0) * jitterAmplitude;
                    return roundTo(nominalTarget + jitter, decimals);
                })
                .toArray();

        double unfilteredCorruptedMean = roundTo(
                DoubleStream.of(rawArray).average().orElse(nominalTarget), decimals);
        double filteredCleanValue = trimmedMeanStreamFilter(rawArray, decimals);
        double rejectedError = roundTo(
                Math.abs(unfilteredCorruptedMean - filteredCleanValue), decimals);

        List<Double> immutableBurst = Arrays.stream(rawArray).boxed().toList();
        return new ChannelDspTrace(
                name,
                unit,
                immutableBurst,
                unfilteredCorruptedMean,
                filteredCleanValue,
                rejectedError,
                false
        );
    }

    /**
     * Executes a complete 6-channel functional sensor acquisition and DSP filtering cycle.
     */
    public static EdgeAcquisitionPacket acquireZoneTelemetry(
            String zoneId,
            String scenario,
            long sequenceId,
            long seed
    ) {
        String cleanZone = (zoneId == null || zoneId.isBlank()) ? "zone-a" : zoneId.trim();
        String cleanScenario = (scenario == null || scenario.isBlank()) ? "normal" : scenario.trim();

        SplittableRandom rng = new SplittableRandom(seed ^ sequenceId);
        ZoneSetpoint target = resolveSetpoint(cleanZone, cleanScenario, sequenceId);

        ChannelDspTrace moistureTrace = acquireAndFilterChannel(
                "Soil Moisture", "%", target.moisturePct(), 0.45, 42.0, 2,
                target.moistureWireFault(), rng);
        ChannelDspTrace tempTrace = acquireAndFilterChannel(
                "Ambient Temp", "C", target.tempC(), 0.25, 19.5, 2, false, rng);
        ChannelDspTrace humidityTrace = acquireAndFilterChannel(
                "Rel. Humidity", "%", target.humidityPct(), 0.60, 26.0, 2, false, rng);
        ChannelDspTrace phTrace = acquireAndFilterChannel(
                "Soil pH", "pH", target.ph(), 0.04, 3.4, 2, false, rng);
        ChannelDspTrace ecTrace = acquireAndFilterChannel(
                "Nutrient EC", "mS/cm", target.ecMs(), 0.05, 4.8, 2, false, rng);
        ChannelDspTrace lightTrace = acquireAndFilterChannel(
                "Solar Light", "lx", target.lux(), 350.0, 45000.0, 1, false, rng);

        List<ChannelDspTrace> allTraces = List.of(
                moistureTrace, tempTrace, humidityTrace, phTrace, ecTrace, lightTrace);

        FilteredReadings cleanReadings = new FilteredReadings(
                moistureTrace.filteredValue(),
                tempTrace.filteredValue(),
                Math.min(100.0, Math.max(0.0, humidityTrace.filteredValue())),
                Math.min(14.0, Math.max(0.0, phTrace.filteredValue())),
                Math.min(15.0, Math.max(0.0, ecTrace.filteredValue())),
                Math.max(0.0, lightTrace.filteredValue())
        );

        return new EdgeAcquisitionPacket(
                cleanZone,
                cleanScenario,
                "java17-functional-edge:" + cleanScenario,
                Instant.now().toString(),
                sequenceId,
                cleanReadings,
                allTraces
        );
    }

    // =========================================================================
    // 4. ZERO-DEPENDENCY JSON REQUEST PARSING & CONTRACT SERIALIZATION
    // =========================================================================

    public record AcquireRequestParams(String zoneId, String scenario, Optional<Long> seed) {}

    public static AcquireRequestParams parseAcquireRequest(String jsonBody) {
        if (jsonBody == null || jsonBody.isBlank()) {
            return new AcquireRequestParams("zone-a", "normal", Optional.empty());
        }
        String zone = extractString(jsonBody, "zone_id").orElse("zone-a");
        String scenario = extractString(jsonBody, "scenario").orElse("normal");
        Optional<Long> seed = extractLong(jsonBody, "seed");
        return new AcquireRequestParams(zone, scenario, seed);
    }

    public static String toJson(EdgeAcquisitionPacket pkt) {
        FilteredReadings r = pkt.readings();
        String telemetryRequestJson = String.format(
                Locale.US,
                "{"
                + "\"zone_id\":\"%s\","
                + "\"source\":\"%s\","
                + "\"timestamp\":\"%s\","
                + "\"readings\":{"
                + "\"soil_moisture_pct\":%.2f,"
                + "\"ambient_temp_c\":%.2f,"
                + "\"relative_humidity_pct\":%.2f,"
                + "\"soil_ph\":%.2f,"
                + "\"electrical_conductivity_ms\":%.2f,"
                + "\"light_intensity_lux\":%.1f"
                + "}"
                + "}",
                escapeJson(pkt.zoneId()),
                escapeJson(pkt.source()),
                escapeJson(pkt.timestampUtc()),
                r.soilMoisturePct(),
                r.ambientTempC(),
                r.relativeHumidityPct(),
                r.soilPh(),
                r.electricalConductivityMs(),
                r.lightIntensityLux()
        );

        String tracesJson = pkt.dspTraces().stream()
                .map(EdgeSignalFilterEngine::traceToJson)
                .collect(Collectors.joining(","));

        return String.format(
                Locale.US,
                "{"
                + "\"service\":\"java17-functional-edge-sensor\","
                + "\"paradigm\":\"Functional Programming (Java 17 Records + DoubleStream DSP)\","
                + "\"sequence_id\":%d,"
                + "\"zone_id\":\"%s\","
                + "\"scenario\":\"%s\","
                + "\"window_size\":%d,"
                + "\"telemetry_request\":%s,"
                + "\"dsp_traces\":[%s]"
                + "}",
                pkt.sequenceId(),
                escapeJson(pkt.zoneId()),
                escapeJson(pkt.scenario()),
                BURST_WINDOW_SIZE,
                telemetryRequestJson,
                tracesJson
        );
    }

    private static String traceToJson(ChannelDspTrace t) {
        String rawList = t.rawSamples().stream()
                .map(v -> String.format(Locale.US, "%.2f", v))
                .collect(Collectors.joining(", "));
        return String.format(
                Locale.US,
                "{"
                + "\"channel\":\"%s\","
                + "\"unit\":\"%s\","
                + "\"raw_burst\":\"[%s]\","
                + "\"unfiltered_corrupted_mean\":%.2f,"
                + "\"filtered_clean_value\":%.2f,"
                + "\"emi_error_rejected\":%.2f,"
                + "\"wire_fault\":%s"
                + "}",
                escapeJson(t.channelName()),
                escapeJson(t.unit()),
                rawList,
                t.unfilteredMean(),
                t.filteredValue(),
                t.noiseErrorRejected(),
                t.wireFault()
        );
    }

    private static Optional<String> extractString(String json, String key) {
        Pattern p = Pattern.compile("\"" + Pattern.quote(key) + "\"\\s*:\\s*\"([^\"]*)\"");
        Matcher m = p.matcher(json);
        return m.find() ? Optional.of(m.group(1)) : Optional.empty();
    }

    private static Optional<Long> extractLong(String json, String key) {
        Pattern p = Pattern.compile("\"" + Pattern.quote(key) + "\"\\s*:\\s*(-?[0-9]+)");
        Matcher m = p.matcher(json);
        return m.find() ? Optional.of(Long.parseLong(m.group(1))) : Optional.empty();
    }

    public static String escapeJson(String raw) {
        if (raw == null) return "";
        return raw.replace("\\", "\\\\").replace("\"", "\\\"");
    }
}
