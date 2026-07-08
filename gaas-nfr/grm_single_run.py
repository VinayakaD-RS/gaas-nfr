"""
Single-run mode: fire a fixed number of requests at a fixed concurrency.

Depends only on grm_core (IDs, HTTP call, run output) and grm_stats
(aggregation/printing) - no sweep-mode or CLI concerns.
"""

import os
import time
from datetime import datetime, timezone
from typing import Optional

import grm_core
import grm_stats


def run_single(
    concurrency: int,
    request_count: Optional[int],
    run_id: Optional[str],
    ids_path: Optional[str],
    entities_path: Optional[str],
) -> None:
    entity_ids = grm_core.load_ids(ids_path, entities_path)
    pool = grm_core.IdPool(entity_ids)
    request_count = request_count if request_count is not None else pool.remaining()
    ids_to_call = pool.take(request_count)

    resolved_run_id, run_dir = grm_core.resolve_run_dir(run_id)
    started_at = datetime.now(timezone.utc).isoformat()

    session = grm_core.make_session(concurrency)
    print(f"\nRun '{resolved_run_id}': calling {grm_core.BASE_URL}")
    print(f"  concurrency={concurrency} requests={len(ids_to_call)}\n")

    start = time.perf_counter()
    results = grm_core.run_concurrent(ids_to_call, concurrency, session)
    elapsed = time.perf_counter() - start

    stats = grm_stats.compute_stats(results, elapsed)
    grm_stats.print_stats(stats)

    manifest = {
        "run_id": resolved_run_id,
        "started_at": started_at,
        "finished_at": datetime.now(timezone.utc).isoformat(),
        "mode": "single",
        "target": grm_core.target_info(),
        "input": grm_core.input_info(ids_path, entities_path, len(ids_to_call)),
        "config": {
            "concurrency": concurrency,
            "requests": len(ids_to_call),
        },
        "outcome": stats,
    }

    grm_core.write_json(os.path.join(run_dir, "manifest.json"), manifest)
    grm_core.write_json(os.path.join(run_dir, "results.json"), results)
