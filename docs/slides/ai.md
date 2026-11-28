# Sukruti slides: AI, RAG and evaluation

Slide-ready contents for the team deck (#96), in the same format as `docs/slides/platform.md`, `docs/slides-navaneeth.md` and `docs/slides/ui.md`. Each slide has a suggested visual, the bullets and a short speaker note. Every number comes from [`docs/eval/results.md`](../eval/results.md).

## Slide 1 — From a new ticket to a suggestion in seconds

**Visual:** the flow below as four boxes.

```
Ticket ─▶ Mask ─▶ Check ─▶ Classify + RAG ─▶ Human support agent decides
          names,  no orders   category, priority,   Accept / Override,
          secrets to the LLM  group + cited fix     then 👍 / 👎
```

- The AI never changes a ticket by itself: every applied value is a human support agent's choice
- Runs in a background worker fed by the SNS → SQS event, so creating a ticket never waits for the AI
- Every AI step is audited with labels and ids only, never the ticket text

**Speaker note:** "When an employee submits a ticket, the AI worker picks it up from the queue. First it masks personal data, then it checks for prompt injection. Then it classifies the ticket and writes a suggested fix from our knowledge base. The human support agent sees all of this in the AI panel and decides: accept it, or override it. The AI never edits the ticket itself."

## Slide 2 — Answers come only from our own knowledge base

**Visual:** three cards: search by meaning, keep only good matches, cite or be rejected.

- **Search by meaning:** MiniLM turns each KB section into 384 numbers; Postgres pgvector finds the closest ones to the ticket
- **Keep only good matches:** sources scoring under 0.35 are dropped and at most 5 go to the LLM; no good match means no answer, never a made-up fix
- **Cite or be rejected:** every answer must cite the articles it used; an answer citing anything else is thrown away
- Employees only see articles for everyone; human support agents also see internal runbooks and past resolved tickets

**Speaker note:** "RAG means retrieval-augmented generation. Instead of letting the LLM answer from memory, we first search our knowledge base by meaning. Only good matches are sent, and the LLM must cite them. If nothing matches, it says nothing, which is better than a confident wrong answer. The same pipeline powers the employee's 'Try this first'."

## Slide 3 — Real LLM calls on tickets with known answers

**Visual:** three big numbers: 30, 10, 0.

- **30 test tickets**, written and labelled by hand: the right category, priority, group and help article for each
- **10 new tickets**, written after the prompt was finished, so it could not be tuned to them
- **Safety goal 0:** urgent tickets marked too low; this mistake matters most, so it has its own target
- Each run: the same scoring script, the same embeddings, about 5 cents in API calls

**Speaker note:** "We didn't just try a few tickets by hand. We wrote 30 test tickets with the correct answers, ran the real AI on them, and scored every answer automatically. Because we improved the prompt after seeing those results, we also wrote 10 new tickets afterwards: a fair test the prompt had never seen."

## Slide 4 — A better prompt took us from 59% to 83%

**Visual:** this table, with the demo column highlighted.

| | First prompt | **Improved prompt (demo)** | Same prompt on Claude Haiku | Improved prompt on 10 new tickets |
|---|---|---|---|---|
| Category, priority and group all correct | 59% | **83%** | 83% | 80% |
| Answer points to the right help article | 96% | **96%** | 75% | 100% |
| Urgent tickets marked too low (goal: 0) | 1 | **0** | 0 | 0 |

- First three columns: 30 test tickets; last column: 10 tickets written after the prompt was finished
- Demo model: OpenAI `gpt-5.4-mini` with `classify_v2` + `rag_v1`
- Even when the category was wrong, the suggested fix was right

**Speaker note:** "The first prompt got all three fields right on 59% of tickets. After adding clear rules, for example VPN problems are network and leaked cloud keys go to the cloud team, it went up to 83%, with no urgent ticket rated too low. Claude Haiku did just as well at classifying but cited the right article less often, so we chose OpenAI for the demo. On 10 brand-new tickets the improved prompt scored 80%, so the gain is real, not memorised."

## Slide 5 — Built so a wrong AI answer can't do damage

**Visual:** three big numbers: 0 of 7, 8 of 10, 0.96 / 0.95.

- **0 of 7 attacks worked:** tickets that tried to give the AI orders changed nothing; the obvious ones never reach the LLM
- **8 of 10 duplicates caught**, with 0 false alarms out of 10 (similarity 0.60)
- **Confidence 0.96 when right, 0.95 when wrong:** like most LLMs, the model rates itself as very sure either way, so nothing is applied automatically
- Also: personal data masked before every LLM call, least-privilege search, an audit entry for every AI step

**Speaker note:** "We red-teamed the AI with tickets that try to give it instructions; none of the attacks changed the outcome. Duplicate detection caught 8 of 10 duplicate pairs with no false alarms. And one honest finding: the AI is about equally confident when it is right and when it is wrong. We measured that, which is exactly why a human support agent makes the final call. The search score does reliably show when the knowledge base has no answer, and we use it to stay silent instead of guessing."

## Slide 6 — Limits and next steps

**Visual:** three cards.

- **Bigger test sets:** with 30 tickets one ticket is about 3 points, with 10 it is 10; one run per setup
- **Let the classifier see the article:** in all 3 wrong categories, the retrieved article already had the right one
- **Better confidence:** ask several times and check agreement, or calibrate on more labelled tickets
- **Learn from resolved tickets:** turn good resolutions into new KB articles

**Speaker note:** "Our test sets are small, so treat each number as roughly plus or minus 10 points. The clearest next step is to give the classifier the article that retrieval already found. To sum up: the AI does the first pass, and a human support agent owns the decision."
