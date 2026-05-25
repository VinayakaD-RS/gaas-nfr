"""
Process GRM Script

Reads a list of entity IDs from a JSON array file, calls the processgrm API
for each entity individually, records response and time taken per request,
and prints latency/throughput stats at the end.

Config is driven by env_constants.py:
    GRM_WEB_URL     - hostname/IP (no port)
    GRM_WEB_PORT    - port (default 8080)
    GRM_INPUT_FILE  - path to JSON array file containing entity IDs
    GRM_ENTITY_TYPE - entity type to use in the request body
    GRM_OUTPUT_FILE - path where results JSON will be written
    TENANT_NAME     - tenant ID used in URL and headers
"""

import json
import os
import time
from datetime import datetime, timezone
from typing import List, Dict, Any

import requests

import env_constants

# =============================================================================
# CONSTANTS
# =============================================================================

BASE_URL = (
    f"http://{env_constants.ENV_NAME}:{env_constants.WEB_PORT}"
    f"/{env_constants.TENANT_NAME}/api2/grmappservice/processgrm"
)

HEADERS = {
    "Content-Type": "application/json",
    "x-rdp-version": "8.1",
    "x-rdp-clientId": "rdpclient",
    "x-rdp-tenantId": env_constants.TENANT_NAME,
    "x-rdp-userId": "system_user",
    "x-rdp-userRoles": '["systemadmin"]',
}


# =============================================================================
# HELPERS
# =============================================================================

def load_entity_ids(file_path: str) -> List[str]:
    """Load entity IDs from a JSON array file."""
    with open(file_path, "r", encoding="utf-8") as f:
        ids = json.load(f)
    if not isinstance(ids, list):
        raise ValueError(f"Expected a JSON array in {file_path}, got {type(ids)}")
    print(f"Loaded {len(ids)} entity IDs from '{file_path}'")
    return ids


def build_request_body(entity_id: str, entity_type: str) -> Dict[str, Any]:
    """Build the processgrm request body for a single entity."""
    return {
        "entity": {
            "id": entity_id,
            "type": entity_type,
        }
    }


def call_processgrm(entity_id: str) -> Dict[str, Any]:
    """
    Call the processgrm API for a single entity and return a result record.

    Returns:
        Dict containing entity_id, status_code, response, duration_ms,
        timestamp, and any error message.
    """
    body = build_request_body(entity_id, env_constants.GRM_ENTITY_TYPE)
    timestamp = datetime.now(timezone.utc).isoformat()
    start = time.perf_counter()

    result: Dict[str, Any] = {
        "entity_id": entity_id,
        "timestamp": timestamp,
        "duration_ms": None,
        "status_code": None,
        "response": None,
        "error": None,
    }

    try:
        resp = requests.post(BASE_URL, headers=HEADERS, json=body, timeout=30)
        elapsed_ms = (time.perf_counter() - start) * 1000
        result["duration_ms"] = round(elapsed_ms, 2)
        result["status_code"] = resp.status_code

        try:
            result["response"] = resp.json()
        except ValueError:
            result["response"] = resp.text

    except requests.exceptions.RequestException as exc:
        elapsed_ms = (time.perf_counter() - start) * 1000
        result["duration_ms"] = round(elapsed_ms, 2)
        result["error"] = str(exc)
        print(f"  [ERROR] {entity_id}: {exc}")

    return result


def save_results(results: List[Dict[str, Any]], output_path: str, chunk_size: int = 100) -> None:
    """Persist results list to JSON files, split into chunks of chunk_size."""
    base, ext = os.path.splitext(output_path)
    if not ext:
        ext = ".json"
    out_dir = os.path.dirname(output_path) if os.path.dirname(output_path) else "."
    os.makedirs(out_dir, exist_ok=True)

    total_chunks = (len(results) + chunk_size - 1) // chunk_size
    for i in range(total_chunks):
        chunk = results[i * chunk_size:(i + 1) * chunk_size]
        chunk_path = f"{base}_part{i + 1}{ext}"
        with open(chunk_path, "w", encoding="utf-8") as f:
            json.dump(chunk, f, indent=2, ensure_ascii=False)
        print(f"  Saved {len(chunk)} results to '{chunk_path}'")


def print_stats(results: List[Dict[str, Any]]) -> None:
    """Print latency and throughput statistics."""
    durations = [r["duration_ms"] for r in results if r["duration_ms"] is not None]
    successes = [r for r in results if r["status_code"] is not None and r["status_code"] < 400]
    errors = [r for r in results if r["error"] is not None or (r["status_code"] is not None and r["status_code"] >= 400)]

    if not durations:
        print("No timing data available.")
        return

    total_ms = sum(durations)
    avg_ms = total_ms / len(durations)
    min_ms = min(durations)
    max_ms = max(durations)

    # p50, p90, p99
    sorted_d = sorted(durations)
    n = len(sorted_d)
    p50 = sorted_d[int(n * 0.50)]
    p90 = sorted_d[int(n * 0.90)]
    p99 = sorted_d[min(int(n * 0.99), n - 1)]

    total_sec = total_ms / 1000
    throughput = len(durations) / total_sec if total_sec > 0 else float("inf")

    print("\n" + "=" * 60)
    print("                  PERFORMANCE SUMMARY")
    print("=" * 60)
    print(f"  Total requests   : {len(results)}")
    print(f"  Successful        : {len(successes)}")
    print(f"  Errors            : {len(errors)}")
    print(f"  Total time        : {total_sec:.2f}s")
    print(f"  Throughput        : {throughput:.2f} req/s")
    print("-" * 60)
    print(f"  Avg latency       : {avg_ms:.2f} ms")
    print(f"  Min latency       : {min_ms:.2f} ms")
    print(f"  Max latency       : {max_ms:.2f} ms")
    print(f"  p50 latency       : {p50:.2f} ms")
    print(f"  p90 latency       : {p90:.2f} ms")
    print(f"  p99 latency       : {p99:.2f} ms")
    print("=" * 60)


# =============================================================================
# MAIN
# =============================================================================

def main() -> None:
    entity_ids = load_entity_ids(env_constants.GRM_INPUT_FILE)
    results: List[Dict[str, Any]] = []
    total = len(entity_ids)

    print(f"\nCalling processgrm API at: {BASE_URL}\n")

    for idx, entity_id in enumerate(entity_ids, start=1):
        print(f"  [{idx}/{total}] Processing: {entity_id}", end=" ... ", flush=True)
        result = call_processgrm(entity_id)
        results.append(result)
        print(f"{result['status_code']} ({result['duration_ms']} ms)")

    print()
    save_results(results, env_constants.GRM_OUTPUT_FILE)
    print_stats(results)


if __name__ == "__main__":
    main()

