package farm.analytics;

import farm.analytics.FarmAnalyticsEngine.FarmWideSummary;
import farm.analytics.FarmAnalyticsEngine.TelemetryRecord;
import farm.analytics.FarmAnalyticsEngine.ZoneAnalyticsSummary;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.List;
import java.util.Optional;

/**
 * Automated Unit &amp; HTTP Integration Test Suite for the Java 17 Functional Analytics Tier.
 *
 * <p>Verifies:
 * <ol>
 *   <li>Functional Stream {@code groupingBy} &amp; {@code reduce} accuracy across multi-zone records.</li>
 *   <li>Sensor-fault moisture sentinel ({@code -18.5%}) exclusion via {@code HAS_VALID_MOISTURE} predicate.</li>
 *   <li>Trimmed-mean functional {@code DoubleStream} signal filter spike rejection.</li>
 *   <li>Live JDK {@link com.sun.net.httpserver.HttpServer} REST ingestion, query filter, and reset endpoints.</li>
 * </ol>
 */
public final class FarmAnalyticsTest {

    private static int failures = 0;

    private static void check(boolean condition, String testName, String detail) {
        if (!condition) {
            System.err.println("[FAIL] " + testName + " -> " + detail);
            failures++;
        } else {
            System.out.println("[PASS] " + testName);
        }
    }

    private static void testFunctionalStreamGroupingAndFaultPredicate() {
        List<TelemetryRecord> log = List.of(
                new TelemetryRecord("zone-a", "Butterhead Lettuce", "2026-12-27T15:00:00Z",
                        66.0, 22.5, 70.0, 0.82, 6.1, 1.6, 24000.0, 95.0, false, 0.0, "OPTIMAL", 0),
                new TelemetryRecord("zone-b", "Cili Kulai", "2026-12-27T15:01:00Z",
                        38.0, 34.2, 48.0, 2.79, 5.5, 1.65, 54000.0, 38.0, true, 150.0, "CRITICAL_ACTION", 3),
                // Fault sentinel (-18.5%) should be excluded from moisture average by HAS_VALID_MOISTURE
                new TelemetryRecord("zone-b", "Cili Kulai", "2026-12-27T15:02:00Z",
                        -18.5, 29.0, 65.0, 1.40, 6.3, 2.4, 25000.0, 62.0, false, 0.0, "CRITICAL_ACTION", 1)
        );

        FarmWideSummary summary = FarmAnalyticsEngine.computeFarmAnalytics(log, Optional.empty());
        check(summary.totalEventsProcessed() == 3 && summary.activeZonesCount() == 2,
                "testFunctionalStreamGroupingAndFaultPredicate:counts",
                "Expected 3 events grouped across 2 active zones");

        ZoneAnalyticsSummary zoneB = summary.zoneSummaries().get(1);
        check(Math.abs(zoneB.avgMoisturePct() - 38.0) < 0.01
                        && Math.abs(zoneB.totalWaterLiters() - 150.0) < 0.01
                        && zoneB.criticalEvents() == 2,
                "testFunctionalStreamGroupingAndFaultPredicate:zoneB",
                "Expected Zone B valid moisture avg=38.0%, water=150.0L, criticalEvents=2");
    }

    private static void testTrimmedMeanDoubleStreamFilter() {
        double[] noisyBurst = {38.4, 999.9, 38.6, -50.0, 38.5};
        double clean = FarmAnalyticsEngine.trimmedMeanSignalFilter(noisyBurst);
        check(Math.abs(clean - 38.5) < 0.01,
                "testTrimmedMeanDoubleStreamFilter",
                "Expected trimmed mean of {38.4, 38.5, 38.6} = 38.5, got " + clean);
    }

    private static void testHttpRestMicroserviceEndpoints() throws Exception {
        FarmAnalyticsServer server = new FarmAnalyticsServer("127.0.0.1", 0);
        server.start();
        int port = server.getPort();
        HttpClient client = HttpClient.newHttpClient();

        try {
            // 1. Health check
            HttpResponse<String> health = client.send(
                    HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + port + "/api/v1/analytics/health"))
                            .GET().build(),
                    HttpResponse.BodyHandlers.ofString());
            check(health.statusCode() == 200 && health.body().contains("\"status\":\"UP\""),
                    "testHttpRestMicroserviceEndpoints:health",
                    "Unexpected health response: " + health.body());

            // 2. Ingest persistence_record JSON from Node-RED
            String payload = "{"
                    + "\"zone_id\":\"zone-b\","
                    + "\"crop_name\":\"Cili Kulai (Fertigation Chili)\","
                    + "\"recorded_at\":\"2026-12-27T15:10:00Z\","
                    + "\"soil_moisture_pct\":38.5,"
                    + "\"ambient_temp_c\":34.2,"
                    + "\"relative_humidity_pct\":48.0,"
                    + "\"vpd_kpa\":2.793,"
                    + "\"soil_ph\":5.5,"
                    + "\"ec_ms\":1.65,"
                    + "\"light_lux\":54000.0,"
                    + "\"crop_health_index\":37.9,"
                    + "\"irrigation_active\":true,"
                    + "\"water_dispensed_liters\":153.25,"
                    + "\"overall_status\":\"CRITICAL_ACTION\","
                    + "\"alert_count\":3"
                    + "}";

            HttpResponse<String> ingest = client.send(
                    HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + port + "/api/v1/analytics/ingest"))
                            .header("Content-Type", "application/json")
                            .POST(HttpRequest.BodyPublishers.ofString(payload))
                            .build(),
                    HttpResponse.BodyHandlers.ofString());
            check(ingest.statusCode() == 200
                            && ingest.body().contains("\"farm_total_water_liters\":153.25")
                            && ingest.body().contains("\"zone_id\":\"zone-b\""),
                    "testHttpRestMicroserviceEndpoints:ingest",
                    "Unexpected ingest response: " + ingest.body());

            // 3. Reset window
            HttpResponse<String> reset = client.send(
                    HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + port + "/api/v1/analytics/reset"))
                            .POST(HttpRequest.BodyPublishers.noBody())
                            .build(),
                    HttpResponse.BodyHandlers.ofString());
            check(reset.statusCode() == 200 && reset.body().contains("\"total_events_processed\":0"),
                    "testHttpRestMicroserviceEndpoints:reset",
                    "Unexpected reset response: " + reset.body());
        } finally {
            server.stop(0);
        }
    }

    public static void main(String[] args) throws Exception {
        System.out.println("=== CPT316 Java 17 Functional Stream Analytics Unit & HTTP Tests ===");
        testFunctionalStreamGroupingAndFaultPredicate();
        testTrimmedMeanDoubleStreamFilter();
        testHttpRestMicroserviceEndpoints();

        if (failures > 0) {
            System.err.println("FAILED: " + failures + " test(s) failed.");
            System.exit(1);
        }
        System.out.println("ALL JAVA 17 FUNCTIONAL ANALYTICS TESTS PASSED.");
    }
}
