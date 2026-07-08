"""
Process GRM CLI

Load/stress-tests the processgrm API in two modes:

  Single run (default):
      python process_grm.py --concurrency 20 --requests 500

  Sweep (auto-ramp concurrency until a breaking point is detected):
      python process_grm.py --sweep

Every run writes its results to its own folder under data/runs/<run-id>/
(manifest.json + results.json or rounds.json) so runs can be compared later.
See gaas-nfr/README.md for the full CLI flag reference and how sweep mode
decides where the API breaks.

This module only parses CLI arguments and dispatches into grm_single_run /
grm_sweep, which hold the actual mode logic (built on grm_core and
grm_stats) and can be exercised directly from a debugger or REPL without
going through argparse.
"""

import argparse

import env_constants
import grm_single_run
import grm_sweep


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Load/stress-test the processgrm API.")
    parser.add_argument(
        "--concurrency", type=int, default=env_constants.DEFAULT_CONCURRENCY,
        help="Number of concurrent workers for a single run (default: %(default)s)",
    )
    parser.add_argument(
        "--requests", type=int, default=env_constants.DEFAULT_REQUESTS,
        help="Total number of requests to make (default: all loaded IDs)",
    )
    parser.add_argument(
        "--run-id", type=str, default=None,
        help="Name for this run's output folder under data/runs/ (default: gaas-nfr-test-<timestamp>)",
    )

    id_source = parser.add_mutually_exclusive_group()
    id_source.add_argument(
        "--ids", type=str, default=None,
        help="Flat JSON array of entity ID strings",
    )
    id_source.add_argument(
        "--entities", type=str, default=None,
        help=f"JSON array of {{id, type}} objects; extracted to a flat ID list before use "
             f"(default: {env_constants.ENTITIES_FILE})",
    )

    parser.add_argument(
        "--sweep", action="store_true",
        help="Auto-ramp concurrency round by round until a breaking point is detected",
    )
    parser.add_argument(
        "--start-concurrency", type=int, default=env_constants.SWEEP_START_CONCURRENCY,
        help="Sweep: starting concurrency (default: %(default)s)",
    )
    parser.add_argument(
        "--max-concurrency", type=int, default=env_constants.SWEEP_MAX_CONCURRENCY,
        help="Sweep: concurrency ceiling if no break is found first (default: %(default)s)",
    )
    parser.add_argument(
        "--step", type=int, default=env_constants.SWEEP_CONCURRENCY_STEP,
        help="Sweep: concurrency increase per round (default: %(default)s)",
    )
    return parser


def main() -> None:
    args = build_arg_parser().parse_args()
    if args.sweep:
        grm_sweep.run_sweep(
            run_id=args.run_id,
            ids_path=args.ids,
            entities_path=args.entities,
            start_concurrency=args.start_concurrency,
            max_concurrency=args.max_concurrency,
            step=args.step,
        )
    else:
        grm_single_run.run_single(
            concurrency=args.concurrency,
            request_count=args.requests,
            run_id=args.run_id,
            ids_path=args.ids,
            entities_path=args.entities,
        )


if __name__ == "__main__":
    main()
