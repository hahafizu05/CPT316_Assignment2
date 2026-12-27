-- CPT316 Assignment 2 — Smart Farming Declarative SQL Layer (Member 3)
-- Database: SQLite (smart_farm.db)

CREATE TABLE IF NOT EXISTS farm_telemetry_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    zone_id VARCHAR(32) NOT NULL,
    crop_name VARCHAR(64) NOT NULL,
    recorded_at TIMESTAMP NOT NULL,
    soil_moisture_pct REAL NOT NULL,
    ambient_temp_c REAL NOT NULL,
    relative_humidity_pct REAL NOT NULL,
    vpd_kpa REAL NOT NULL,
    soil_ph REAL NOT NULL,
    ec_ms REAL NOT NULL,
    light_lux REAL NOT NULL,
    crop_health_index REAL NOT NULL,
    irrigation_active INTEGER NOT NULL,
    water_dispensed_liters REAL NOT NULL,
    overall_status VARCHAR(24) NOT NULL,
    alert_count INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_logs_zone_time
    ON farm_telemetry_logs (zone_id, recorded_at DESC);

-- Declarative SQL View: Per-Zone Agronomic Analytics
CREATE VIEW IF NOT EXISTS vw_zone_analytics AS
SELECT
    zone_id,
    crop_name,
    COUNT(*) AS total_readings,
    ROUND(AVG(crop_health_index), 1) AS avg_health_index,
    ROUND(AVG(soil_moisture_pct), 1) AS avg_moisture_pct,
    ROUND(AVG(vpd_kpa), 3) AS avg_vpd_kpa,
    ROUND(SUM(water_dispensed_liters), 2) AS total_water_liters,
    SUM(CASE WHEN overall_status = 'CRITICAL_ACTION' THEN 1 ELSE 0 END) AS critical_events
FROM farm_telemetry_logs
GROUP BY zone_id, crop_name;
