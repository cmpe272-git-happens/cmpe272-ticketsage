# AI evaluation results

Numbers for the report and slides (#78). Each run used the same scoring (`backend/app/eval/scoring.py`, rules in [README.md](README.md)), the agent role, and the pinned MiniLM embeddings. Full reports, with every answer, are in [`results/`](results/).

## Runs

| Run | Tickets | Model (classify + RAG) | Prompts | Calls | Cost |
|---|---|---|---|---|---|
| [1](results/2026-11-25-openai-gpt-5.4-mini.md) | 30 eval | OpenAI `gpt-5.4-mini` | `classify_v1` + `rag_v1` | 59 | ~5 cents |
| [2](results/2026-11-26-openai-gpt-5.4-mini.md) | 30 eval | OpenAI `gpt-5.4-mini` | `classify_v2` + `rag_v1` | 59 | ~5 cents |
| [3](results/2026-11-26-anthropic-claude-haiku-5-5.md) | 30 eval | Claude Haiku 5.5 | `classify_v2` + `rag_v1` | 65 | ~1.5 cents |
| [4](results/2026-11-26-openai-gpt-5.4-mini-holdout.md) | 10 hold-out | OpenAI `gpt-5.4-mini` | `classify_v2` + `rag_v1` | 20 | ~2 cents |

## Results

Vague tickets are scored only on being flagged for review; answers listed in `also_acceptable` count as correct.

| Metric | 1. v1, OpenAI | **2. v2, OpenAI** | 3. v2, Claude Haiku | 4. v2, OpenAI, hold-out |
|---|---|---|---|---|
| Category | 25/29 (86%) | **27/29 (93%)** | 27/29 (93%) | 8/10 (80%) |
| Priority (exact) | 23/29 (79%) | **26/29 (90%)** | 26/29 (90%) | 10/10 (100%) |
| Priority within one level | 28/29 (97%) | **29/29 (100%)** | 29/29 (100%) | 10/10 (100%) |
| Support group | 24/29 (83%) | **28/29 (97%)** | 28/29 (97%) | 8/10 (80%) |
| **All three right** | 17/29 (59%) | **24/29 (83%)** | 24/29 (83%) | 8/10 (80%) |
| **Urgent rated too low** (target 0) | 1 | **0** | 0 | 0 |
| Expected doc sent to the LLM | 27/28 (96%) | 27/28 (96%) | 27/28 (96%) | 9/9 (100%) |
| **Answer cites an expected doc** | 27/28 (96%) | **27/28 (96%)** | 21/28 (75%) | 9/9 (100%) |
| Answered a ticket with no KB answer | none | none | none | none |
| Vague / no-answer tickets flagged | 2/2 | 2/2 | 2/2 | 1/1 |
| RAG failed (invalid answer twice) | 0 | 0 | 4 | 0 |
| Average time per ticket | 2.2 s | 2.3 s | 3.2 s | 2.6 s |

**Chosen for the demo:** OpenAI `gpt-5.4-mini` with `classify_v2` and `rag_v1` (run 2).

## Findings

1. **`classify_v2` fixed the clear prompt gaps.** All three right went from 59% to 83%, and no urgent ticket is rated too low any more. The demo ticket (EV-0001, VPN after a password change) is now network / high / Network Ops instead of access / Identity & Access; the leaked AWS key goes to Cloud and the phishing password to Identity & Access.
2. **The gains carry over to unseen tickets.** v2's rules were written after seeing run 1, so 10 new hold-out tickets were written and labelled before testing: 80% all three right (run 2: 83%), 100% correct citations, nothing urgent rated too low. With 10 tickets, one ticket is 10 points, so this is an indication, not proof.
3. **A wrong category does not mean a wrong fix.** In every misclassified ticket (5 in run 2, 2 in run 4) the answer still cited the expected article and the steps were right (checked by reading them); the ticket with no KB answer correctly got none. Retrieval and classification are separate steps, so the agent only has to override the category, priority or group.
4. **Claude Haiku 5.5 ties on classification but is weaker on grounded answers** with our prompt: 4 answers were invalid twice (the logs record only the error type, by design), and 3 more said "not enough information" where OpenAI answered. It is cheaper (~1.5 vs ~5 cents per run) and slightly slower.
5. **Confidence still does not separate right from wrong.** Run 2: 0.96 on right answers vs 0.95 on wrong ones (Claude: 0.85 vs 0.83). Only vague tickets fall below 0.6, which is why every suggestion needs an agent's decision.
6. **The remaining mistakes are judgement calls or borderline categories:** priority one level off (EV-0007, EV-0024, EV-0030), a git SSH-key error read as access (EV-0013), a mapped network drive read as access (HO-03) and browser certificate warnings read as network (HO-09). For all three category mistakes (EV-0013, HO-03, HO-09), the retrieved article already had the right category and group, so giving the classifier the retrieved articles is the next improvement.

## Limitations

- Small samples: 30 tickets (one ticket ≈ 3 points) and 10 hold-out tickets (one ticket = 10 points).
- One run per configuration; LLM answers vary slightly between runs.
- Labels were written by the team; priority is a judgement call, so "within one level" is also reported.
- Answer text was checked by hand only for the misclassified tickets; the "Answers to check by hand" section of each report is for a fuller check.

## Next

- Give the classifier the retrieved articles' category and group as a hint (`classify_v3`), then re-run both ticket sets.
- Find out why Claude's RAG answers were invalid (about 14 calls with debug logging).
- A cross-encoder reranker could improve "expected doc ranked first" (18/28); not needed for answer quality, since the right document reaches the LLM in 96–100% of tickets.
