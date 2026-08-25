# quilt-state

Persistent state for the Quilt ecosystem. Atomic JSON/JSONL writes,
schema versioning, and a `StateManager` that knows the standard
Quilt file layout.

This is one of the small, focused repos that compose the Quilt.
It was extracted from `quilt-substrate` as part of the v4.0 split
(see commit history).

## Why this exists

Every Quilt component needs persistence:
- The cowboy needs hash-chained memory
- The Wilson profiles need to survive a restart
- The LinUCB weights need to survive a restart
- The witness log needs to be queryable across runs
- The bus history needs to be replayable

If each component reinvents persistence, the disk format drifts and
the cowboy's audit trail becomes unreliable. A single state library
keeps the format consistent.

## What it provides

- `atomic_write_json(path, payload)` — write a JSON file atomically
- `atomic_write_jsonl(path, records)` — write a JSONL file atomically
- `append_jsonl(path, record)` — append a single record
- `load_json(path)` / `load_jsonl(path)` — load with missing-file safety
- `check_schema(d, expected, kind)` — refuse to silently corrupt
- `StateManager(state_dir)` — manages the standard Quilt file layout

## Standard Quilt file layout

```
state_dir/
    wilson.json         # Wilson profiles
    linucb.json         # LinUCB weights
    witness.jsonl       # Witness events (append-only)
    cowboy.jsonl        # Cowboy memory (append-only)
    bus.jsonl           # Bus event history (append-only)
    bridge/             # Saddle ledger (managed by quilt-saddle-bridge)
        ledger.jsonl
        frozens/
```

## Why JSON?

- Human-readable (`cat`, `jq`)
- Schema-versioned (refuse to load unknown schemas)
- Easy to inspect, easy to migrate
- No database, no migrations, no schema lock-in

## Why JSONL?

- Append-only (good for logs, witness, cowboy memory)
- Easy to `wc -l`, easy to `grep`
- Each line is independent — no parsing of the whole file
- Streaming reads possible

## Why atomic write?

- Write to .tmp, then rename — no partial writes on crash
- No .tmp files left over
- Always either the old version or the new version, never half

## Why schema versioning?

- If the format changes, the load fails loudly
- The cowboy can run a migration instead of silently corrupting
- Refusing to load is honest; silently loading is not

## Installation

This is one of the Quilt's composable pieces. It's not on PyPI.
To use it, add to your path:

```python
import sys
sys.path.insert(0, "/path/to/quilt-state/src")
from quilt_state import StateManager, atomic_write_json
```

## Test count

19 tests, all passing.

## Version

1.0.0 — extracted from quilt-substrate v4.0-cowboy-loop.
