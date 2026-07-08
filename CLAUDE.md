# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project overview

A load/stress-testing CLI for Riversand/Syndigo's GRM app service. `gaas-nfr/process_grm.py` loads a pool of entity IDs, fires requests at the `processgrm` API, and reports latency/throughput/error stats — in two modes:

- **Single run** (default): a fixed number of requests at a fixed concurrency.
- **Sweep** (`--sweep`): auto-ramps concurrency round by round until it detects the API's breaking point (error-rate spike, p95 latency blowup, or throughput plateau).

Every invocation writes its own output folder under `data/runs/<run-id>/` (`manifest.json` + `results.json` or `rounds.json`), so runs can be compared later. See `gaas-nfr/README.md` for the full CLI flag reference and how sweep mode decides where the API breaks.

## Running the script

```
cd gaas-nfr
python3 process_grm.py --concurrency 20 --requests 500
python3 process_grm.py --sweep
python3 process_grm.py --help
```

Requires the `requests` package (the only third-party dependency; there is no requirements.txt — install with `pip install requests` if recreating the environment). A `.venv` already exists at the repo root. Target environment, tenant, and entity type come from `gaas-nfr/env_constants.py` — edit that file to point at a different environment.

## Architecture

- **`gaas-nfr/env_constants.py`** — configuration used by `grm_core.py`/`grm_sweep.py`: target host/port/tenant (`ENV_NAME`, `WEB_PORT`, `TENANT_NAME`), file paths (`ENTITIES_FILE`, `GRM_INPUT_FILE`, `GRM_OUTPUT_FILE`, `RUNS_DIR`), the entity type used in requests (`GRM_ENTITY_TYPE`), CLI defaults (`DEFAULT_CONCURRENCY`, `DEFAULT_REQUESTS`), and sweep-mode thresholds (`SWEEP_START_CONCURRENCY`, `SWEEP_CONCURRENCY_STEP`, `SWEEP_MAX_CONCURRENCY`, `SWEEP_REQUESTS_PER_ROUND`, `SWEEP_MAX_ROUNDS`, `SWEEP_ERROR_RATE_THRESHOLD`, `SWEEP_LATENCY_DEGRADATION_FACTOR`, `SWEEP_PLATEAU_ROUNDS`). It also contains a large block of settings (`ORPHAN_TYPE`, `PARENT_ENTITY_TYPE`, `MAX_WORKERS`/`FILE_WORKERS`, output folder paths) for an unrelated "Orphan Finder and Cleanup" tool — these are **not** consumed by any of the modules below.

  The script is split into single-responsibility modules — each can be read, debugged, or extended independently:

  - **`process_grm.py`** — CLI entrypoint only: builds the `argparse` parser and dispatches to `grm_single_run.run_single()` or `grm_sweep.run_sweep()` with plain arguments. No request/stats/IO logic here, so `--help`/flag parsing can be checked in isolation.
  - **`grm_core.py`** — shared plumbing both modes build on: entity-ID loading (`load_ids`, `extract_and_save_entity_ids`), `IdPool` (hands out each ID once, raises rather than reusing/wrapping), the processgrm HTTP call (`call_processgrm`, `run_concurrent`, a `ThreadPoolExecutor` sized to the caller's concurrency), and run-output bookkeeping (`resolve_run_dir`, `write_json`, `target_info`, `input_info`). `load_ids(ids_path, entities_path)`: `ids_path` (flat JSON array of ID strings) takes precedence if given; otherwise `entities_path` (default `env_constants.ENTITIES_FILE` = `data/entities.json`) is extracted via `extract_and_save_entity_ids`, which overwrites `GRM_INPUT_FILE` before loading it. Every request uses `env_constants.GRM_ENTITY_TYPE` — the per-entity `type` field in an entities file is never read.
  - **`grm_stats.py`** — pure latency/error/throughput aggregation and printing (`compute_stats`, `compute_round_stats`, `print_stats`, `print_round_summary`) over plain dicts/lists; no dependency on `requests` or `env_constants`.
  - **`grm_single_run.py`** — single-run mode: `run_single()` takes `request_count` IDs (default: all loaded IDs) from the pool and fires them at a fixed `concurrency` (default 1, i.e. sequential) via `grm_core.run_concurrent`. Writes `manifest.json` + `results.json`. Depends only on `grm_core` and `grm_stats`.
  - **`grm_sweep.py`** — sweep mode: `run_sweep()` runs rounds of `SWEEP_REQUESTS_PER_ROUND` (default 100) requests each, starting at `start_concurrency` and increasing by `step` each round, until it trips an error-rate threshold, a p95-latency-vs-baseline threshold, a throughput plateau, hits `max_concurrency`/`SWEEP_MAX_ROUNDS`, or runs out of unused IDs. Writes `manifest.json` + `rounds.json`. Depends only on `grm_core`, `grm_stats`, and `env_constants` (thresholds).

  Both modes write to a fresh `data/runs/<run-id>/` folder (`run_id`, default `gaas-nfr-test-<timestamp>`); an existing run-id folder is never overwritten. Every function in `grm_core`/`grm_stats`/`grm_single_run`/`grm_sweep` takes plain arguments (no `argparse.Namespace`), so any of them can be called directly from a debugger or REPL without going through the CLI.
- **Path resolution**: `env_constants.py` paths (e.g. `data/entities.json`) are relative to the repo root. `grm_core.py` resolves them via `_data_path()`, which derives `_REPO_ROOT` as the parent of the script's own directory (`gaas-nfr/gaas-nfr/` → `gaas-nfr/`), so the script works regardless of the shell's current working directory, and relative `--ids`/`--entities` paths resolve against the repo root too.
- **Header/tenant mismatch risk**: `HEADERS` in `grm_core.py` hardcodes `"x-rdp-tenantId": "cx360dev03"` separately from `env_constants.TENANT_NAME` (used to build `BASE_URL`). If you repoint `TENANT_NAME` at a different tenant, update this header manually too. `HEADERS` also sets `"connection": "close"`, forcing a fresh TCP/TLS handshake per request — breaking-point numbers from sweep mode reflect a client with no keep-alive.

## Data files (`data/`)

- `entities.json` / `entities2.json` — source lists of `{id, type}` entities (input, not regenerated by the script).
- `grm-entity-ids.json` — flat array of entity IDs; overwritten whenever `--entities` is used.
- `runs/<run-id>/` — per-run output: `manifest.json` (run id, timestamps, mode, target, input source, config, outcome stats) and either `results.json` (single run, raw per-request records) or `rounds.json` (sweep, per-round aggregated stats).
- `grm-results*.json`, `results.txt` — leftover output from a prior, simpler version of this script; not written by the current `process_grm.py`.

## Security note

`gaas-nfr/env_constants.py` currently contains a live-looking Azure AD `BEARER_TOKEN` (a JWT) committed to git history. Treat it as compromised — do not reuse it, and flag to the user before adding any new secrets to this file. Prefer environment variables or an untracked local file for credentials going forward.
