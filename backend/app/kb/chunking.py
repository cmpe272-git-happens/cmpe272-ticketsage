"""Parse KB markdown documents and split them into chunks for embedding.

Each KB document is a markdown file with a front matter block:

    ---
    id: KB-0001
    title: VPN not connecting
    type: guide
    ...
    ---

    # VPN not connecting
    ## Symptoms
    ...

Documents are split at every ``## `` heading. Each chunk starts with the document
title and keywords, so a short section still carries what the document is about.
This keeps chunks under the embedding model's 256-token limit and improves retrieval.
"""

from dataclasses import dataclass
from pathlib import Path

from app.taxonomy import SUPPORT_GROUPS, TicketCategory

SOURCE_TYPES = frozenset({"guide", "policy", "resolved_ticket"})
# Who may see a document: "everyone" (employees too) or "agents" (agents and admins).
AUDIENCES = frozenset({"everyone", "agents"})
DEFAULT_AUDIENCE = "everyone"
REQUIRED_FIELDS = ("id", "title", "type", "category", "support_group", "keywords")
SKIPPED_SECTIONS = frozenset({"related"})
FRONT_MATTER_DELIMITER = "---"


@dataclass(frozen=True)
class ParsedDocument:
    """A KB document parsed from markdown (not the database row; see app.models.kb)."""

    doc_id: str
    title: str
    source_type: str
    category: str
    support_group: str
    keywords: tuple[str, ...]
    body: str
    audience: str = DEFAULT_AUDIENCE


@dataclass(frozen=True)
class Chunk:
    """One section of a KB document, ready to be embedded."""

    doc_id: str
    chunk_index: int
    heading: str
    content: str


def parse_document(text: str) -> ParsedDocument:
    """Parse a KB markdown document with a front matter block.

    Raises:
        ValueError: if the front matter is missing, a required field is missing, or the
            type, category or audience is not an allowed value.
    """
    lines = text.strip().splitlines()
    if not lines or lines[0].strip() != FRONT_MATTER_DELIMITER:
        raise ValueError("Document must start with a '---' front matter block")
    try:
        end = next(
            i for i, line in enumerate(lines[1:], start=1) if line.strip() == FRONT_MATTER_DELIMITER
        )
    except StopIteration:
        raise ValueError("Front matter block is not closed with '---'") from None

    meta: dict[str, str] = {}
    for line in lines[1:end]:
        if ":" in line:
            key, value = line.split(":", 1)
            meta[key.strip()] = value.strip()

    missing = [field for field in REQUIRED_FIELDS if not meta.get(field)]
    if missing:
        raise ValueError(f"Front matter is missing required fields: {', '.join(missing)}")
    if meta["type"] not in SOURCE_TYPES:
        raise ValueError(
            f"Unknown document type {meta['type']!r}; expected one of {sorted(SOURCE_TYPES)}"
        )
    if meta["category"] not in TicketCategory:
        allowed = ", ".join(category.value for category in TicketCategory)
        raise ValueError(f"Unknown category {meta['category']!r}; expected one of: {allowed}")
    if meta["support_group"] not in SUPPORT_GROUPS:
        allowed_groups = ", ".join(SUPPORT_GROUPS)
        raise ValueError(
            f"Unknown support_group {meta['support_group']!r}; expected one of: {allowed_groups}"
        )
    audience = meta.get("audience") or DEFAULT_AUDIENCE
    if audience not in AUDIENCES:
        raise ValueError(f"Unknown audience {audience!r}; expected one of {sorted(AUDIENCES)}")

    keywords = tuple(k.strip() for k in meta["keywords"].split(",") if k.strip())
    return ParsedDocument(
        doc_id=meta["id"],
        title=meta["title"],
        source_type=meta["type"],
        category=meta["category"],
        support_group=meta["support_group"],
        keywords=keywords,
        body="\n".join(lines[end + 1 :]).strip(),
        audience=audience,
    )


def chunk_document(doc: ParsedDocument) -> list[Chunk]:
    """Split a document into one chunk per ``## `` section.

    Text before the first ``## `` heading (the ``# Title`` line), empty sections and
    the "Related" section are skipped.
    """
    prefix = (
        f"{doc.title}. Keywords: {', '.join(doc.keywords)}." if doc.keywords else f"{doc.title}."
    )
    sections: list[tuple[str, list[str]]] = []
    for line in doc.body.splitlines():
        if line.startswith("## "):
            sections.append((line[3:].strip(), []))
        elif sections:
            sections[-1][1].append(line)

    chunks: list[Chunk] = []
    for heading, body_lines in sections:
        section_text = "\n".join(body_lines).strip()
        if heading.lower() in SKIPPED_SECTIONS or not section_text:
            continue
        chunks.append(
            Chunk(
                doc_id=doc.doc_id,
                chunk_index=len(chunks),
                heading=heading,
                content=f"{prefix}\n## {heading}\n{section_text}",
            )
        )
    return chunks


def load_kb(kb_dir: Path) -> list[ParsedDocument]:
    """Load every ``*.md`` file under ``kb_dir`` (recursively), sorted by path.

    ``README.md`` files are skipped: they describe the KB, they aren't KB documents.

    Raises:
        ValueError: if a file can't be parsed or two documents share an id.
    """
    docs: list[ParsedDocument] = []
    seen: dict[str, Path] = {}
    for path in sorted(kb_dir.rglob("*.md")):
        if path.name.lower() == "readme.md":
            continue
        try:
            doc = parse_document(path.read_text(encoding="utf-8"))
        except ValueError as exc:
            raise ValueError(f"{path}: {exc}") from exc
        if doc.doc_id in seen:
            raise ValueError(f"{path}: duplicate id {doc.doc_id} (also in {seen[doc.doc_id]})")
        seen[doc.doc_id] = path
        docs.append(doc)
    return docs
