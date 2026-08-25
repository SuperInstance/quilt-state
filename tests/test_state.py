"""test_state.py — Tests for quilt_state (atomic write, schema versioning, StateManager)."""
import json
import os
import sys
import tempfile
from pathlib import Path
from collections import defaultdict

sys.path.insert(0, "/workspace/quilt-state/src")

from quilt_state import (
    SCHEMA_VERSION, StateManager,
    atomic_write_json, atomic_write_jsonl, append_jsonl,
    load_json, load_jsonl, check_schema, file_exists,
)


# --- Pure functions -------------------------------------------------

def test_atomic_write_and_load_json():
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "x.json")
        atomic_write_json(path, {"a": 1, "b": [1, 2, 3]})
        assert os.path.exists(path)
        d_loaded = load_json(path)
        assert d_loaded["a"] == 1
        assert d_loaded["b"] == [1, 2, 3]


def test_load_json_missing_returns_none():
    with tempfile.TemporaryDirectory() as d:
        result = load_json(os.path.join(d, "missing.json"))
        assert result is None


def test_atomic_write_jsonl():
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "x.jsonl")
        records = [{"i": i, "v": f"row{i}"} for i in range(5)]
        atomic_write_jsonl(path, records)
        loaded = load_jsonl(path)
        assert len(loaded) == 5
        assert loaded[0]["i"] == 0
        assert loaded[4]["v"] == "row4"


def test_load_jsonl_missing_returns_empty():
    with tempfile.TemporaryDirectory() as d:
        result = load_jsonl(os.path.join(d, "missing.jsonl"))
        assert result == []


def test_append_jsonl():
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "x.jsonl")
        append_jsonl(path, {"i": 0})
        append_jsonl(path, {"i": 1})
        append_jsonl(path, {"i": 2})
        loaded = load_jsonl(path)
        assert len(loaded) == 3
        assert loaded[0]["i"] == 0
        assert loaded[2]["i"] == 2


def test_atomic_write_uses_tmp_and_rename():
    """No .tmp file should be left over after a successful write."""
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "x.json")
        atomic_write_json(path, {"k": "v"})
        assert not os.path.exists(path + ".tmp")
        assert os.path.exists(path)


def test_file_exists():
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "x.json")
        assert not file_exists(path)
        atomic_write_json(path, {"k": "v"})
        assert file_exists(path)


# --- Schema versioning -----------------------------------------------

def test_check_schema_pass():
    d = {"schema": 1, "kind": "test"}
    # Should not raise
    check_schema(d, expected=1, kind="test")


def test_check_schema_fail():
    d = {"schema": 999, "kind": "test"}
    try:
        check_schema(d, expected=1, kind="test")
        assert False, "should have raised"
    except ValueError as e:
        assert "Schema mismatch" in str(e)
        assert "999" in str(e)
        assert "test" in str(e)


def test_check_schema_missing():
    d = {"kind": "test"}
    try:
        check_schema(d, expected=1, kind="test")
        assert False, "should have raised"
    except ValueError as e:
        assert "Schema mismatch" in str(e)


# --- StateManager ---------------------------------------------------

def test_state_manager_paths():
    with tempfile.TemporaryDirectory() as d:
        sm = StateManager(d)
        assert sm.wilson_path == os.path.join(d, "wilson.json")
        assert sm.linucb_path == os.path.join(d, "linucb.json")
        assert sm.witness_path == os.path.join(d, "witness.jsonl")
        assert sm.cowboy_path == os.path.join(d, "cowboy.jsonl")
        assert sm.bus_path == os.path.join(d, "bus.jsonl")


def test_state_manager_creates_dir():
    with tempfile.TemporaryDirectory() as d:
        nested = os.path.join(d, "deeply", "nested")
        sm = StateManager(nested)
        assert os.path.isdir(nested)


def test_state_manager_exists_empty():
    with tempfile.TemporaryDirectory() as d:
        sm = StateManager(d)
        assert sm.exists() is False


def test_state_manager_exists_with_files():
    with tempfile.TemporaryDirectory() as d:
        sm = StateManager(d)
        atomic_write_json(sm.wilson_path, {"x": 1})
        assert sm.exists() is True
        files = sm.list_files()
        assert "wilson.json" in files


def test_state_manager_save_load_json():
    with tempfile.TemporaryDirectory() as d:
        sm = StateManager(d)
        sm.save_json("test.json", {"k": 1, "nested": {"a": 2}})
        loaded = sm.load_json("test.json")
        assert loaded["k"] == 1
        assert loaded["nested"]["a"] == 2


def test_state_manager_save_load_jsonl():
    with tempfile.TemporaryDirectory() as d:
        sm = StateManager(d)
        records = [{"i": i} for i in range(10)]
        sm.save_jsonl("test.jsonl", records)
        loaded = sm.load_jsonl("test.jsonl")
        assert len(loaded) == 10
        assert loaded[5]["i"] == 5


def test_state_manager_append_jsonl():
    with tempfile.TemporaryDirectory() as d:
        sm = StateManager(d)
        sm.append_jsonl("events.jsonl", {"ts": 1.0, "topic": "test"})
        sm.append_jsonl("events.jsonl", {"ts": 2.0, "topic": "test"})
        loaded = sm.load_jsonl("events.jsonl")
        assert len(loaded) == 2
        assert loaded[1]["ts"] == 2.0


def test_state_manager_list_files_excludes_tmp():
    with tempfile.TemporaryDirectory() as d:
        sm = StateManager(d)
        sm.save_json("a.json", {})
        sm.save_json("b.json", {})
        # Create a .tmp file
        tmp_path = os.path.join(sm.state_dir, "c.json.tmp")
        with open(tmp_path, "w") as f:
            f.write("x")
        files = sm.list_files()
        assert "a.json" in files
        assert "b.json" in files
        assert "c.json.tmp" not in files


def test_state_manager_round_trip_full():
    """Save and load all standard Quilt files via the manager."""
    with tempfile.TemporaryDirectory() as d:
        sm = StateManager(d)
        # Wilson
        sm.save_json("wilson.json", {
            "schema": SCHEMA_VERSION,
            "kind": "wilson",
            "obs": {"Murmur|tide|PHI-4": [
                {"q": 0.9, "ts": 100.0, "latency_ms": 200, "success": True},
            ]},
        })
        # LinUCB
        sm.save_json("linucb.json", {
            "schema": SCHEMA_VERSION,
            "kind": "linucb",
            "models": {"casey|writers-room": {"A": [[1.0]], "b": [0.5], "n": 3}},
        })
        # Witness
        sm.append_jsonl("witness.jsonl", {"text": "PHI-4 tide fable", "kind": "cast.observed"})
        # Cowboy
        sm.append_jsonl("cowboy.jsonl", {"kind": "morning", "ts": 100.0, "reason": "test"})
        # Bus
        sm.append_jsonl("bus.jsonl", {"topic": "cast.observed", "ts": 100.0})

        # Reload all
        wilson = sm.load_json("wilson.json")
        linucb = sm.load_json("linucb.json")
        witness = sm.load_jsonl("witness.jsonl")
        cowboy = sm.load_jsonl("cowboy.jsonl")
        bus = sm.load_jsonl("bus.jsonl")

        assert wilson["obs"]["Murmur|tide|PHI-4"][0]["q"] == 0.9
        assert linucb["models"]["casey|writers-room"]["n"] == 3
        assert len(witness) == 1
        assert len(cowboy) == 1
        assert len(bus) == 1
