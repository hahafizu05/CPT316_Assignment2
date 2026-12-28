package farm.edge;

import farm.edge.EdgeSignalFilterEngine.ChannelDspTrace;
import farm.edge.EdgeSignalFilterEngine.EdgeAcquisitionPacket;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

/**
 * Automated Unit &amp; HTTP Integration Tests for the Java 17 Functional Edge Sensor Tier.
 */
public final class EdgeSensorTest {

    private static int failures = 0;

    private static void check(boolean condition, String testName, String detail) {
        if (!condition) {
            System.err.println("[FAIL] " + testName + " -> " + detail);
            failures++;
        } else {
            System.out.println("[PASS] " + testName);
        }
    }

    private static void testTrimmedMeanStreamRejectsEmiSpikes() {
        double[] noisyBurst = {38.4, 95.0, 38.6, 38.5, -12.0, 38.5, 38.5};
        double filtered = EdgeSignalFilterEngine.trimmedMeanStreamFilter(noisyBurst, 2);
        check(Math.abs(filtered - 38.5) < 0.05,
                "testTrimmedMeanStreamRejectsEmiSpikes",
                "Expected ~38.5 after trimming -12.0 and 95.0 spikes, got " + filtered);
    }

    private static void testDspRejectsRelaySpikeDuringAcquisition() {
        EdgeAcquisitionPacket pkt = EdgeSignalFilterEngine.acquireZoneTelemetry(
                "zone-b", "drought_heatwave", 1L, 316L);
        ChannelDspTrace moistureTrace = pkt.dspTraces().get(0);
        check(moistureTrace.noiseErrorRejected() > 3.0
                        && Math.abs(pkt.readings().soilMoisturePct() - 38.5) < 0.6,
                "testDspRejectsRelaySpikeDuringAcquisition",
                "Expected significant EMI spike error rejection and clean ~38.5% moisture");
    }

    private static void testWireFaultSentinelPassthrough() {
        EdgeAcquisitionPacket pkt = EdgeSignalFilterEngine.acquireZoneTelemetry(
                "zone-b", "sensor_fault", 2L, 316L);
        check(Math.abs(pkt.readings().soilMoisturePct() - (-18.50)) < 0.001
                        && pkt.readings().ambientTempC() > 20.0,
                "testWireFaultSentinelPassthrough",
                "Expected -18.50% moisture fault sentinel while sibling channels stay valid");
    }

    private static void testHttpAcquireEndpointProducesValidPythonContract() throws Exception {
        EdgeSensorServer server = new EdgeSensorServer("127.0.0.1", 0);
        server.start();
        int port = server.getPort();
        HttpClient client = HttpClient.newHttpClient();

        try {
            HttpResponse<String> health = client.send(
                    HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + port + "/api/v1/edge/health"))
                            .GET().build(),
                    HttpResponse.BodyHandlers.ofString());
            check(health.statusCode() == 200 && health.body().contains("\"status\":\"UP\""),
                    "testHttpAcquireEndpoint:health",
                    "Unexpected health response: " + health.body());

            HttpResponse<String> acquire = client.send(
                    HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + port + "/api/v1/edge/acquire"))
                            .header("Content-Type", "application/json")
                            .POST(HttpRequest.BodyPublishers.ofString(
                                    "{\"zone_id\":\"zone-c\",\"scenario\":\"overwatering\",\"seed\":316}"))
                            .build(),
                    HttpResponse.BodyHandlers.ofString());
            check(acquire.statusCode() == 200
                            && acquire.body().contains("\"telemetry_request\":{")
                            && acquire.body().contains("\"java17-functional-edge:overwatering\"")
                            && acquire.body().contains("\"dsp_traces\":["),
                    "testHttpAcquireEndpoint:acquire",
                    "Unexpected acquire response: " + acquire.body());
        } finally {
            server.stop(0);
        }
    }

    public static void main(String[] args) throws Exception {
        System.out.println("=== CPT316 Java 17 Functional Edge Sensor & DSP Filter Tests ===");
        testTrimmedMeanStreamRejectsEmiSpikes();
        testDspRejectsRelaySpikeDuringAcquisition();
        testWireFaultSentinelPassthrough();
        testHttpAcquireEndpointProducesValidPythonContract();

        if (failures > 0) {
            System.err.println("FAILED: " + failures + " test(s) failed.");
            System.exit(1);
        }
        System.out.println("ALL JAVA 17 EDGE SENSOR & DSP TESTS PASSED.");
    }
}
