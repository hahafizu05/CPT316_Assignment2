# CPT316 Assignment 2 — Java 17 Functional Stream Analytics Microservice (Member 3)

**Role:** Member 3 — Third Platform & Real-Time Dashboard Analytics Lead (**Java 17 + Functional Programming**)  
**Scope:** Real-Time Per-Zone Water Budget, Rolling Agronomic Health & Stability Analytics Microservice (`Port 8081`)  
**Paradigm:** **Functional Programming** (Java 17 immutable `record` value types, composable higher-order `Predicate<T>` / `Function<T,R>` lambdas, lock-free immutable snapshot transitions, and side-effect-free `java.util.stream.Stream` `filter -> map -> groupingBy -> reduce` pipelines).

---

## Why Zero External Dependencies?

This service uses only the standard **JDK 17** (`com.sun.net.httpserver.HttpServer`, `java.net.http.HttpClient`, `java.util.stream.*`)—requiring **no Maven, Gradle, or third-party JARs**. Every group member on Windows, macOS, or Linux can compile and run it in 1 second.

---

## Quick Start Commands

From the repository root (`CPT316_Assignment2`):

```powershell
# 1. Compile & run automated Java 17 Functional Stream & HTTP unit tests
powershell -ExecutionPolicy Bypass -File java_analytics/run_java.ps1 -TestOnly

# 2. Start the live Java 17 HTTP/REST Microservice on Port 8081 (for Node-RED)
powershell -ExecutionPolicy Bypass -File java_analytics/run_java.ps1
```

*(Cross-platform macOS / Linux command: `mkdir -p java_analytics/bin && javac --release 17 -d java_analytics/bin java_analytics/src/farm/analytics/*.java && java -cp java_analytics/bin farm.analytics.FarmAnalyticsServer --host 0.0.0.0 --port 8081`)*

---

## REST Endpoints (`http://127.0.0.1:8081`)

| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `GET` | `/api/v1/analytics/health` | Service heartbeat, JVM version, paradigm metadata, and window count |
| `POST` | `/api/v1/analytics/ingest` | Ingests `persistence_record` JSON from Node-RED Output 3 and returns live functional per-zone & farm-wide KPIs |
| `GET` | `/api/v1/analytics/summary` | Returns current functional stream analytics (`?zone_id=zone-b` optional filter) |
| `POST` | `/api/v1/analytics/reset` | Resets the immutable sliding telemetry log for repeatable QA testing |
