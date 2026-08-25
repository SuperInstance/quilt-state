"""quilt_state.state — Atomic file IO + schema versioning + StateManager.

This module is the entire `quilt_state` library. It is small on
purpose. The Quilt components (Wilson profiles, LinUCB weights,
witness events) use it for persistence.

The library is self-contained. It does not import from any other
Quilt component. It does not depend on the substrate, the plugin,
the cowboy, or the bus. It can be used by any project that wants
safe persistence.
"""
from __future__ import annotations
import json
import os
import time
from collections import defaultdict
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Type, TypeVar


SCHEMA_VERSION = 1
T = TypeVar("T")


# ---------------------------------------------------------------------------
# Generic atomic file IO
# ---------------------------------------------------------------------------

def atomic_write_jsonl(path: str, records: List[Dict[str, Any]]):
    """Write records to a JSONL file atomically (write-temp-then-rename)."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    with open(tmp, "w") as f:
        for r in records:
            f.write(json.dumps(r, default=str) + "\n")
    tmp.rename(p)


def load_jsonl(path: str) -> List[Dict[str, Any]]:
    """Load JSONL records, skip blanks. Returns [] if file doesn't exist."""
    p = Path(path)
    if not p.exists():
        return []
    with open(p) as f:
        return [json.loads(line) for line in f if line.strip()]


def append_jsonl(path: str, record: Dict[str, Any]):
    """Append a single record to a JSONL file."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "a") as f:
        f.write(json.dumps(record, default=str) + "\n")


def atomic_write_json(path: str, payload: Dict[str, Any]):
    """Write a single JSON object atomically."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    with open(tmp, "w") as f:
        json.dump(payload, f, indent=2, default=str)
    tmp.rename(p)


def load_json(path: str) -> Optional[Dict[str, Any]]:
    """Load a single JSON object. Returns None if file doesn't exist."""
    p = Path(path)
    if not p.exists():
        return None
    with open(p) as f:
        return json.load(f)


def file_exists(path: str) -> bool:
    return Path(path).exists()


# ---------------------------------------------------------------------------
# Schema versioning
# ---------------------------------------------------------------------------

def check_schema(d: Dict[str, Any], expected: int = SCHEMA_VERSION,
                  kind: str = "unknown"):
    """Check that the dict has the expected schema version.

    Raises ValueError if not. The caller is responsible for handling
    the error (e.g. by running a migration).
    """
    actual = d.get("schema")
    if actual != expected:
        raise ValueError(
            f"Schema mismatch for {kind}: expected {expected}, got {actual}. "
            f"Run a migration."
        )


# ---------------------------------------------------------------------------
# Generic StateManager
# ---------------------------------------------------------------------------

class StateManager:
    """Manages persistent state for a Quilt deployment.

    Layout:
        state_dir/
            wilson.json         # Wilson profiles (or any "scored profiles" data)
            linucb.json         # LinUCB weights (or any bandit data)
            witness.jsonl       # Witness events (append-only)
            cowboy.jsonl        # Cowboy memory (append-only)
            bus.jsonl           # Bus event history (append-only)
            bridge/             # Saddle ledger (managed by quilt-saddle-bridge)
                ledger.jsonl
                frozens/

    The StateManager is a thin wrapper. It does not impose any schema
    on the contents. The contents are managed by the Quilt components
    that use them.
    """

    def __init__(self, state_dir: str):
        self.state_dir = Path(state_dir)
        self.state_dir.mkdir(parents=True, exist_ok=True)

    @property
    def wilson_path(self) -> str:
        return str(self.state_dir / "wilson.json")

    @property
    def linucb_path(self) -> str:
        return str(self.state_dir / "linucb.json")

    @property
    def witness_path(self) -> str:
        return str(self.state_dir / "witness.jsonl")

    @property
    def cowboy_path(self) -> str:
        return str(self.state_dir / "cowboy.jsonl")

    @property
    def bus_path(self) -> str:
        return str(self.state_dir / "bus.jsonl")

    def exists(self) -> bool:
        """Return True if any state file exists."""
        return any([
            Path(self.wilson_path).exists(),
            Path(self.linucb_path).exists(),
            Path(self.witness_path).exists(),
            Path(self.cowboy_path).exists(),
            Path(self.bus_path).exists(),
        ])

    def list_files(self) -> List[str]:
        return [
            p.name for p in self.state_dir.iterdir()
            if p.is_file() and not p.name.endswith(".tmp")
        ]

    def save_json(self, name: str, payload: Dict[str, Any]):
        """Save a JSON file in the state dir."""
        path = str(self.state_dir / name)
        atomic_write_json(path, payload)
        return path

    def load_json(self, name: str) -> Optional[Dict[str, Any]]:
        """Load a JSON file from the state dir. Returns None if missing."""
        path = str(self.state_dir / name)
        return load_json(path)

    def save_jsonl(self, name: str, records: List[Dict[str, Any]]):
        """Save a JSONL file in the state dir."""
        path = str(self.state_dir / name)
        atomic_write_jsonl(path, records)
        return path

    def load_jsonl(self, name: str) -> List[Dict[str, Any]]:
        """Load a JSONL file from the state dir. Returns [] if missing."""
        path = str(self.state_dir / name)
        return load_jsonl(path)

    def append_jsonl(self, name: str, record: Dict[str, Any]):
        """Append a record to a JSONL file in the state dir."""
        path = str(self.state_dir / name)
        append_jsonl(path, record)
        return path
