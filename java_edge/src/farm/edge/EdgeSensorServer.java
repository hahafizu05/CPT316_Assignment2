package farm.edge;

import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import farm.edge.EdgeSignalFilterEngine.AcquireRequestParams;
import farm.edge.EdgeSignalFilterEngine.EdgeAcquisitionPacket;

import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.Locale;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicLong;

/**
 * CPT316 Assignment 2 — Java 17 IoT Edge Sensor &amp; Functional Signal Filter Server (Member 3).
 *
 * <p>Sits at the <b>start of the pipeline (Tier 1)</b> on Port {@code 8081}:
 * <pre>
 *   Java 17 Functional Edge Sensor (:8081)
 *       --&gt; Node-RED JS Event-Driven Gateway &amp; Dashboard (:1880)
 *           --&gt; Python 3 FastAPI OOP Agronomic Decision Engine (:8000)
 * </pre>
 */
public final class EdgeSensorServer {

    private final AtomicLong sequenceCounter = new AtomicLong(0);
    private final HttpServer server;
    private final int port;

    public EdgeSensorServer(String host, int port) throws IOException {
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
        server.createContext("/api/v1/edge/health", this::handleHealth);
        server.createContext("/api/v1/edge/acquire", this::handleAcquire);
        server.createContext("/", this::handleRoot);
    }

    private void handleRoot(HttpExchange exchange) throws IOException {
        if (!"/".equals(exchange.getRequestURI().getPath())) {
            sendJson(exchange, 404, "{\"error\":\"Endpoint not found\"}");
            return;
        }
        String body = "{"
                + "\"service\":\"CPT316 Java 17 Functional Edge Sensor & DSP Filter\","
                + "\"status\":\"UP\","
                + "\"role\":\"Tier 1 Upstream IoT Sensor Burst Simulator & DoubleStream Noise Filter\","
                + "\"health_url\":\"/api/v1/edge/health\","
                + "\"acquire_url\":\"/api/v1/edge/acquire\""
                + "}";
        sendJson(exchange, 200, body);
    }

    private void handleHealth(HttpExchange exchange) throws IOException {
        if (handleCorsPreflight(exchange)) return;
        if (!"GET".equalsIgnoreCase(exchange.getRequestMethod())) {
            sendJson(exchange, 405, "{\"error\":\"Method Not Allowed\"}");
            return;
        }
        String body = String.format(
                Locale.US,
                "{"
                + "\"status\":\"UP\","
                + "\"service\":\"smart-farming-java17-functional-edge-sensor\","
                + "\"language\":\"Java %s (HotSpot JVM)\","
                + "\"paradigm\":\"Functional Programming (Immutable Records + DoubleStream DSP)\","
                + "\"frames_acquired\":%d,"
                + "\"timestamp\":\"%s\""
                + "}",
                EdgeSignalFilterEngine.escapeJson(System.getProperty("java.version", "17")),
                sequenceCounter.get(),
                Instant.now().toString()
        );
        sendJson(exchange, 200, body);
    }

    private void handleAcquire(HttpExchange exchange) throws IOException {
        if (handleCorsPreflight(exchange)) return;
        if (!"POST".equalsIgnoreCase(exchange.getRequestMethod())) {
            sendJson(exchange, 405, "{\"error\":\"Method Not Allowed\"}");
            return;
        }
        try {
            String rawBody = new String(
                    exchange.getRequestBody().readAllBytes(), StandardCharsets.UTF_8);
            AcquireRequestParams params = EdgeSignalFilterEngine.parseAcquireRequest(rawBody);
            long seq = sequenceCounter.incrementAndGet();
            long seed = params.seed().orElseGet(System::nanoTime);

            EdgeAcquisitionPacket packet = EdgeSignalFilterEngine.acquireZoneTelemetry(
                    params.zoneId(),
                    params.scenario(),
                    seq,
                    seed
            );
            sendJson(exchange, 200, EdgeSignalFilterEngine.toJson(packet));
        } catch (Exception ex) {
            sendJson(exchange, 400,
                    "{\"error\":\"" + EdgeSignalFilterEngine.escapeJson(ex.getMessage()) + "\"}");
        }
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

        EdgeSensorServer server = new EdgeSensorServer(host, port);
        server.start();

        String browserHost = "0.0.0.0".equals(host) ? "127.0.0.1" : host;
        System.out.println("============================================================================");
        System.out.println(" CPT316 Smart Farming Java 17 Functional Edge Sensor & DSP Filter (Tier 1)");
        System.out.println("============================================================================");
        System.out.println("Listening on       : http://" + host + ":" + server.getPort());
        System.out.println("Health Check URL   : http://" + browserHost + ":" + server.getPort() + "/api/v1/edge/health");
        System.out.println("Acquire Burst POST : http://" + browserHost + ":" + server.getPort() + "/api/v1/edge/acquire");
    }
}
