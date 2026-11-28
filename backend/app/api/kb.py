"""Self-service answers while an employee types a new ticket (contract: docs/ai-api.md).

POST /kb/suggest searches only knowledge-base documents for everyone, whoever calls it, so
internal runbooks and past tickets are never shown on the submit form. The text is masked
before it reaches the LLM and is never stored: no ticket exists yet. For the deflection rate
(#186), each answer shown and each "That fixed it" (POST /kb/suggest/solved) is counted with
the user and the KB document ids only.
"""

import json
import logging
import threading
import time
from collections import defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from functools import lru_cache
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.ai.classify import build_ticket_text
from app.ai.injection import check_injection
from app.ai.llm.base import LLM
from app.ai.rag import SELF_SERVICE_PROMPT_VERSION, generate_answer, retrieve_sources
from app.ai.schemas import (
    SelfServiceAnswer,
    SelfServiceRequest,
    SelfServiceSolvedRequest,
    StatusReason,
)
from app.config import get_settings
from app.db import get_db
from app.kb.embeddings import Embedder
from app.models.ai import SelfServiceEvent
from app.models.core import AuditLog, User
from app.pii import mask_pii
from app.security import current_user
from app.taxonomy import AISuggestionStatus, Role

logger = logging.getLogger("app.api.kb")

router = APIRouter(prefix="/kb", tags=["kb"])

# Each request can make one LLM call, and the form asks while the employee types, so each
# user gets at most this many requests per window (429 after that).
RATE_LIMIT_REQUESTS = 10
RATE_LIMIT_WINDOW_SECONDS = 60.0


class RateLimiter:
    """At most ``limit`` calls per ``window`` seconds per key, in this process's memory.

    Enough for one backend container; several containers would each keep their own count.
    """

    def __init__(self, limit: int, window: float, clock=time.monotonic) -> None:
        self._limit = limit
        self._window = window
        self._clock = clock
        self._calls: dict[int, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def retry_after(self, key: int) -> float | None:
        """Record a call and return None, or return the seconds to wait if over the limit."""
        now = self._clock()
        with self._lock:
            calls = self._calls[key]
            while calls and calls[0] <= now - self._window:
                calls.popleft()
            if len(calls) >= self._limit:
                return calls[0] + self._window - now
            calls.append(now)
            return None


_limiter = RateLimiter(RATE_LIMIT_REQUESTS, RATE_LIMIT_WINDOW_SECONDS)
# "That fixed it" has its own count, so clicking it never uses up the suggestions.
_solved_limiter = RateLimiter(RATE_LIMIT_REQUESTS, RATE_LIMIT_WINDOW_SECONDS)


def get_rate_limiter() -> RateLimiter:
    return _limiter


def get_solved_rate_limiter() -> RateLimiter:
    return _solved_limiter


def _check_rate(limiter: RateLimiter, user: User, detail: str) -> None:
    wait = limiter.retry_after(user.id)
    if wait is not None:
        raise HTTPException(
            status_code=429, detail=detail, headers={"Retry-After": str(max(1, round(wait)))}
        )


@lru_cache
def get_embedder() -> Embedder:
    """The KB embedding model, loaded once per process on first use."""
    from app.kb.embeddings import SentenceTransformerEmbedder

    return SentenceTransformerEmbedder()


@lru_cache
def get_self_service_llm() -> LLM:
    from app.ai.llm.factory import get_rag_llm

    return get_rag_llm()


def get_self_service_timeout() -> float:
    """Seconds a whole self-service request may take, search and LLM included (#184)."""
    return get_settings().self_service_timeout_seconds


def _answer_within(seconds: float, *args, **kwargs):
    """Run generate_answer(), giving up after ``seconds``; None if it took too long.

    The LLM call runs in its own thread, which needs no database session, so a stuck call
    can finish in the background without holding up the request. The SDK's own timeout
    (LLM_TIMEOUT_SECONDS) still ends it eventually.
    """
    executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="self-service")
    try:
        return executor.submit(generate_answer, *args, **kwargs).result(timeout=max(0.0, seconds))
    except FutureTimeout:
        return None
    finally:
        executor.shutdown(wait=False)


@router.post("/suggest", response_model=SelfServiceAnswer)
def suggest(
    request: SelfServiceRequest,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(current_user)],
    embedder: Annotated[Embedder, Depends(get_embedder)],
    llm: Annotated[LLM, Depends(get_self_service_llm)],
    limiter: Annotated[RateLimiter, Depends(get_rate_limiter)],
    timeout: Annotated[float, Depends(get_self_service_timeout)],
) -> SelfServiceAnswer:
    """Suggest a fix from public KB documents. Any signed-in user; 422 for text outside
    10 to 2000 characters, 429 if the user asks too often. Gives up after ``timeout``
    seconds with ``timed_out``, so the form never waits forever."""
    started = time.monotonic()
    _check_rate(limiter, user, "Too many suggestions requested; try again shortly")

    injection = check_injection(request.text)
    if injection.flagged:
        # Never sent to the LLM (#66); the employee can still submit the ticket.
        logger.warning(
            "Self-service text looks like a prompt injection (%s)", ", ".join(injection.patterns)
        )
        return SelfServiceAnswer(
            answer=None, sources=[], status_reason=StatusReason.POSSIBLE_PROMPT_INJECTION
        )

    text = mask_pii(
        build_ticket_text("", request.text, "incident"),
        names=[user.name] if user.name else [],
        usernames=[user.email.split("@")[0]] if user.email else [],
    )
    # Always as an employee: only documents for everyone, whoever is asking.
    sources = retrieve_sources(db, text, embedder, role=Role.EMPLOYEE)
    result = _answer_within(
        timeout - (time.monotonic() - started),
        text,
        sources,
        llm,
        prompt_version=SELF_SERVICE_PROMPT_VERSION,
    )
    if result is None:
        logger.warning("Self-service gave up after %.0f s", timeout)
        return SelfServiceAnswer(answer=None, sources=[], status_reason=StatusReason.TIMED_OUT)
    # Counts and ids only; never the employee's text or the answer.
    logger.info(
        "Self-service %s: cited %s, %d+%d tokens, %.0f ms",
        result.status,
        [s.doc_id for s in result.sources],
        result.input_tokens,
        result.output_tokens,
        result.latency_ms,
    )

    if result.status == AISuggestionStatus.READY and result.answer:
        # Counted for the deflection rate (#186): who and which articles, never the text.
        db.add(
            SelfServiceEvent(
                user_id=user.id, kind="shown", doc_ids=[s.doc_id for s in result.sources]
            )
        )
        db.commit()
        return SelfServiceAnswer(answer=result.answer, sources=list(result.sources))
    # No matching documents, not enough information, or the LLM failed: no answer, and the
    # form simply lets the employee submit the ticket.
    return SelfServiceAnswer(
        answer=None,
        sources=[],
        status_reason=result.status_reason or StatusReason.NO_RELEVANT_SOURCES,
    )


@router.post("/suggest/solved", status_code=status.HTTP_204_NO_CONTENT)
def solved(
    request: SelfServiceSolvedRequest,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(current_user)],
    limiter: Annotated[RateLimiter, Depends(get_solved_rate_limiter)],
) -> Response:
    """ "That fixed it": the self-service answer solved the problem, so no ticket was needed.

    Records one event for the signed-in user (always their own) with the KB document ids
    shown, and an audit entry. No ticket text is sent or saved. 429 if called too often.
    """
    _check_rate(limiter, user, "Too many requests; try again shortly")
    doc_ids = list(dict.fromkeys(request.doc_ids))
    event = SelfServiceEvent(user_id=user.id, kind="solved", doc_ids=doc_ids)
    db.add(event)
    db.flush()
    db.add(
        AuditLog(
            actor_id=user.id,
            action="self_service.solved",
            entity_type="self_service",
            entity_id=event.id,
            details=json.dumps({"doc_ids": doc_ids}),
        )
    )
    db.commit()
    logger.info("Self-service solved: %s", doc_ids)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
