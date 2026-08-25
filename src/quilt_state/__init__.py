"""quilt_state — Persistent state with atomic JSON writes and schema versioning.

This is a small library. The Quilt components (Wilson profiles, LinUCB
weights, witness events) use it for persistence. The library knows
about:

- Atomic JSON write (write to .tmp, then rename)
- Atomic JSONL write
- Schema versioning (refuse to load unknown schemas)
- A `StateManager` that knows the standard Quilt file layout

The library does NOT know about:
- Wilson profiles (just a generic structure with `obs` dict)
- LinUCB weights (just a generic structure with `models` dict)
- Witness events (just JSONL records)

The library CAN round-trip those structures because they expose
`to_dict` / `from_dict`-compatible interfaces. The casting-call plugin
and LinUCB plugin are responsible for adapting their internal state to
a dict-of-dicts shape.

Why split this out? Because every Quilt component needs persistence.
If each component reinvents it, the cowboy's state layer becomes a
spaghetti of ad-hoc writers. A single state library keeps the disk
format consistent.

## Why JSON / JSONL?

- **JSON**: human-readable, schema-versioned, easy to inspect with `jq`
- **JSONL**: append-only, easy to `wc -l`, easy to `grep`
- **Atomic rename**: write-temp-then-rename, no .tmp left over
- **Schema versioning**: refuse to silently corrupt on upgrade

## Why split out as a separate repo?

Because the persistence layer is a self-contained concern. It does
not depend on the substrate. It does not depend on the plugin. It
does not depend on the cowboy. It can be reused by any Quilt
component, or by any non-Quilt project that wants safe persistence.
"""
from .state import (
    SCHEMA_VERSION,
    StateManager,
    atomic_write_json, atomic_write_jsonl, append_jsonl,
    load_json, load_jsonl,
    check_schema,
    file_exists,
)

__version__ = "1.0.0"
__all__ = [
    "SCHEMA_VERSION",
    "StateManager",
    "atomic_write_json", "atomic_write_jsonl", "append_jsonl",
    "load_json", "load_jsonl",
    "check_schema",
    "file_exists",
]
