"""
Sweep mode: auto-ramp concurrency round by round until a breaking point is
detected (error-rate spike, p95 latency blowup, or throughput plateau).

Depends only on grm_core (IDs, HTTP call, run output), grm_stats
(aggregation/printing), and env_constants (thresholds) - no single-run or
CLI concerns.
"""

import os
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import env_constants
import grm_core
import grm_stats


def run_sweep(
    run_id: Optional[str],
    ids_path: Optional[str],
    entities_path: Optional[str],
    start_concurrency: int,
    max_concurrency: int,
    step: int,
) -> None:
    entity_ids = grm_core.load_ids(ids_path, entities_path)
    pool = grm_core.IdPool(entity_ids)

    resolved_run_id, run_dir = grm_core.resolve_run_dir(run_id)
    started_at = datetime.now(timezone.utc).isoformat()

    session = grm_core.make_session(max_concurrency)
    print(f"\nSweep '{resolved_run_id}': calling {grm_core.BASE_URL}\n")

    concurrency = start_concurrency
    baseline_p95: Optional[float] = None
    best_throughput = 0.0
    plateau_rounds = 0
    rounds: List[Dict[str, Any]] = []
    break_reason: Optional[str] = None
    breaking_concurrency: Optional[int] = None

    for round_num in range(1, env_constants.SWEEP_MAX_ROUNDS + 1):
        if concurrency > max_concurrency:
            break_reason = "reached --max-concurrency without finding a break"
            break

        if pool.remaining() < env_constants.SWEEP_REQUESTS_PER_ROUND:
            break_reason = (
                f"ID pool exhausted after {round_num - 1} rounds "
                f"({pool.remaining()} unused IDs left, need {env_constants.SWEEP_REQUESTS_PER_ROUND} "
                f"per round) - no break detected, inconclusive"
            )
            break

        ids_for_round = pool.take(env_constants.SWEEP_REQUESTS_PER_ROUND)
        print(f"Round {round_num}:", end=" ")
        start = time.perf_counter()
        results = grm_core.run_concurrent(ids_for_round, concurrency, session)
        elapsed = time.perf_counter() - start

        stats = grm_stats.compute_round_stats(results, concurrency, elapsed)
        rounds.append(stats)
        grm_stats.print_round_summary(stats)

        if baseline_p95 is None and stats["p95_ms"] > 0:
            baseline_p95 = stats["p95_ms"]

        if stats["error_rate"] > env_constants.SWEEP_ERROR_RATE_THRESHOLD:
            break_reason = (
                f"error rate {stats['error_rate'] * 100:.1f}% exceeded "
                f"{env_constants.SWEEP_ERROR_RATE_THRESHOLD * 100:.0f}% threshold"
            )
            breaking_concurrency = concurrency
            break

        if baseline_p95 and stats["p95_ms"] > baseline_p95 * env_constants.SWEEP_LATENCY_DEGRADATION_FACTOR:
            break_reason = (
                f"p95 latency {stats['p95_ms']:.0f}ms exceeded "
                f"{env_constants.SWEEP_LATENCY_DEGRADATION_FACTOR}x baseline ({baseline_p95:.0f}ms)"
            )
            breaking_concurrency = concurrency
            break

        if stats["throughput_rps"] > best_throughput * 1.02:
            best_throughput = stats["throughput_rps"]
            plateau_rounds = 0
        else:
            plateau_rounds += 1
            if plateau_rounds >= env_constants.SWEEP_PLATEAU_ROUNDS:
                break_reason = (
                    f"throughput plateaued at ~{best_throughput:.2f} req/s "
                    f"for {plateau_rounds} consecutive rounds"
                )
                breaking_concurrency = concurrency
                break

        concurrency += step
    else:
        break_reason = f"reached SWEEP_MAX_ROUNDS ({env_constants.SWEEP_MAX_ROUNDS}) without finding a break"

    print("\n" + "=" * 60)
    print("                  SWEEP RESULT")
    print("=" * 60)
    print(f"  {break_reason}")
    if breaking_concurrency is not None:
        print(f"  Breaking concurrency: {breaking_concurrency}")
    print("=" * 60)

    manifest = {
        "run_id": resolved_run_id,
        "started_at": started_at,
        "finished_at": datetime.now(timezone.utc).isoformat(),
        "mode": "sweep",
        "target": grm_core.target_info(),
        "input": grm_core.input_info(ids_path, entities_path, sum(r["num_requests"] for r in rounds)),
        "config": {
            "start_concurrency": start_concurrency,
            "step": step,
            "max_concurrency": max_concurrency,
            "requests_per_round": env_constants.SWEEP_REQUESTS_PER_ROUND,
        },
        "outcome": {
            "break_reason": break_reason,
            "breaking_concurrency": breaking_concurrency,
            "rounds_completed": len(rounds),
        },
    }

    grm_core.write_json(os.path.join(run_dir, "manifest.json"), manifest)
    grm_core.write_json(os.path.join(run_dir, "rounds.json"), rounds)
