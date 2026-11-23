from pathlib import Path

import pytest

from app.kb.chunking import chunk_document, load_kb, parse_document
from app.taxonomy import TicketCategory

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


@pytest.mark.parametrize("category", ["Network", "finance", "Email & Collaboration"])
def test_parse_document_rejects_category_outside_shared_list(category):
    with pytest.raises(ValueError, match="Unknown category"):
        parse_document(SAMPLE.replace("category: network", f"category: {category}"))


def test_parse_document_rejects_unknown_support_group():
    with pytest.raises(ValueError, match="Unknown support_group"):
        parse_document(SAMPLE.replace("support_group: Network Ops", "support_group: Network-Ops"))


def test_parse_document_audience_defaults_to_everyone():
    assert parse_document(SAMPLE).audience == "everyone"


def test_parse_document_reads_agents_audience():
    doc = parse_document(SAMPLE.replace("type: guide", "type: guide\naudience: agents"))
    assert doc.audience == "agents"


def test_parse_document_rejects_unknown_audience():
    with pytest.raises(ValueError, match="Unknown audience"):
        parse_document(SAMPLE.replace("type: guide", "type: guide\naudience: managers"))


def test_parse_document_rejects_unknown_front_matter_keys():
    with pytest.raises(ValueError, match="catgory"):
        parse_document(SAMPLE.replace("owner: Network Ops", "catgory: network"))


def test_parse_document_rejects_invalid_yaml():
    with pytest.raises(ValueError, match="not valid YAML"):
        parse_document(SAMPLE.replace("title: Sample doc", "title: [unclosed"))


def test_parse_document_accepts_keywords_as_a_yaml_list():
    doc = parse_document(
        SAMPLE.replace("keywords: vpn, remote access", "keywords: [vpn, remote access]")
    )
    assert doc.keywords == ("vpn", "remote access")


def test_parse_document_rejects_bad_id():
    with pytest.raises(ValueError, match="id"):
        parse_document(SAMPLE.replace("id: KB-9999", "id: kb 9999"))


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


def test_load_kb_skips_readme(tmp_path):
    (tmp_path / "README.md").write_text("# How to write KB docs\n")
    (tmp_path / "a.md").write_text(SAMPLE)

    assert [doc.doc_id for doc in load_kb(tmp_path)] == ["KB-9999"]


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


@pytest.mark.skipif(
    not REPO_KB_DIR.is_dir() or not any(REPO_KB_DIR.rglob("*.md")),
    reason="repo kb/ folder has no docs",
)
def test_repo_kb_covers_every_category_and_both_audiences():
    docs = load_kb(REPO_KB_DIR)

    for category in TicketCategory:
        count = sum(doc.category == category for doc in docs)
        assert count >= 3, f"category {category} has only {count} docs (need at least 3)"
    assert any(doc.audience == "agents" for doc in docs), "no agents-only docs"
    assert any(doc.audience == "everyone" for doc in docs), "no docs for everyone"
