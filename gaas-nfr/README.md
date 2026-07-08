# process_grm.py

Load/stress-tests the `processgrm` API. Calls it concurrently for a batch of
entity IDs and reports latency, throughput, and error stats — either as a
single fixed-concurrency run, or as an automatic sweep that ramps concurrency
up until it finds the API's breaking point.

## Setup

```
cd gaas-nfr
python3 process_grm.py --help
```

Requires the `requests` package (`pip install requests`). Target
environment, tenant, and entity type come from `env_constants.py` — edit
that file to point at a different environment.

## Single run

Fires a fixed number of requests at a fixed concurrency, all at once:

```
python process_grm.py --concurrency 20 --requests 500
```

Concurrency=1 behaves like a plain sequential run (today's original
behavior), just implemented via a one-worker thread pool.

## Sweep mode — finding the breaking point

```
python process_grm.py --sweep
```

Concurrency = how many requests are in flight to the API at the same
moment. A sweep runs a series of rounds, each one firing a fixed-size batch
of requests (`SWEEP_REQUESTS_PER_ROUND`, default 100) at a higher
concurrency than the last (`--start-concurrency`, `--step`), and measures
error rate / p50-p95-p99 latency / throughput for that round alone. Round 1's
p95 latency becomes the baseline every later round is compared against.

**Worked example** (illustrative numbers, not a real run):

| Round | Concurrency | Requests | Errors | p95 latency | Throughput |
|---|---|---|---|---|---|
| 1 | 5 | 100 | 0 | 200ms (baseline) | 24 req/s |
| 2 | 10 | 100 | 0 | 210ms | 46 req/s |
| 3 | 15 | 100 | 0 | 340ms | 55 req/s |
| 4 | 20 | 100 | 2 | 900ms | 58 req/s |
| 5 | 25 | 100 | 9 | 2400ms | 40 req/s |

Each round takes 100 fresh (never-used) IDs, fires them at that round's
concurrency, waits for all 100 to finish, then measures that round's stats
before moving on. After every round, the sweep checks the three conditions
below and stops the moment **any** of them trips:

1. **Error rate** — did more than 5% of this round's requests fail? Round
   5: 9/100 = 9% → **trips**.
2. **Latency blowup** — is this round's p95 more than 3x round 1's baseline
   p95? Round 5: 2400ms vs 200ms baseline = 12x → **also trips**.
3. **Throughput plateau** — has throughput failed to improve for 2 rounds
   straight even as concurrency keeps rising? (Round 4→5 actually *dropped*,
   from 58 to 40 — another overload signal.)

In this example the sweep stops after round 5 and reports: *"broke at
concurrency=25 — error rate 9% exceeded 5% threshold, p95 latency 12x
baseline."* That concurrency level (or just below it, round 4's 20) is the
practical breaking point.

The full break-condition rules, in general terms:

1. **Error rate** — more than `SWEEP_ERROR_RATE_THRESHOLD` (default 5%) of
   the round's requests failed (non-2xx or a connection error).
2. **Latency blowup** — this round's p95 exceeds
   `SWEEP_LATENCY_DEGRADATION_FACTOR` (default 3x) times round 1's baseline
   p95.
3. **Throughput plateau** — throughput (req/s) fails to improve for
   `SWEEP_PLATEAU_ROUNDS` (default 2) consecutive rounds even though
   concurrency keeps rising — a classic saturation signal, since it means
   added concurrent callers aren't translating into more completed work.

Whichever trips first is reported as the breaking point, along with the
concurrency level it happened at.

Two other ways a sweep can end, unrelated to the API actually breaking:

- It reaches `--max-concurrency` (or the safety cap `SWEEP_MAX_ROUNDS`)
  without ever tripping the above — reported as "no break found in the
  range tested." Raise the ceiling to push further.
- It runs out of unique entity IDs before tripping the above (see below) —
  reported as "ID pool exhausted, inconclusive." Supply more IDs to keep
  going.

## Entity ID source: `--ids` vs `--entities`

- `--entities <path>` (**default**, defaults to `data/entities.json`): a
  JSON array of `{"id": ..., "type": ...}` objects. IDs are extracted from
  it first (overwriting `data/grm-entity-ids.json`), then loaded.
- `--ids <path>`: a flat JSON array of ID strings, e.g.
  `["id-1", "id-2", ...]`. Loaded directly, no extraction step. Use this
  when you already have an extracted ID list and want to skip re-extracting.

The two flags are mutually exclusive. Whichever source is used, every
request uses `env_constants.GRM_ENTITY_TYPE` for the entity type — the
per-entity `type` field in an `--entities` file is not read.

Relative paths passed to `--ids`/`--entities` are resolved against the repo
root (the parent of `gaas-nfr/`), same as every other path in this script —
so use `--entities data/entities2.json`, not `../data/entities2.json`, no
matter which directory you run the command from. Absolute paths work as-is.

## No entity is ever reprocessed

Every entity ID is consumed at most once per run — single run or sweep.
There is no cycling or wraparound. This means:

- A single run needs at least as many unused IDs as `--requests` asks for.
  If it doesn't have enough, it fails immediately with a clear error before
  making any requests, rather than reusing IDs or silently sending fewer
  requests than asked for.
- A sweep's total reach is bounded by the size of the ID pool: each round
  permanently consumes `SWEEP_REQUESTS_PER_ROUND` IDs. With the default
  1,000-ID sample dataset (`data/entities.json`), a sweep runs out after
  about 10 rounds. Supply a larger dataset (up to ~20,000 IDs) via `--ids`
  or `--entities` to sweep further before hitting the ID pool limit instead
  of the API's actual breaking point.

## Output: comparing runs

Every invocation — single run or sweep — writes to its own folder:

```
data/runs/<run-id>/
```

`<run-id>` comes from `--run-id`, or if omitted, is auto-generated as
`gaas-nfr-test-<YYYYMMDD-HHMMSS>`. If the folder already exists, the run
refuses to proceed rather than overwrite it — pick a different `--run-id`.

Inside that folder:

- **`manifest.json`** — the file to use for comparing runs: run id,
  timestamps, mode (`single`/`sweep`), target API, which ID source was used
  and how many IDs it consumed, the concurrency/request configuration, and
  the outcome (full stats for a single run; break reason + breaking
  concurrency + rounds completed for a sweep). Small and structured — easy
  to load several of these side by side.
- **`results.json`** (single run only) — the raw per-request records
  (entity ID, status code, duration, error, timestamp).
- **`rounds.json`** (sweep only) — per-round aggregated stats plus a few
  sample errors from each round.

## CLI flags

| Flag | Applies to | Default | Description |
|---|---|---|---|
| `--concurrency` | single run | 1 | Concurrent workers |
| `--requests` | single run | all loaded IDs | Total requests to make |
| `--entities` | both | `data/entities.json` | `{id,type}`-object source file (extracted first) |
| `--ids` | both | — | Flat ID-array source file |
| `--run-id` | both | `gaas-nfr-test-<timestamp>` | Output folder name under `data/runs/` |
| `--sweep` | — | off | Switch to sweep mode |
| `--start-concurrency` | sweep | 5 | Starting concurrency |
| `--step` | sweep | 5 | Concurrency increase per round |
| `--max-concurrency` | sweep | 200 | Concurrency ceiling |

Sweep thresholds (`SWEEP_REQUESTS_PER_ROUND`, `SWEEP_ERROR_RATE_THRESHOLD`,
`SWEEP_LATENCY_DEGRADATION_FACTOR`, `SWEEP_PLATEAU_ROUNDS`,
`SWEEP_MAX_ROUNDS`) are configured in `env_constants.py`, not as CLI flags.

## Known caveats

- `HEADERS["x-rdp-tenantId"]` in `process_grm.py` is hardcoded separately
  from `env_constants.TENANT_NAME`. If you repoint `TENANT_NAME` at a
  different tenant, update this header too.
- `HEADERS` sets `"connection": "close"`, forcing a fresh TCP/TLS handshake
  per request. Under concurrency this adds connection-setup overhead on top
  of whatever `processgrm` itself takes, so breaking-point numbers reflect a
  client with no keep-alive.
