"""
Entrypoint for CPT316 Smart Farming Python OOP Backend (Member 2).

Usage:
  1. Start HTTP/REST API Server for Node-RED integration (default port 8000):
       python -m backend.main
       # or from inside backend/:
       python main.py

  2. Run standalone OOP console demonstration across crops & scenarios:
       python -m backend.main --demo

  3. Export formal JSON Schemas for Member 1 (Node-RED) and Member 3 (Java 17 / Dashboard UI):
       python -m backend.main --export-schemas
"""

from __future__ import annotations

import argparse
import json
import os
import signal
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

# Allow running directly as `python backend/main.py` or `python main.py`
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import uvicorn  # noqa: E402

from backend.engine import SmartFarmEngine  # noqa: E402
from backend.schemas import (  # noqa: E402
    SimulationScenario,
    TelemetryEvaluateRequest,
    TelemetryEvaluationResponse,
)


def run_cli_demo() -> None:
    """Executes an interactive console showcase of OOP polymorphism & scenarios."""
    engine = SmartFarmEngine()
    print("=" * 76)
    print(" CPT316 Smart Farming Core Backend - OOP Simulation Showcase (Member 2)")
    print("=" * 76)

    demo_cases: list[tuple[str, SimulationScenario]] = [
        ("zone-a", "normal"),
        ("zone-a", "drought_heatwave"),
        ("zone-b", "nutrient_acidic_drift"),
        ("zone-c", "overwatering"),
        ("zone-b", "sensor_fault"),
    ]

    for zone_id, scenario in demo_cases:
        result = engine.run_simulation_tick(zone_id=zone_id, scenario=scenario)
        print(
            f"\n[{result.zone_id.upper()}] Crop: {result.crop_profile} ({result.growth_stage})"
        )
        print(f"  Scenario       : {scenario}")
        print(
            f"  Overall Status : {result.overall_status} | "
            f"Health Index: {result.agronomic_metrics.crop_health_index}/100 | "
            f"VPD: {result.agronomic_metrics.vapor_pressure_deficit_kpa:.3f} kPa"
        )
        rec = result.persistence_record
        print(
            f"  Telemetry      : Moisture={rec.soil_moisture_pct}% | Temp={rec.ambient_temp_c}C | "
            f"RH={rec.relative_humidity_pct}% | pH={rec.soil_ph} | EC={rec.ec_ms} mS/cm"
        )
        for cmd in result.actuator_commands:
            state_str = (
                f"ACTIVE ({cmd.action}, {cmd.duty_cycle_pct}%, {cmd.duration_seconds}s, "
                f"{cmd.estimated_resource_amount} {cmd.resource_unit})"
                if cmd.is_active
                else f"IDLE ({cmd.action})"
            )
            print(f"  Actuator [{cmd.actuator_type:<18}]: {state_str}")
        for alert in result.alerts:
            print(f"  Alert    [{alert.severity:<8}] {alert.code}: {alert.message}")

    print("\n" + "=" * 76)
    print("Runtime Polymorphism Demo: Swapping Zone A from Lettuce -> Cili Kulai")
    print("=" * 76)
    updated_summary = engine.update_zone_crop(
        zone_id="zone-a", crop_key="chili_fertigation", growth_stage="fruiting"
    )
    swapped_eval = engine.run_simulation_tick(
        zone_id="zone-a", scenario="drought_heatwave"
    )
    print(
        f"  Zone A New Crop: {updated_summary.crop_name} ({updated_summary.scientific_name})"
    )
    print(
        f"  Post-Swap Heatwave Status: {swapped_eval.overall_status} | "
        f"Drip Action: {swapped_eval.actuator_commands[0].action} "
        f"({swapped_eval.actuator_commands[0].reason})"
    )


def export_json_schemas(output_dir: Path) -> None:
    """Exports Draft 2020-12 JSON Schema files for Member 1 and Member 3."""
    output_dir.mkdir(parents=True, exist_ok=True)
    req_path = output_dir / "telemetry_request.schema.json"
    resp_path = output_dir / "evaluation_response.schema.json"

    req_path.write_text(
        json.dumps(TelemetryEvaluateRequest.model_json_schema(), indent=2),
        encoding="utf-8",
    )
    resp_path.write_text(
        json.dumps(TelemetryEvaluationResponse.model_json_schema(), indent=2),
        encoding="utf-8",
    )
    print(f"Exported request schema  -> {req_path}")
    print(f"Exported response schema -> {resp_path}")


def _release_stale_backend_on_port(port: int) -> None:
    """If an older instance of this Smart Farming backend is holding `port`, stop it cleanly."""
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.4):
            pass
    except OSError:
        return  # Port is already free

    # Verify the existing listener is our own Smart Farming backend before stopping it
    is_our_service = False
    pids: set[int] = set()
    try:
        with urllib.request.urlopen(
            f"http://127.0.0.1:{port}/api/v1/health", timeout=1.0
        ) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
            is_our_service = (
                payload.get("service") == "smart-farming-python-oop-backend"
            )
            reported_pid = payload.get("pid")
            if isinstance(reported_pid, int) and reported_pid > 4:
                pids.add(reported_pid)
    except Exception:
        is_our_service = False

    if not is_our_service:
        print(
            f"[WARNING] Port {port} is already in use by another program. "
            f"Pass a different port (e.g. --port 8001) or close that program."
        )
        return

    if not pids and os.name == "nt":
        # Fallback for older server instances that did not yet expose `pid` in /health
        ps_proc = subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-Command",
                f"Get-NetTCPConnection -LocalPort {port} -State Listen -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        for token in ps_proc.stdout.split():
            try:
                pid = int(token.strip())
                if pid > 4 and pid != os.getpid():
                    pids.add(pid)
            except ValueError:
                continue

    if not pids and os.name == "nt":
        proc = subprocess.run(
            ["netstat", "-ano", "-p", "tcp"],
            capture_output=True,
            text=True,
            check=False,
        )
        suffix = f":{port}"
        for line in proc.stdout.splitlines():
            parts = line.split()
            if (
                len(parts) >= 5
                and parts[1].endswith(suffix)
                and parts[3].upper() == "LISTENING"
            ):
                try:
                    pid = int(parts[4])
                    if pid > 4 and pid != os.getpid():
                        pids.add(pid)
                except ValueError:
                    continue

    if pids:
        print(
            f"[Auto-Restart] Stopping previous Smart Farming backend on port {port} "
            f"(PID: {', '.join(str(p) for p in sorted(pids))})..."
        )
        for pid in pids:
            try:
                os.kill(pid, signal.SIGTERM)
            except OSError:
                pass

        for _ in range(25):
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=0.15):
                    time.sleep(0.1)
            except OSError:
                break


def main() -> None:
    parser = argparse.ArgumentParser(
        description="CPT316 Smart Farming Python OOP Backend (Member 2)"
    )
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Bind host address (use 0.0.0.0 for LAN Node-RED testing).",
    )
    parser.add_argument(
        "--port", type=int, default=8000, help="HTTP port (default: 8000)."
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run console OOP simulation showcase and exit.",
    )
    parser.add_argument(
        "--export-schemas",
        action="store_true",
        help="Export formal JSON schema files into ./contracts and exit.",
    )
    args = parser.parse_args()

    if args.export_schemas:
        export_json_schemas(PROJECT_ROOT / "contracts")
        return

    if args.demo:
        run_cli_demo()
        return

    _release_stale_backend_on_port(args.port)

    browser_host = "127.0.0.1" if args.host == "0.0.0.0" else args.host
    print(
        f"Starting CPT316 Smart Farming OOP Backend (bound to {args.host}:{args.port})"
    )
    print(f"Health Check URL                : http://{browser_host}:{args.port}/api/v1/health")
    print(f"Interactive OpenAPI / Swagger UI: http://{browser_host}:{args.port}/docs")
    uvicorn.run("backend.app:app", host=args.host, port=args.port, reload=False)


if __name__ == "__main__":
    main()
