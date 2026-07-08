"""
Latency/error/throughput stats for processgrm result batches.

Pure functions over plain dicts/lists - no dependency on env_constants,
requests, or how the results were produced. Kept separate from
grm_core.py so stats math and formatting can be tested/debugged in
isolation from request execution and ID/run-output plumbing.
"""

from typing import Any, Dict, List


def _percentiles(durations: List[float]) -> Dict[str, float]:
    sorted_d = sorted(durations)
    n = len(sorted_d)
    if n == 0:
        return {"p50_ms": 0.0, "p95_ms": 0.0, "p99_ms": 0.0}
    return {
        "p50_ms": round(sorted_d[int(n * 0.50)], 2),
        "p95_ms": round(sorted_d[min(int(n * 0.95), n - 1)], 2),
        "p99_ms": round(sorted_d[min(int(n * 0.99), n - 1)], 2),
    }


def _find_errors(results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [
        r for r in results
        if r["error"] is not None or (r["status_code"] is not None and r["status_code"] >= 400)
    ]


def compute_stats(results: List[Dict[str, Any]], elapsed_sec: float) -> Dict[str, Any]:
    """Aggregate latency/error/throughput stats for a batch of results."""
    durations = [r["duration_ms"] for r in results if r["duration_ms"] is not None]
    errors = _find_errors(results)

    stats: Dict[str, Any] = {
        "num_requests": len(results),
        "errors": len(errors),
        "error_rate": round(len(errors) / len(results), 4) if results else 0.0,
        "throughput_rps": round(len(results) / elapsed_sec, 2) if elapsed_sec > 0 else 0.0,
        "avg_ms": round(sum(durations) / len(durations), 2) if durations else 0.0,
        "min_ms": round(min(durations), 2) if durations else 0.0,
        "max_ms": round(max(durations), 2) if durations else 0.0,
    }
    stats.update(_percentiles(durations))
    return stats


def compute_round_stats(results: List[Dict[str, Any]], concurrency: int, elapsed_sec: float) -> Dict[str, Any]:
    """Like compute_stats, but tagged with the round's concurrency and a few sample errors."""
    stats = compute_stats(results, elapsed_sec)
    stats["concurrency"] = concurrency
    errors = _find_errors(results)
    stats["sample_errors"] = [
        {"entity_id": r["entity_id"], "status_code": r["status_code"], "error": r["error"]}
        for r in errors[:5]
    ]
    return stats


def print_stats(stats: Dict[str, Any]) -> None:
    """Print latency and throughput statistics."""
    print("\n" + "=" * 60)
    print("                  PERFORMANCE SUMMARY")
    print("=" * 60)
    print(f"  Total requests    : {stats['num_requests']}")
    print(f"  Errors            : {stats['errors']} ({stats['error_rate'] * 100:.1f}%)")
    print(f"  Throughput        : {stats['throughput_rps']:.2f} req/s")
    print("-" * 60)
    print(f"  Avg latency       : {stats['avg_ms']:.2f} ms")
    print(f"  Min latency       : {stats['min_ms']:.2f} ms")
    print(f"  Max latency       : {stats['max_ms']:.2f} ms")
    print(f"  p50 latency       : {stats['p50_ms']:.2f} ms")
    print(f"  p95 latency       : {stats['p95_ms']:.2f} ms")
    print(f"  p99 latency       : {stats['p99_ms']:.2f} ms")
    print("=" * 60)


def print_round_summary(stats: Dict[str, Any]) -> None:
    print(
        f"  concurrency={stats['concurrency']:<4} "
        f"requests={stats['num_requests']:<5} "
        f"errors={stats['errors']:<4} ({stats['error_rate'] * 100:.1f}%) "
        f"throughput={stats['throughput_rps']:.2f} req/s "
        f"p50={stats['p50_ms']:.0f}ms p95={stats['p95_ms']:.0f}ms p99={stats['p99_ms']:.0f}ms"
    )
