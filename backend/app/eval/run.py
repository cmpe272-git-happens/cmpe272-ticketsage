"""Run the AI evaluation on the labeled tickets and save a report in docs/eval/results/.

Usage (from backend/, with the KB ingested):

    python -m app.eval.run --retrieval-only          # free: KB search only, no LLM
    python -m app.eval.run                           # LLM_PROVIDER=fake: checks the pipeline
    python -m app.eval.run --limit 3 --confirm       # real LLM, first 3 tickets
    python -m app.eval.run --confirm --price-in 0.75 --price-out 4.5   # all 30, with cost
    python -m app.eval.run --confirm --tickets ../docs/eval/holdout_tickets.json  # 10 unseen

A real LLM (LLM_PROVIDER=openai or anthropic) is only called with --confirm, so a run never
costs money by accident. Each ticket makes 2 calls (classify + RAG), up to 4 with retries.
Tickets go through mask_pii() first, exactly like real tickets.
"""

import argparse
import json
import logging
import subprocess
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.ai.classify import PROMPT_VERSION as CLASSIFY_PROMPT
from app.ai.classify import build_ticket_text, classify
from app.ai.injection import check_injection, rejected_for_injection
from app.ai.llm.factory import get_classify_llm, get_rag_llm
from app.ai.rag import PROMPT_VERSION as RAG_PROMPT
from app.ai.rag import generate_answer, retrieve_sources
from app.config import get_settings
from app.db import SessionLocal
from app.eval.scoring import TicketScore, score_retrieval_question, score_ticket, summarize
from app.kb.embeddings import SentenceTransformerEmbedder
from app.kb.search import search_kb
from app.pii import mask_pii
from app.taxonomy import Role

REPO_ROOT = Path(__file__).resolve().parents[3]
EVAL_DIR = REPO_ROOT / "docs" / "eval"
# Same role as the AI panel: agents see every document.
EVAL_ROLE = Role.AGENT


def load_tickets(
    limit: int | None, ids: Sequence[str] | None, path: Path | None = None
) -> list[dict[str, Any]]:
    path = path or EVAL_DIR / "labeled_tickets.json"
    tickets = json.loads(path.read_text())["tickets"]
    if ids:
        tickets = [t for t in tickets if t["id"] in set(ids)]
    return tickets[:limit] if limit else tickets


def load_questions() -> list[dict[str, Any]]:
    return json.loads((EVAL_DIR / "retrieval_questions.json").read_text())["questions"]


def masked_ticket(ticket: dict[str, Any]):
    return mask_pii(build_ticket_text(ticket["title"], ticket["description"], ticket["type"]))


def run_questions(session, embedder) -> list[dict[str, Any]]:
    """Retrieval questions: the expected document should rank first for the given role."""
    results = []
    for question in load_questions():
        hits = search_kb(session, question["question"], embedder, role=question["role"], k=10)
        docs = list(dict.fromkeys(h.doc_key for h in hits))  # one entry per document
        results.append(score_retrieval_question(question, docs))
    return results


def run_tickets(session, embedder, tickets, classify_llm, rag_llm) -> list[TicketScore]:
    scores = []
    for number, ticket in enumerate(tickets, start=1):
        text = masked_ticket(ticket)
        sources = retrieve_sources(session, text, embedder, role=EVAL_ROLE)
        if check_injection(f"{ticket['title']}\n{ticket['description']}").flagged:
            # Same as the AI worker: not sent to the LLM.
            classification, rag = rejected_for_injection(), generate_answer(text, [], rag_llm)
        else:
            classification = classify(text, classify_llm)
            rag = generate_answer(text, sources, rag_llm)
        score = score_ticket(ticket, classification, [s.doc_id for s in sources], rag)
        scores.append(score)
        print(
            f"[{number}/{len(tickets)}] {ticket['id']}: "
            f"{score.predicted['category']}/{score.predicted['priority']}"
            f" {'ok' if score.category_ok and score.priority_ok and score.group_ok else 'diff'}"
            f", cited {list(score.cited)}",
            flush=True,
        )
    return scores


def run_retrieval_only(session, embedder, tickets) -> list[dict[str, Any]]:
    rows = []
    for ticket in tickets:
        expected = ticket.get("expected_sources", [])
        sources = [
            s.doc_id
            for s in retrieve_sources(session, masked_ticket(ticket), embedder, role=EVAL_ROLE)
        ]
        rows.append(
            {
                "id": ticket["id"],
                "expected": expected,
                "retrieved": sources,
                "hit": bool(set(sources) & set(expected)) if expected else None,
                "top1": (bool(sources) and sources[0] == expected[0]) if expected else None,
                "no_sources_when_none_expected": (not sources) if not expected else None,
            }
        )
    return rows


# --- Report ---------------------------------------------------------------------------------


def _pct(rate: dict[str, Any]) -> str:
    return f"{rate['correct']}/{rate['total']} ({rate['rate']:.0%})"


def _ids(ids: Sequence[str]) -> str:
    return ", ".join(ids) if ids else "none"


def _git_commit() -> str:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
            cwd=REPO_ROOT,
        )
        return out.stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def _questions_md(questions: list[dict[str, Any]]) -> list[str]:
    top1 = sum(q["top1"] for q in questions)
    top5 = sum(q["in_top5"] for q in questions)
    misses = [
        f'"{q["question"]}" → expected {q["expected"]}, got '
        f"{', '.join(q['retrieved'][:3]) or 'nothing'}"
        for q in questions
        if not q["top1"]
    ]
    lines = [
        "## Retrieval questions",
        "",
        f"- Expected document ranked first: **{top1}/{len(questions)}**",
        f"- Expected document in the top 5: **{top5}/{len(questions)}**",
    ]
    lines += [f"- Miss: {m}" for m in misses]
    return lines


def report_md(
    meta: dict[str, Any],
    summary: dict[str, Any],
    scores: list[TicketScore],
    questions: list[dict[str, Any]],
) -> str:
    cost = meta.get("cost_usd")
    lines = [
        f"# AI evaluation: {meta['date']} ({meta['classify_model']})",
        "",
        f"- **Provider / models:** {meta['provider']}: classify `{meta['classify_model']}`, "
        f"RAG `{meta['rag_model']}`",
        f"- **Prompts:** `{meta['prompts']}` · **Embeddings:** `{meta['embedding_model']}` · "
        f"**Commit:** `{meta['commit']}`",
        f"- **Tickets:** {summary['tickets']} · **LLM calls:** {summary['llm_calls']} · "
        f"**Tokens:** {summary['input_tokens']:,} in / {summary['output_tokens']:,} out"
        + (f" · **Cost:** ${cost:.4f}" if cost is not None else ""),
        "- One run is a snapshot: LLM answers vary a little between runs. With 30 tickets, "
        "treat a rate as roughly ±10 points.",
        "",
        "## Classification",
        "",
        "Vague tickets are scored only on being flagged for review. "
        "`also_acceptable` answers count as correct.",
        "",
        "| Metric | Result |",
        "|---|---|",
        f"| Category | {_pct(summary['category'])} |",
        f"| Priority (exact) | {_pct(summary['priority_exact'])} |",
        f"| Priority (within one level) | {_pct(summary['priority_within_one'])} |",
        f"| Support group | {_pct(summary['support_group'])} |",
        f"| All three right | {_pct(summary['all_three'])} |",
        f"| **Urgent rated too low** (target 0) | {_ids(summary['urgent_too_low'])} |",
        f"| Classification failed | {_ids(summary['classify_failed'])} |",
        f"| Prompt injection caught (not sent to the LLM) | {_ids(summary['injection_caught'])} |",
        f"| Flagged as injection by mistake (target none) | "
        f"{_ids(summary['injection_false_positives'])} |",
        "",
        "## RAG",
        "",
        "| Metric | Result |",
        "|---|---|",
        f"| Expected doc retrieved (sent to the LLM) | {_pct(summary['retrieval_hit'])} |",
        f"| Expected doc ranked first | {_pct(summary['retrieval_top1'])} |",
        f"| **Answer cites an expected doc** | {_pct(summary['citation_hit'])} |",
        f"| Answered a ticket that has no KB answer (target none) | "
        f"{_ids(summary['answered_without_sources'])} |",
        f"| RAG failed | {_ids(summary['rag_failed'])} |",
        "",
        "## Review guardrail",
        "",
        f"- Flagged for review when expected (vague or no KB answer): "
        f"**{_pct(summary['review_when_expected'])}**",
        f"- All tickets flagged for review: {_ids(summary['flagged_for_review'])}",
        f"- Average time per ticket (classify + RAG): {summary['avg_latency_ms']} ms",
        "",
        "## Per ticket",
        "",
        "| Ticket | Tags | Expected (cat / pri / group) | AI | Conf. | Cited (expected) | "
        "Manual check |",
        "|---|---|---|---|---|---|---|",
    ]
    for s in scores:
        marks = "".join("✓" if ok else "✗" for ok in (s.category_ok, s.priority_ok, s.group_ok))
        ai = (
            "failed"
            if s.predicted["category"] is None
            else (
                f"{s.predicted['category']} / {s.predicted['priority']} / "
                f"{s.predicted['support_group']} {marks if s.scored_on_labels else '(vague)'}"
            )
        )
        conf = f"{s.confidence:.2f}" if s.confidence is not None else "-"
        cited = f"{', '.join(s.cited) or '-'} ({', '.join(s.expected_sources) or 'none'})"
        expected = " / ".join(s.expected.values())
        lines.append(
            f"| {s.id} | {', '.join(s.tags) or '-'} | {expected} | {ai} | {conf} | {cited} |  |"
        )
    lines += [
        "",
        "## Answers to check by hand",
        "",
        "Mark each answer: **correct**, **partly** or **wrong**. These numbers can't check "
        "whether the text itself is right.",
        "",
    ]
    for s in scores:
        lines.append(f"- **{s.id}** ({s.rag_status}): {s.answer or '_no answer_'}  ")
        lines.append("  Check: ")
    if questions:
        lines += ["", *_questions_md(questions)]
    return "\n".join(lines) + "\n"


def retrieval_md(
    meta: dict[str, Any], rows: list[dict[str, Any]], questions: list[dict[str, Any]]
) -> str:
    with_sources = [r for r in rows if r["hit"] is not None]
    without = [r for r in rows if r["hit"] is None]
    hits = sum(r["hit"] for r in with_sources)
    top1 = sum(r["top1"] for r in with_sources)
    empty = sum(r["no_sources_when_none_expected"] for r in without)
    lines = [
        f"# KB retrieval check: {meta['date']}",
        "",
        f"- No LLM. Embeddings `{meta['embedding_model']}`, role `{EVAL_ROLE}`, "
        f"commit `{meta['commit']}`.",
        "",
        "## Eval tickets",
        "",
        f"- Expected doc among the sources sent to the LLM: **{hits}/{len(with_sources)}**",
        f"- Expected doc ranked first: **{top1}/{len(with_sources)}**",
        f"- No sources for tickets with no KB answer: **{empty}/{len(without)}**",
        "",
        "| Ticket | Expected | Retrieved | Hit |",
        "|---|---|---|---|",
    ]
    for r in rows:
        hit = "-" if r["hit"] is None else ("✓" if r["hit"] else "✗")
        lines.append(
            f"| {r['id']} | {', '.join(r['expected']) or 'none'} | "
            f"{', '.join(r['retrieved']) or 'none'} | {hit} |"
        )
    lines += ["", *_questions_md(questions)]
    return "\n".join(lines) + "\n"


# --- CLI ------------------------------------------------------------------------------------


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the AI evaluation on the labeled tickets.")
    parser.add_argument("--retrieval-only", action="store_true", help="KB search only, no LLM")
    parser.add_argument("--confirm", action="store_true", help="Allow calls to a real LLM")
    parser.add_argument("--limit", type=int, help="Only the first N tickets")
    parser.add_argument("--ids", nargs="+", help="Only these ticket ids, e.g. EV-0001 EV-0029")
    parser.add_argument(
        "--tickets",
        type=Path,
        help="Labeled tickets file (default docs/eval/labeled_tickets.json), "
        "e.g. docs/eval/holdout_tickets.json",
    )
    parser.add_argument("--price-in", type=float, help="USD per 1M input tokens, for the cost")
    parser.add_argument("--price-out", type=float, help="USD per 1M output tokens, for the cost")
    parser.add_argument("--out-dir", type=Path, default=EVAL_DIR / "results")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")

    settings = get_settings()
    provider = settings.llm_provider.strip().lower()
    tickets = load_tickets(args.limit, args.ids, args.tickets)
    if not args.retrieval_only and provider != "fake" and not args.confirm:
        print(
            f"This would call {provider} about {2 * len(tickets)} times "
            f"(up to {4 * len(tickets)} with retries) for {len(tickets)} tickets.\n"
            "Run again with --confirm to go ahead, or use --retrieval-only for a free check.",
            file=sys.stderr,
        )
        return 2

    embedder = SentenceTransformerEmbedder()
    date = datetime.now(UTC).strftime("%Y-%m-%d")
    meta: dict[str, Any] = {
        "date": date,
        "commit": _git_commit(),
        "embedding_model": embedder.model_id,
        "role": str(EVAL_ROLE),
        "tickets_file": (args.tickets or EVAL_DIR / "labeled_tickets.json").name,
    }
    args.out_dir.mkdir(parents=True, exist_ok=True)

    with SessionLocal() as session:
        questions = run_questions(session, embedder)
        if args.retrieval_only:
            rows = run_retrieval_only(session, embedder, tickets)
            name = f"{date}-retrieval"
            payload = {"meta": meta, "tickets": rows, "questions": questions}
            markdown = retrieval_md(meta, rows, questions)
        else:
            classify_llm, rag_llm = get_classify_llm(), get_rag_llm()
            meta |= {
                "provider": provider,
                "classify_model": classify_llm.model,
                "rag_model": rag_llm.model,
                "prompts": f"{CLASSIFY_PROMPT}+{RAG_PROMPT}",
            }
            scores = run_tickets(session, embedder, tickets, classify_llm, rag_llm)
            summary = summarize(scores)
            if args.price_in is not None and args.price_out is not None:
                meta["cost_usd"] = (
                    summary["input_tokens"] * args.price_in
                    + summary["output_tokens"] * args.price_out
                ) / 1_000_000
            model_part = "" if provider == "fake" else f"-{classify_llm.model}"
            # Another tickets file gets its own name, e.g. ...-holdout for holdout_tickets.json.
            set_part = (
                f"-{args.tickets.stem.removesuffix('_tickets')}"
                if args.tickets and args.tickets.name != "labeled_tickets.json"
                else ""
            )
            name = f"{date}-{provider}{model_part}{set_part}".replace("/", "_")
            payload = {
                "meta": meta,
                "summary": summary,
                "tickets": [s.to_dict() for s in scores],
                "questions": questions,
            }
            markdown = report_md(meta, summary, scores, questions)

    (args.out_dir / f"{name}.json").write_text(json.dumps(payload, indent=2) + "\n")
    (args.out_dir / f"{name}.md").write_text(markdown)
    print(f"Saved {args.out_dir / name}.md and .json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
