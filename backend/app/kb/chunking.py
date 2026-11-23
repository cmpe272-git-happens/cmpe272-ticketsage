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
from datetime import date
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from app.taxonomy import SUPPORT_GROUPS, TicketCategory

SOURCE_TYPES = frozenset({"guide", "policy", "resolved_ticket"})
# Who may see a document: "everyone" (employees too) or "agents" (agents and admins).
AUDIENCES = frozenset({"everyone", "agents"})
DEFAULT_AUDIENCE = "everyone"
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


class FrontMatter(BaseModel):
    """The YAML block at the top of a KB document. Unknown keys are rejected (typos)."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    id: str = Field(pattern=r"^[A-Z]{2,3}-\d{4}$")
    title: str = Field(min_length=3, max_length=200)
    type: str
    audience: str = DEFAULT_AUDIENCE
    category: str
    support_group: str
    keywords: tuple[str, ...]
    owner: str | None = None
    last_reviewed: date | None = None

    @field_validator("type")
    @classmethod
    def _known_type(cls, value: str) -> str:
        if value not in SOURCE_TYPES:
            raise ValueError(
                f"Unknown document type {value!r}; expected one of {sorted(SOURCE_TYPES)}"
            )
        return value

    @field_validator("audience")
    @classmethod
    def _known_audience(cls, value: str) -> str:
        if value not in AUDIENCES:
            raise ValueError(f"Unknown audience {value!r}; expected one of {sorted(AUDIENCES)}")
        return value

    @field_validator("category")
    @classmethod
    def _known_category(cls, value: str) -> str:
        if value not in TicketCategory:
            allowed = ", ".join(category.value for category in TicketCategory)
            raise ValueError(f"Unknown category {value!r}; expected one of: {allowed}")
        return value

    @field_validator("support_group")
    @classmethod
    def _known_support_group(cls, value: str) -> str:
        if value not in SUPPORT_GROUPS:
            allowed = ", ".join(SUPPORT_GROUPS)
            raise ValueError(f"Unknown support_group {value!r}; expected one of: {allowed}")
        return value

    @field_validator("keywords", mode="before")
    @classmethod
    def _split_keywords(cls, value: object) -> object:
        # Accept "a, b, c" (what the docs use) or a YAML list.
        if isinstance(value, str):
            value = [part for part in value.split(",")]
        if isinstance(value, list):
            value = [str(part).strip() for part in value if str(part).strip()]
            if not value:
                raise ValueError("keywords must not be empty")
        return value


def parse_document(text: str) -> ParsedDocument:
    """Parse a KB markdown document: a YAML front matter block, then the markdown body.

    Raises:
        ValueError: if the front matter is missing, isn't valid YAML, or fails validation
            (missing field, unknown key, or a type, category, support group or audience
            that isn't allowed).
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

    try:
        raw = yaml.safe_load("\n".join(lines[1:end]))
    except yaml.YAMLError as exc:
        raise ValueError(f"Front matter is not valid YAML: {exc}") from None
    if not isinstance(raw, dict):
        raise ValueError("Front matter must be a set of 'key: value' lines")

    try:
        meta = FrontMatter.model_validate(raw)
    except ValidationError as exc:
        problems = "; ".join(
            f"{'.'.join(str(part) for part in error['loc'])}: {error['msg']}"
            for error in exc.errors()
        )
        raise ValueError(f"Invalid front matter: {problems}") from None

    return ParsedDocument(
        doc_id=meta.id,
        title=meta.title,
        source_type=meta.type,
        category=meta.category,
        support_group=meta.support_group,
        keywords=meta.keywords,
        body="\n".join(lines[end + 1 :]).strip(),
        audience=meta.audience,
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
