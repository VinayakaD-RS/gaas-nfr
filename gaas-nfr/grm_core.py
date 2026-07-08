"""
Shared plumbing for load/stress-testing the processgrm API: entity-ID
loading, the processgrm HTTP call, and run-output bookkeeping.

No argparse/CLI concerns here - every function takes plain arguments, so it
can be called directly (e.g. from a debugger or a REPL). Stats math lives in
grm_stats.py; the single-run and sweep orchestration live in
grm_single_run.py and grm_sweep.py respectively, both built on top of this
module.
"""

import json
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import requests
from requests.adapters import HTTPAdapter

import env_constants

# =============================================================================
# CONSTANTS
# =============================================================================

# Resolve data/ paths relative to this script file so the script works
# regardless of the working directory the shell is set to.
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))   # .../gaas-nfr/gaas-nfr/
_REPO_ROOT = os.path.dirname(_SCRIPT_DIR)                  # .../gaas-nfr/


def _data_path(relative: str) -> str:
    """Return an absolute path for any data/* path, relative to the repo root."""
    if os.path.isabs(relative):
        return relative
    return os.path.join(_REPO_ROOT, relative)


BASE_URL = (
    f"http://{env_constants.ENV_NAME}:{env_constants.WEB_PORT}"
    f"/{env_constants.TENANT_NAME}/api2/grmappservice/processgrm"
)

HEADERS = {
    "Content-Type": "application/json",
    "connection": "close",
    "x-rdp-version": "8.1",
    "x-rdp-clientId": "rdpclient",
    "x-rdp-tenantId": "cx360dev03",
    "x-rdp-userId": "system_user"
}


# =============================================================================
# ENTITY / ID LOADING
# =============================================================================

def load_entity_ids(file_path: str) -> List[str]:
    """Load entity IDs from a flat JSON array file."""
    with open(file_path, "r", encoding="utf-8") as f:
        ids = json.load(f)
    if not isinstance(ids, list):
        raise ValueError(f"Expected a JSON array in {file_path}, got {type(ids)}")
    print(f"Loaded {len(ids)} entity IDs from '{file_path}'")
    return ids


def extract_and_save_entity_ids(entities_file: str, output_file: str) -> List[str]:
    """
    Read entities.json (array of {id, type} objects), extract all IDs,
    write them as a plain JSON array to output_file, and return the list.
    """
    with open(entities_file, "r", encoding="utf-8") as f:
        entities = json.load(f)
    if not isinstance(entities, list):
        raise ValueError(f"Expected a JSON array in {entities_file}, got {type(entities)}")
    ids = [e["id"] for e in entities if "id" in e]
    print(f"Extracted {len(ids)} entity IDs from '{entities_file}'")

    out_dir = os.path.dirname(output_file) if os.path.dirname(output_file) else "."
    os.makedirs(out_dir, exist_ok=True)
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(ids, f, indent=2, ensure_ascii=False)
    print(f"Saved entity IDs to '{output_file}'")
    return ids


def load_ids(ids_path: Optional[str], entities_path: Optional[str]) -> List[str]:
    """
    Resolve an --ids or --entities source into a flat list of entity IDs.

    `ids_path` takes precedence if given; otherwise `entities_path` (or the
    env_constants default) is extracted first.
    """
    if ids_path:
        return load_entity_ids(_data_path(ids_path))
    entities_file = _data_path(entities_path or env_constants.ENTITIES_FILE)
    grm_input_file = _data_path(env_constants.GRM_INPUT_FILE)
    extract_and_save_entity_ids(entities_file, grm_input_file)
    return load_entity_ids(grm_input_file)


class IdPool:
    """Hands out never-before-used entity IDs; refuses to reuse or wrap around."""

    def __init__(self, entity_ids: List[str]):
        self._ids = entity_ids
        self._next = 0

    def remaining(self) -> int:
        return len(self._ids) - self._next

    def take(self, n: int) -> List[str]:
        if n > self.remaining():
            raise ValueError(
                f"Requested {n} requests but only {self.remaining()} unused entity IDs "
                f"remain (out of {len(self._ids)} loaded). Supply more IDs or lower the request count."
            )
        batch = self._ids[self._next:self._next + n]
        self._next += n
        return batch


# =============================================================================
# REQUEST EXECUTION
# =============================================================================

def build_request_body(entity_id: str, entity_type: str) -> Dict[str, Any]:
    """Build the processgrm request body for a single entity."""
    return {
        "params": {
            "isDetailsRequired": True
        },
        "entity": {
            "id": entity_id,
            "type": entity_type,
        }
    }


def make_session(pool_size: int) -> requests.Session:
    """A Session with a connection pool sized to the concurrency it'll be used at."""
    session = requests.Session()
    adapter = HTTPAdapter(pool_connections=pool_size, pool_maxsize=pool_size)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    return session


def call_processgrm(entity_id: str, session: Optional[requests.Session] = None) -> Dict[str, Any]:
    """
    Call the processgrm API for a single entity and return a result record.

    Returns:
        Dict containing entity_id, status_code, response, duration_ms,
        timestamp, and any error message.
    """
    body = build_request_body(entity_id, env_constants.GRM_ENTITY_TYPE)
    timestamp = datetime.now(timezone.utc).isoformat()
    start = time.perf_counter()
    client = session or requests

    result: Dict[str, Any] = {
        "entity_id": entity_id,
        "timestamp": timestamp,
        "duration_ms": None,
        "status_code": None,
        "response": None,
        "error": None,
    }

    try:
        resp = client.post(BASE_URL, headers=HEADERS, json=body, timeout=30)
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


def run_concurrent(entity_ids: List[str], concurrency: int, session: requests.Session) -> List[Dict[str, Any]]:
    """Fire one call_processgrm per entity_id, at most `concurrency` in flight at once.

    Logs progress every 1/10th of entity_ids as results actually complete, so
    output appears throughout the run instead of only at the end.
    """
    total = len(entity_ids)
    checkpoint = max(1, total // 10)
    results = []

    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        futures = [pool.submit(call_processgrm, entity_id, session) for entity_id in entity_ids]
        for done, future in enumerate(as_completed(futures), start=1):
            results.append(future.result())
            if done % checkpoint == 0 or done == total:
                print(f"  Processed {done}/{total} requests ({done * 100 // total}%)", flush=True)

    return results


# =============================================================================
# RUN OUTPUT
# =============================================================================

def resolve_run_dir(run_id: Optional[str]) -> Tuple[str, str]:
    """Pick (or generate) a run id and create its output folder. Refuses to overwrite."""
    resolved_id = run_id or f"gaas-nfr-test-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
    run_dir = os.path.join(_data_path(env_constants.RUNS_DIR), resolved_id)
    if os.path.exists(run_dir):
        raise FileExistsError(
            f"Run id '{resolved_id}' already exists at '{run_dir}'. Pass a different --run-id."
        )
    os.makedirs(run_dir)
    return resolved_id, run_dir


def write_json(path: str, data: Any) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"Saved '{path}'")


def target_info() -> Dict[str, Any]:
    return {
        "base_url": BASE_URL,
        "tenant": env_constants.TENANT_NAME,
        "entity_type": env_constants.GRM_ENTITY_TYPE,
    }


def input_info(ids_path: Optional[str], entities_path: Optional[str], ids_consumed: int) -> Dict[str, Any]:
    return {
        "source_type": "ids" if ids_path else "entities",
        "source_file": ids_path or (entities_path or env_constants.ENTITIES_FILE),
        "ids_consumed": ids_consumed,
    }
