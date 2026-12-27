package farm.analytics;

import java.time.Instant;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.function.Function;
import java.util.function.Predicate;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.stream.Collectors;
import java.util.stream.DoubleStream;

/**
 * CPT316 Assignment 2 — Smart Farming Java 17 Functional Stream Analytics Engine (Member 3).
 *
 * <p>Paradigm: <b>Functional Programming</b> (Java 17 {@code record} immutable value types,
 * first-class {@link Predicate} and {@link Function} higher-order lambdas, and declarative,
 * side-effect-free {@link java.util.stream.Stream} {@code filter -> map -> groupingBy -> reduce}
 * pipelines).
 *
 * <p>Contrasts directly with:
 * <ul>
 *   <li>Member 2's Python 3 <b>Object-Oriented Programming (OOP)</b> stateful domain hierarchy</li>
 *   <li>Member 1's Node-RED JavaScript <b>Event-Driven / Flow-Based</b> message bus</li>
 * </ul>
 */
public final class FarmAnalyticsEngine {

    private FarmAnalyticsEngine() {
        // Pure static functional module — no mutable instance state
    }

    // =========================================================================
    // 1. IMMUTABLE DATA RECORDS (Java 17 `record` — zero setters, thread-safe)
    // =========================================================================

    /** Immutable snapshot of one evaluated telemetry cycle received from Node-RED. */
    public record TelemetryRecord(
            String zoneId,
            String cropName,
            String recordedAt,
            double soilMoisturePct,
            double ambientTempC,
            double relativeHumidityPct,
            double vpdKpa,
            double soilPh,
            double ecMs,
            double lightLux,
            double cropHealthIndex,
            boolean irrigationActive,
            double waterDispensedLiters,
            String overallStatus,
            int alertCount
    ) {}

    /** Immutable per-zone rolling agronomic analytics produced by Functional Stream reduction. */
    public record ZoneAnalyticsSummary(
            String zoneId,
            String cropName,
            long totalReadings,
            double avgHealthIndex,
            double avgMoisturePct,
            double avgTempC,
            double avgVpdKpa,
            double totalWaterLiters,
            long irrigationCycles,
            long criticalEvents,
            double stabilityScorePct,
            String latestStatus
    ) {}

    /** Immutable farm-wide aggregated KPIs computed across all monitored zones. */
    public record FarmWideSummary(
            long totalEventsProcessed,
            int activeZonesCount,
            double farmAvgHealthIndex,
            double farmTotalWaterLiters,
            long farmTotalCriticalEvents,
            List<ZoneAnalyticsSummary> zoneSummaries
    ) {}

    // =========================================================================
    // 2. FIRST-CLASS FUNCTIONAL INTERFACES & COMPOSABLE PREDICATES
    // =========================================================================

    /** Pure predicate matching critical agronomic or hardware-fault evaluations. */
    public static final Predicate<TelemetryRecord> IS_CRITICAL_STATUS =
            rec -> "CRITICAL_ACTION".equalsIgnoreCase(rec.overallStatus());

    /** Pure predicate matching cycles where drip or mist water actuation occurred. */
    public static final Predicate<TelemetryRecord> IS_IRRIGATION_ACTIVE =
            rec -> rec.irrigationActive() || rec.waterDispensedLiters() > 0.0;

    /** Pure predicate filtering physically valid (non-fault-sentinel) moisture values. */
    public static final Predicate<TelemetryRecord> HAS_VALID_MOISTURE =
            rec -> rec.soilMoisturePct() >= 0.0 && rec.soilMoisturePct() <= 100.0;

    /** Higher-order predicate factory returning a zone-specific filter function. */
    public static Predicate<TelemetryRecord> forZone(String targetZoneId) {
        return rec -> rec.zoneId().equalsIgnoreCase(targetZoneId);
    }

    /** Pure rounding combinator to keep JSON outputs clean and deterministic. */
    public static double roundTo(double value, int decimals) {
        double factor = Math.pow(10.0, decimals);
        return Math.round(value * factor) / factor;
    }

    // =========================================================================
    // 3. PURE FUNCTIONAL STREAM PIPELINES (filter -> map -> groupingBy -> reduce)
    // =========================================================================

    /**
     * Pure functional transformation reducing an immutable list of zone records into
     * a single {@link ZoneAnalyticsSummary} without mutating external variables.
     */
    public static final Function<List<TelemetryRecord>, ZoneAnalyticsSummary> REDUCE_ZONE_STREAM =
            records -> {
                TelemetryRecord latest = records.get(records.size() - 1);
                long count = records.size();

                double avgHealth = records.stream()
                        .mapToDouble(TelemetryRecord::cropHealthIndex)
                        .average()
                        .orElse(0.0);

                double avgMoisture = records.stream()
                        .filter(HAS_VALID_MOISTURE)
                        .mapToDouble(TelemetryRecord::soilMoisturePct)
                        .average()
                        .orElse(0.0);

                double avgTemp = records.stream()
                        .mapToDouble(TelemetryRecord::ambientTempC)
                        .average()
                        .orElse(0.0);

                double avgVpd = records.stream()
                        .mapToDouble(TelemetryRecord::vpdKpa)
                        .average()
                        .orElse(0.0);

                // Functional fold/reduce computing cumulative water dispensed
                double totalWater = records.stream()
                        .map(TelemetryRecord::waterDispensedLiters)
                        .reduce(0.0, Double::sum);

                long irrigationCount = records.stream()
                        .filter(IS_IRRIGATION_ACTIVE)
                        .count();

                long criticalCount = records.stream()
                        .filter(IS_CRITICAL_STATUS)
                        .count();

                double stabilityPct = count > 0
                        ? ((double) (count - criticalCount) / (double) count) * 100.0
                        : 100.0;

                return new ZoneAnalyticsSummary(
                        latest.zoneId(),
                        latest.cropName(),
                        count,
                        roundTo(avgHealth, 1),
                        roundTo(avgMoisture, 1),
                        roundTo(avgTemp, 1),
                        roundTo(avgVpd, 3),
                        roundTo(totalWater, 2),
                        irrigationCount,
                        criticalCount,
                        roundTo(stabilityPct, 1),
                        latest.overallStatus()
                );
            };

    /**
     * Evaluates the entire sliding telemetry log using declarative Java 17 Stream pipelines.
     */
    public static FarmWideSummary computeFarmAnalytics(
            List<TelemetryRecord> immutableHistory,
            Optional<String> optionalZoneFilter
    ) {
        Predicate<TelemetryRecord> activeFilter = optionalZoneFilter
                .filter(z -> !z.isBlank())
                .map(FarmAnalyticsEngine::forZone)
                .orElse(rec -> true);

        List<TelemetryRecord> filteredLog = immutableHistory.stream()
                .filter(activeFilter)
                .toList();

        Map<String, List<TelemetryRecord>> groupedByZone = filteredLog.stream()
                .collect(Collectors.groupingBy(TelemetryRecord::zoneId));

        List<ZoneAnalyticsSummary> zoneSummaries = groupedByZone.values().stream()
                .filter(list -> !list.isEmpty())
                .map(REDUCE_ZONE_STREAM)
                .sorted(Comparator.comparing(ZoneAnalyticsSummary::zoneId))
                .toList();

        double farmAvgHealth = filteredLog.stream()
                .mapToDouble(TelemetryRecord::cropHealthIndex)
                .average()
                .orElse(0.0);

        double farmTotalWater = filteredLog.stream()
                .map(TelemetryRecord::waterDispensedLiters)
                .reduce(0.0, Double::sum);

        long farmCriticalTotal = filteredLog.stream()
                .filter(IS_CRITICAL_STATUS)
                .count();

        return new FarmWideSummary(
                filteredLog.size(),
                zoneSummaries.size(),
                roundTo(farmAvgHealth, 1),
                roundTo(farmTotalWater, 2),
                farmCriticalTotal,
                zoneSummaries
        );
    }

    /**
     * Pure Functional Signal Filter: applies trimmed-mean EMI spike rejection over a raw
     * sensor burst via {@link DoubleStream} (`sorted -> skip -> limit -> average`).
     */
    public static double trimmedMeanSignalFilter(double[] rawSamples) {
        Objects.requireNonNull(rawSamples, "rawSamples must not be null");
        if (rawSamples.length == 0) {
            return 0.0;
        }
        if (rawSamples.length < 3) {
            return roundTo(DoubleStream.of(rawSamples).average().orElse(0.0), 2);
        }
        return roundTo(
                DoubleStream.of(rawSamples)
                        .sorted()
                        .skip(1)
                        .limit(rawSamples.length - 2L)
                        .average()
                        .orElse(0.0),
                2
        );
    }

    // =========================================================================
    // 4. ZERO-DEPENDENCY JSON PARSING & SERIALIZATION HELPERS
    // =========================================================================

    public static TelemetryRecord parsePersistenceRecordJson(String json) {
        // If full TelemetryEvaluationResponse was posted, extract persistence_record block
        String targetJson = extractNestedObject(json, "persistence_record").orElse(json);

        String zoneId = extractString(targetJson, "zone_id")
                .orElseThrow(() -> new IllegalArgumentException("Missing required field: zone_id"));
        String cropName = extractString(targetJson, "crop_name").orElse("Unknown Crop");
        String recordedAt = extractString(targetJson, "recorded_at")
                .orElseGet(() -> Instant.now().toString());
        String overallStatus = extractString(targetJson, "overall_status").orElse("OPTIMAL");

        return new TelemetryRecord(
                zoneId,
                cropName,
                recordedAt,
                extractDouble(targetJson, "soil_moisture_pct", 0.0),
                extractDouble(targetJson, "ambient_temp_c", 0.0),
                extractDouble(targetJson, "relative_humidity_pct", 0.0),
                extractDouble(targetJson, "vpd_kpa", 0.0),
                extractDouble(targetJson, "soil_ph", 6.0),
                extractDouble(targetJson, "ec_ms", 1.5),
                extractDouble(targetJson, "light_lux", 0.0),
                extractDouble(targetJson, "crop_health_index", 100.0),
                extractBoolean(targetJson, "irrigation_active", false),
                extractDouble(targetJson, "water_dispensed_liters", 0.0),
                overallStatus,
                (int) Math.round(extractDouble(targetJson, "alert_count", 0.0))
        );
    }

    public static String toJson(FarmWideSummary summary) {
        String zonesArray = summary.zoneSummaries().stream()
                .map(FarmAnalyticsEngine::zoneToJson)
                .collect(Collectors.joining(","));

        return String.format(
                Locale.US,
                "{"
                + "\"service\":\"java17-functional-stream-analytics\","
                + "\"paradigm\":\"Functional Programming (Java 17 Records + Stream API)\","
                + "\"total_events_processed\":%d,"
                + "\"active_zones_count\":%d,"
                + "\"farm_avg_health_index\":%.1f,"
                + "\"farm_total_water_liters\":%.2f,"
                + "\"farm_total_critical_events\":%d,"
                + "\"zone_summaries\":[%s]"
                + "}",
                summary.totalEventsProcessed(),
                summary.activeZonesCount(),
                summary.farmAvgHealthIndex(),
                summary.farmTotalWaterLiters(),
                summary.farmTotalCriticalEvents(),
                zonesArray
        );
    }

    private static String zoneToJson(ZoneAnalyticsSummary z) {
        return String.format(
                Locale.US,
                "{"
                + "\"zone_id\":\"%s\","
                + "\"crop_name\":\"%s\","
                + "\"total_readings\":%d,"
                + "\"avg_health_index\":%.1f,"
                + "\"avg_moisture_pct\":%.1f,"
                + "\"avg_temp_c\":%.1f,"
                + "\"avg_vpd_kpa\":%.3f,"
                + "\"total_water_liters\":%.2f,"
                + "\"irrigation_cycles\":%d,"
                + "\"critical_events\":%d,"
                + "\"stability_score_pct\":%.1f,"
                + "\"latest_status\":\"%s\""
                + "}",
                escapeJson(z.zoneId()),
                escapeJson(z.cropName()),
                z.totalReadings(),
                z.avgHealthIndex(),
                z.avgMoisturePct(),
                z.avgTempC(),
                z.avgVpdKpa(),
                z.totalWaterLiters(),
                z.irrigationCycles(),
                z.criticalEvents(),
                z.stabilityScorePct(),
                escapeJson(z.latestStatus())
        );
    }

    private static Optional<String> extractNestedObject(String json, String key) {
        Pattern p = Pattern.compile("\"" + Pattern.quote(key) + "\"\\s*:\\s*\\{");
        Matcher m = p.matcher(json);
        if (!m.find()) {
            return Optional.empty();
        }
        int startBrace = m.end() - 1;
        int depth = 0;
        for (int i = startBrace; i < json.length(); i++) {
            char c = json.charAt(i);
            if (c == '{') depth++;
            else if (c == '}') {
                depth--;
                if (depth == 0) {
                    return Optional.of(json.substring(startBrace, i + 1));
                }
            }
        }
        return Optional.empty();
    }

    private static Optional<String> extractString(String json, String key) {
        Pattern p = Pattern.compile("\"" + Pattern.quote(key) + "\"\\s*:\\s*\"([^\"]*)\"");
        Matcher m = p.matcher(json);
        return m.find() ? Optional.of(m.group(1)) : Optional.empty();
    }

    private static double extractDouble(String json, String key, double fallback) {
        Pattern p = Pattern.compile("\"" + Pattern.quote(key) + "\"\\s*:\\s*(-?[0-9]+(?:\\.[0-9]+)?(?:[eE][+-]?[0-9]+)?)");
        Matcher m = p.matcher(json);
        return m.find() ? Double.parseDouble(m.group(1)) : fallback;
    }

    private static boolean extractBoolean(String json, String key, boolean fallback) {
        Pattern p = Pattern.compile("\"" + Pattern.quote(key) + "\"\\s*:\\s*(true|false)", Pattern.CASE_INSENSITIVE);
        Matcher m = p.matcher(json);
        return m.find() ? Boolean.parseBoolean(m.group(1)) : fallback;
    }

    public static String escapeJson(String raw) {
        if (raw == null) return "";
        return raw.replace("\\", "\\\\").replace("\"", "\\\"");
    }
}
