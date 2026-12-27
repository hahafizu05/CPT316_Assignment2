package farm.analytics;

import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import farm.analytics.FarmAnalyticsEngine.FarmWideSummary;
import farm.analytics.FarmAnalyticsEngine.TelemetryRecord;

import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.Optional;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicReference;
import java.util.stream.Stream;

/**
 * CPT316 Assignment 2 — Java 17 HTTP/REST Functional Analytics Microservice (Member 3).
 *
 * <p>Built exclusively on the standard JDK 17 {@link HttpServer} (zero Maven/Gradle/JAR
 * dependencies required) so every group member on Windows, macOS, or Linux can run it
 * out-of-the-box and connect directly with Node-RED's {@code http request} nodes.
 *
 * <p>Default Endpoint Base: {@code http://127.0.0.1:8081}
 * <ul>
 *   <li>{@code GET  /api/v1/analytics/health}  — JVM heartbeat &amp; paradigm metadata</li>
 *   <li>{@code POST /api/v1/analytics/ingest}  — Appends an immutable {@link TelemetryRecord}
 *       atomically and returns functional {@code Stream} aggregations for all zones</li>
 *   <li>{@code GET  /api/v1/analytics/summary} — Queries current functional analytics
 *       (supports optional {@code ?zone_id=zone-a} functional predicate filter)</li>
 *   <li>{@code POST /api/v1/analytics/reset}   — Resets sliding window to empty immutable list</li>
 * </ul>
 */
public final class FarmAnalyticsServer {

    private static final int MAX_WINDOW_RECORDS = 300;

    /**
     * Lock-free atomic reference holding an IMMUTABLE {@link List} of {@link TelemetryRecord}s.
     * Every ingestion performs a pure functional list transition (`oldList -> newImmutableList`).
     */
    private final AtomicReference<List<TelemetryRecord>> historyRef =
            new AtomicReference<>(List.of());

    private final HttpServer server;
    private final int port;

    public FarmAnalyticsServer(String host, int port) throws IOException {
        this.server = HttpServer.create(new InetSocketAddress(host, port), 0);
        this.port = this.server.getAddress().getPort();
        this.server.setExecutor(Executors.newFixedThreadPool(4));
        registerRoutes();
    }

    public int getPort() {
        return port;
    }

    public void start() {
        server.start();
    }

    public void stop(int delaySeconds) {
        server.stop(delaySeconds);
    }

    private void registerRoutes() {
        server.createContext("/api/v1/analytics/health", this::handleHealth);
        server.createContext("/api/v1/analytics/ingest", this::handleIngest);
        server.createContext("/api/v1/analytics/summary", this::handleSummary);
        server.createContext("/api/v1/analytics/reset", this::handleReset);
        server.createContext("/", this::handleRoot);
    }

    private void handleRoot(HttpExchange exchange) throws IOException {
        if (!"/".equals(exchange.getRequestURI().getPath())) {
            sendJson(exchange, 404, "{\"error\":\"Endpoint not found\"}");
            return;
        }
        String body = "{"
                + "\"service\":\"CPT316 Smart Farming Java 17 Functional Analytics Service\","
                + "\"status\":\"UP\","
                + "\"health_url\":\"/api/v1/analytics/health\","
                + "\"summary_url\":\"/api/v1/analytics/summary\","
                + "\"ingest_url\":\"/api/v1/analytics/ingest\""
                + "}";
        sendJson(exchange, 200, body);
    }

    private void handleHealth(HttpExchange exchange) throws IOException {
        if (handleCorsPreflight(exchange)) return;
        if (!"GET".equalsIgnoreCase(exchange.getRequestMethod())) {
            sendJson(exchange, 405, "{\"error\":\"Method Not Allowed\"}");
            return;
        }
        int count = historyRef.get().size();
        String body = String.format(
                Locale.US,
                "{"
                + "\"status\":\"UP\","
                + "\"service\":\"smart-farming-java17-functional-analytics\","
                + "\"language\":\"Java %s (JVM HotSpot)\","
                + "\"paradigm\":\"Functional Programming (Immutable Records + Stream API)\","
                + "\"records_in_window\":%d,"
                + "\"timestamp\":\"%s\""
                + "}",
                FarmAnalyticsEngine.escapeJson(System.getProperty("java.version", "17")),
                count,
                Instant.now().toString()
        );
        sendJson(exchange, 200, body);
    }

    private void handleIngest(HttpExchange exchange) throws IOException {
        if (handleCorsPreflight(exchange)) return;
        if (!"POST".equalsIgnoreCase(exchange.getRequestMethod())) {
            sendJson(exchange, 405, "{\"error\":\"Method Not Allowed\"}");
            return;
        }
        try {
            String requestBody = new String(
                    exchange.getRequestBody().readAllBytes(), StandardCharsets.UTF_8);
            TelemetryRecord incoming = FarmAnalyticsEngine.parsePersistenceRecordJson(requestBody);

            // Pure functional state transition: atomically swap immutable List snapshot
            List<TelemetryRecord> updatedSnapshot = historyRef.updateAndGet(prev -> {
                List<TelemetryRecord> combined = Stream.concat(prev.stream(), Stream.of(incoming))
                        .toList();
                if (combined.size() <= MAX_WINDOW_RECORDS) {
                    return combined;
                }
                return Collections.unmodifiableList(
                        new ArrayList<>(combined.subList(combined.size() - MAX_WINDOW_RECORDS, combined.size()))
                );
            });

            FarmWideSummary summary = FarmAnalyticsEngine.computeFarmAnalytics(
                    updatedSnapshot, Optional.empty());
            sendJson(exchange, 200, FarmAnalyticsEngine.toJson(summary));
        } catch (IllegalArgumentException ex) {
            sendJson(exchange, 400,
                    "{\"error\":\"" + FarmAnalyticsEngine.escapeJson(ex.getMessage()) + "\"}");
        } catch (Exception ex) {
            sendJson(exchange, 500,
                    "{\"error\":\"" + FarmAnalyticsEngine.escapeJson(ex.getMessage()) + "\"}");
        }
    }

    private void handleSummary(HttpExchange exchange) throws IOException {
        if (handleCorsPreflight(exchange)) return;
        if (!"GET".equalsIgnoreCase(exchange.getRequestMethod())) {
            sendJson(exchange, 405, "{\"error\":\"Method Not Allowed\"}");
            return;
        }
        Optional<String> zoneFilter = extractQueryParam(exchange.getRequestURI(), "zone_id");
        FarmWideSummary summary = FarmAnalyticsEngine.computeFarmAnalytics(
                historyRef.get(), zoneFilter);
        sendJson(exchange, 200, FarmAnalyticsEngine.toJson(summary));
    }

    private void handleReset(HttpExchange exchange) throws IOException {
        if (handleCorsPreflight(exchange)) return;
        if (!"POST".equalsIgnoreCase(exchange.getRequestMethod())) {
            sendJson(exchange, 405, "{\"error\":\"Method Not Allowed\"}");
            return;
        }
        historyRef.set(List.of());
        FarmWideSummary empty = FarmAnalyticsEngine.computeFarmAnalytics(
                List.of(), Optional.empty());
        sendJson(exchange, 200, FarmAnalyticsEngine.toJson(empty));
    }

    private static Optional<String> extractQueryParam(URI uri, String key) {
        String query = uri.getQuery();
        if (query == null || query.isBlank()) {
            return Optional.empty();
        }
        return Stream.of(query.split("&"))
                .map(pair -> pair.split("=", 2))
                .filter(parts -> parts.length == 2 && parts[0].equals(key))
                .map(parts -> parts[1])
                .findFirst();
    }

    private static boolean handleCorsPreflight(HttpExchange exchange) throws IOException {
        exchange.getResponseHeaders().set("Access-Control-Allow-Origin", "*");
        exchange.getResponseHeaders().set("Access-Control-Allow-Methods", "GET, POST, OPTIONS");
        exchange.getResponseHeaders().set("Access-Control-Allow-Headers", "Content-Type");
        if ("OPTIONS".equalsIgnoreCase(exchange.getRequestMethod())) {
            exchange.sendResponseHeaders(204, -1);
            exchange.close();
            return true;
        }
        return false;
    }

    private static void sendJson(HttpExchange exchange, int statusCode, String jsonBody)
            throws IOException {
        byte[] bytes = jsonBody.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set("Content-Type", "application/json; charset=utf-8");
        exchange.getResponseHeaders().set("Access-Control-Allow-Origin", "*");
        exchange.sendResponseHeaders(statusCode, bytes.length);
        try (OutputStream os = exchange.getResponseBody()) {
            os.write(bytes);
        }
    }

    public static void main(String[] args) throws IOException {
        String host = "0.0.0.0";
        int port = 8081;

        for (int i = 0; i < args.length; i++) {
            if ("--host".equals(args[i]) && i + 1 < args.length) {
                host = args[++i];
            } else if ("--port".equals(args[i]) && i + 1 < args.length) {
                port = Integer.parseInt(args[++i]);
            }
        }

        FarmAnalyticsServer service = new FarmAnalyticsServer(host, port);
        service.start();

        String browserHost = "0.0.0.0".equals(host) ? "127.0.0.1" : host;
        System.out.println("============================================================================");
        System.out.println(" CPT316 Smart Farming Java 17 Functional Analytics Microservice (Member 3)");
        System.out.println("============================================================================");
        System.out.println("Listening on         : http://" + host + ":" + service.getPort());
        System.out.println("Health Check URL     : http://" + browserHost + ":" + service.getPort() + "/api/v1/analytics/health");
        System.out.println("Analytics Summary URL: http://" + browserHost + ":" + service.getPort() + "/api/v1/analytics/summary");
        System.out.println("Node-RED Ingest POST : http://" + browserHost + ":" + service.getPort() + "/api/v1/analytics/ingest");
    }
}
