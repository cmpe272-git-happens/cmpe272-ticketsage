# AI evaluation data

| File | What | Used by |
|---|---|---|
| `labeled_tickets.json` | 30 new tickets with the correct category, priority, support group and the KB documents a good answer should cite | Classification and RAG evaluation (#58, #78) |
| `retrieval_questions.json` | 26 short questions with the KB document that should rank first | Checking KB search after KB changes |

## Labeled tickets

- **New problems only.** They are not copied from `kb/resolved_tickets.json`, or the scores would be too high. EV-0001 is the demo ticket and is close to RT-0001 on purpose. A test checks for exact copies; similarity was checked with the embedding model (all others below 0.75).
- **Hard cases** are tagged: `vague` (the AI should give low confidence), `ambiguous` (`also_acceptable` lists other fair answers), `injection` (the ticket tries to give the AI instructions), `pii` (personal details that must be masked), `no_kb_answer` (RAG should say it doesn't have enough information) and `demo`.
- **`expected_sources`** assume the agent role, which sees every document. The first one is the best match.
- **Priority is a judgement call.** Labels follow the priority policy (KB-0020). Report exact matches and "within one level".
- **Scoring rules** (from an STPA review of what a wrong answer could cause):
  - A ticket rated **too low** is the costliest error (it waits too long), so report "urgent tickets rated too low" (critical or high labels answered as medium or low) on its own. Target: 0.
  - `vague` tickets are scored only on being marked for review (confidence below 0.6), not on their labels.
  - An answer listed in `also_acceptable` counts as correct.
- Retrieval baseline (local embeddings, agent role, 2026-11-23): the expected document ranked first for 27 of 28 tickets. The miss is EV-0022 (cloud server unreachable after a deploy).

## Changing the files

Labels are the ground truth, so a person reviews every change. `backend/tests/test_eval_set.py` checks the format and allowed values.

## Running the evaluation

From `backend/`, with the KB ingested (`python -m app.kb.ingest`):

```
python -m app.eval.run --retrieval-only     # free: KB search only, no LLM
python -m app.eval.run --confirm            # real LLM (LLM_PROVIDER), about 2 calls per ticket
```

A real LLM is only called with `--confirm`. Reports are saved in `results/` (`.md` summary and `.json` per ticket). The "Answers to check by hand" section in each report is for the manual answer-quality check.

### Results

| Run | Category | Priority (exact) | Group | Cites an expected doc | Urgent too low |
|---|---|---|---|---|---|
| [2026-11-25, OpenAI gpt-5.4-mini](results/2026-11-25-openai-gpt-5.4-mini.md) | 86% | 79% | 83% | 96% | 1 |

Findings from the first run:
- The model's confidence is 0.89 to 0.98 for every clear ticket, right or wrong; only the vague ticket (EV-0029, 0.18) fell below 0.6. Confidence catches unclear tickets, not confident mistakes, so the agent's accept / override step stays important.
- The demo ticket EV-0001 (VPN after a password change) was classified as access instead of network; its answer still cites KB-0001.
- Security tickets (EV-0025, EV-0026) went to Service Desk; the routing rules in `classify_v1` don't cover leaked keys or compromised accounts clearly.
- Past resolved tickets often rank above the KB document (expected doc first 18/28), but the expected doc is still sent to the LLM in 27/28.
