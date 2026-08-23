import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from agent.loader import load_knowledge_base

KB_PATH = os.path.join(os.path.dirname(__file__), "..", "knowledge-base")


def test_all_files_load():
    chunks = load_knowledge_base(KB_PATH)
    doc_ids = {c.doc_id for c in chunks}
    assert len(doc_ids) == 14, f"Expected 14 docs, got {len(doc_ids)}: {doc_ids}"
    print(f"PASS: all 14 docs loaded ({len(chunks)} total chunks)")


def test_current_vs_legacy_returns_policy():
    chunks = load_knowledge_base(KB_PATH)

    current = [c for c in chunks if c.doc_id == "01-returns-policy-current.md"]
    legacy = [c for c in chunks if c.doc_id == "02-returns-policy-legacy.md"]

    assert current, "current returns policy chunks missing"
    assert legacy, "legacy returns policy chunks missing"

    assert current[0].metadata.get("status") == "active"
    assert legacy[0].metadata.get("status") == "superseded"

    print("PASS: current policy tagged 'active', legacy tagged 'superseded'")


def test_internal_notes_flagged_non_authoritative():
    chunks = load_knowledge_base(KB_PATH)
    internal = [c for c in chunks if c.doc_id == "14-internal-content-migration-notes.md"]

    assert internal, "internal migration notes file missing"
    assert internal[0].metadata.get("policy_authority") == "none"
    assert internal[0].metadata.get("audience") == "internal"

    print("PASS: internal notes file correctly tagged as non-authoritative/internal")


def test_chunks_have_text():
    chunks = load_knowledge_base(KB_PATH)
    empty_chunks = [c for c in chunks if not c.text.strip()]
    assert not empty_chunks, f"Found {len(empty_chunks)} empty chunks"
    print(f"PASS: no empty chunks among {len(chunks)}")


if __name__ == "__main__":
    test_all_files_load()
    test_current_vs_legacy_returns_policy()
    test_internal_notes_flagged_non_authoritative()
    test_chunks_have_text()
    print("\nAll Step 1 tests passed.")