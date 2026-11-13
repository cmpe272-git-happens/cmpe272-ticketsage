from pathlib import Path

import pytest

from app.kb.chunking import chunk_document, load_kb, parse_document

SAMPLE = """---
id: KB-9999
title: Sample doc
type: guide
category: network
support_group: Network Ops
keywords: vpn, remote access
owner: Network Ops
---

# Sample doc

## Symptoms
- VPN fails

## Empty

## Fix
1. Reconnect.

## Related
- KB-0001
"""

REPO_KB_DIR = Path(__file__).resolve().parents[2] / "kb"


def test_parse_document_reads_front_matter():
    doc = parse_document(SAMPLE)

    assert doc.doc_id == "KB-9999"
    assert doc.title == "Sample doc"
    assert doc.source_type == "guide"
    assert doc.category == "network"
    assert doc.support_group == "Network Ops"
    assert doc.keywords == ("vpn", "remote access")
    assert doc.body.startswith("# Sample doc")


def test_parse_document_requires_front_matter():
    with pytest.raises(ValueError, match="front matter"):
        parse_document("# No front matter\n\n## Fix\nDo it.")


def test_parse_document_requires_closed_front_matter():
    with pytest.raises(ValueError, match="not closed"):
        parse_document("---\nid: KB-1\n# Body")


def test_parse_document_requires_fields():
    with pytest.raises(ValueError, match="support_group"):
        parse_document(SAMPLE.replace("support_group: Network Ops\n", ""))


def test_parse_document_rejects_unknown_type():
    with pytest.raises(ValueError, match="Unknown document type"):
        parse_document(SAMPLE.replace("type: guide", "type: blog"))


@pytest.mark.parametrize("category", ["Network", "security", "Email & Collaboration"])
def test_parse_document_rejects_category_outside_shared_list(category):
    with pytest.raises(ValueError, match="Unknown category"):
        parse_document(SAMPLE.replace("category: network", f"category: {category}"))


def test_chunk_document_splits_by_section():
    chunks = chunk_document(parse_document(SAMPLE))

    # "# Sample doc", the empty section and "Related" are skipped
    assert [c.heading for c in chunks] == ["Symptoms", "Fix"]
    assert [c.chunk_index for c in chunks] == [0, 1]
    assert all(c.doc_id == "KB-9999" for c in chunks)


def test_chunk_content_starts_with_title_and_keywords():
    first = chunk_document(parse_document(SAMPLE))[0]

    assert first.content == ("Sample doc. Keywords: vpn, remote access.\n## Symptoms\n- VPN fails")


def test_load_kb_rejects_duplicate_ids(tmp_path):
    (tmp_path / "a.md").write_text(SAMPLE)
    (tmp_path / "b.md").write_text(SAMPLE)

    with pytest.raises(ValueError, match="duplicate id KB-9999"):
        load_kb(tmp_path)


@pytest.mark.skipif(
    not REPO_KB_DIR.is_dir() or not any(REPO_KB_DIR.rglob("*.md")),
    reason="repo kb/ folder has no docs",
)
def test_repo_kb_documents_all_parse_and_chunk():
    docs = load_kb(REPO_KB_DIR)

    assert len(docs) >= 20
    for doc in docs:
        chunks = chunk_document(doc)
        assert chunks, f"{doc.doc_id} produced no chunks"
        # Rough guard for the 256-token model limit (~1 token per 0.75 words)
        longest = max(len(c.content.split()) for c in chunks)
        assert longest < 190, f"{doc.doc_id} has a chunk of {longest} words"
