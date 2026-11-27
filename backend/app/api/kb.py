"""Self-service answers while an employee types a new ticket (contract: docs/ai-api.md).

POST /kb/suggest searches only knowledge-base documents for everyone, whoever calls it, so
internal runbooks and past tickets are never shown on the submit form. The text is masked
before it reaches the LLM, and nothing is stored: no ticket exists yet.
"""

import logging
import threading
import time
from collections import defaultdict, deque
from functools import lru_cache
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.ai.classify import build_ticket_text
from app.ai.injection import check_injection
from app.ai.llm.base import LLM
from app.ai.rag import SELF_SERVICE_PROMPT_VERSION, suggest_resolution
from app.ai.schemas import SelfServiceAnswer, SelfServiceRequest, StatusReason
from app.db import get_db
from app.kb.embeddings import Embedder
from app.models.core import User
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


def get_rate_limiter() -> RateLimiter:
    return _limiter


@lru_cache
def get_embedder() -> Embedder:
    """The KB embedding model, loaded once per process on first use."""
    from app.kb.embeddings import SentenceTransformerEmbedder

    return SentenceTransformerEmbedder()


@lru_cache
def get_self_service_llm() -> LLM:
    from app.ai.llm.factory import get_rag_llm

    return get_rag_llm()


@router.post("/suggest", response_model=SelfServiceAnswer)
def suggest(
    request: SelfServiceRequest,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(current_user)],
    embedder: Annotated[Embedder, Depends(get_embedder)],
    llm: Annotated[LLM, Depends(get_self_service_llm)],
    limiter: Annotated[RateLimiter, Depends(get_rate_limiter)],
) -> SelfServiceAnswer:
    """Suggest a fix from public KB documents. Any signed-in user; 422 for text outside
    10 to 2000 characters, 429 if the user asks too often."""
    wait = limiter.retry_after(user.id)
    if wait is not None:
        raise HTTPException(
            status_code=429,
            detail="Too many suggestions requested; try again shortly",
            headers={"Retry-After": str(max(1, round(wait)))},
        )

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
    result = suggest_resolution(
        db, text, embedder, llm, role=Role.EMPLOYEE, prompt_version=SELF_SERVICE_PROMPT_VERSION
    )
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
        return SelfServiceAnswer(answer=result.answer, sources=list(result.sources))
    # No matching documents, not enough information, or the LLM failed: no answer, and the
    # form simply lets the employee submit the ticket.
    return SelfServiceAnswer(
        answer=None,
        sources=[],
        status_reason=result.status_reason or StatusReason.NO_RELEVANT_SOURCES,
    )
