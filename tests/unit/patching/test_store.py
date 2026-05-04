from __future__ import annotations

import tempfile
from pathlib import Path

from src.patching.patch import make_patch
from src.patching.store import PatchStore


def _store() -> PatchStore:
    return PatchStore(db_path=Path(tempfile.mkdtemp()) / "test.db")


def test_get_missing_returns_none() -> None:
    assert _store().get("nonexistent") is None


def test_save_and_get_roundtrip() -> None:
    store = _store()
    p = make_patch("inc-001", "--- a/foo.py\n+++ b/foo.py\n", "Fix it", ["foo.py"])
    store.save(p)
    fetched = store.get("inc-001")
    assert fetched is not None
    assert fetched.diff == p.diff
    assert fetched.explanation == p.explanation
    assert fetched.affected_files == ["foo.py"]
    assert fetched.generated_at == p.generated_at


def test_insufficient_information_roundtrip() -> None:
    store = _store()
    p = make_patch("inc-001", "insufficient_information", "Cannot fix", [])
    store.save(p)
    assert store.get("inc-001").diff == "insufficient_information"


def test_upsert_overwrites() -> None:
    store = _store()
    store.save(make_patch("inc-001", "diff-v1", "first", []))
    store.save(make_patch("inc-001", "diff-v2", "second", []))
    assert store.get("inc-001").diff == "diff-v2"


def test_empty_affected_files_roundtrip() -> None:
    store = _store()
    p = make_patch("inc-001", "diff", "explanation", [])
    store.save(p)
    assert store.get("inc-001").affected_files == []
