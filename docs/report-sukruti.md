# 6. AI, RAG and Evaluation

TicketSage uses AI for two jobs: **triage**, which suggests a category, priority and support group for each new ticket, and **suggested fixes**, which drafts a resolution from the company knowledge base with cited sources. The AI only suggests. A human support agent accepts or overrides every suggestion, and every AI step is written to the audit log. This section describes the AI design, the retrieval-augmented generation (RAG) [1] pipeline, how we evaluated it, and the risks we planned for.

## 6.1 AI design

When a ticket is created, the API publishes a `TicketCreated` event. SNS fans it out to an SQS queue, and a background AI worker picks it up, so creating a ticket never waits for the AI. The worker runs four steps:

1. **Mask:** names, emails, phone numbers and usernames are replaced with placeholders before any text reaches the LLM. Secrets such as passwords and API keys are masked before the ticket is even saved. The rules follow our data-classification policy, which is based on NIST SP 800-122 [2].
2. **Check:** a prompt-injection filter looks for text that tries to give the AI orders ("ignore previous instructions", fake `SYSTEM:` lines), the top risk in the OWASP Top 10 for LLM applications [3]. Flagged tickets are not sent to the LLM; they go straight to human review.
3. **Classify:** the LLM returns the category, priority, support group and a confidence score as structured output. Suggestions below 0.6 confidence are marked *needs review*.
4. **RAG answer:** the RAG pipeline (Section 6.2) drafts a fix with citations.

The human support agent sees the result in the AI panel and can **accept** or **override** each field, then rate the answer with thumbs up or down. The AI never changes a ticket by itself. Each suggestion is stored with the model, prompt version, confidence, cited sources and the agent's decision, so the admin dashboard can show how often agents accept the AI's suggestion.

## 6.2 RAG design

**Knowledge base.** The KB holds 100 articles (guides, policies and internal runbooks) written by the team for a fictional company, plus 100 synthetic resolved tickets. Each article has an audience: *everyone* or *agents only*. KB-0001 was informed by public university IT help pages [4]–[7]; the rest were written from general IT-support practice.

**Search by meaning.** Each article is split at its headings, and each chunk is turned into a 384-number embedding with the all-MiniLM-L6-v2 sentence-transformer [8], [9]. The embeddings are stored in PostgreSQL with pgvector [10], so search is a SQL query in the same database as the tickets.

**Only good matches.** For each article, the best-matching chunk is kept if it scores at least 0.35 similarity, and at most 5 articles are sent to the LLM in full. If nothing passes the cut-off, the system gives no answer rather than a guess.

**Cite or be rejected.** The LLM must answer only from the articles it was given and list the ones it used. An answer that cites anything else is rejected and retried once. Employees only see *everyone* articles; agents also see runbooks and past resolved tickets.

**Self-service.** The same pipeline powers "Try this first" on the new-ticket form. An employee sees a cited fix before submitting. If they click "That fixed it", no ticket is created, and the dashboard reports this as the deflection rate.

The LLM provider is swappable behind one interface. We tested OpenAI `gpt-5.4-mini` [11] and Claude Haiku 5.5 [12].

## 6.3 Evaluation

**Method.** We wrote 30 test tickets with the correct category, priority, group and expected KB article for each. A script runs every ticket through the real pipeline and scores the answers automatically. Because we improved the prompt after seeing the first results, we also wrote **10 new hold-out tickets** afterwards, to check that the gains weren't tuned to the test set. Each run cost 2–5 cents.

| Metric | First prompt | **Improved prompt (demo)** | Same prompt, Claude Haiku | Improved prompt, 10 hold-out tickets |
|---|---|---|---|---|
| Category, priority and group all correct | 59% | **83%** | 83% | 80% |
| Answer cites the right KB article | 96% | **96%** | 75% | 100% |
| Urgent tickets rated too low (goal 0) | 1 | **0** | 0 | 0 |
| Made up an answer with no KB match | 0 | **0** | 0 | 0 |

**Findings.**

- **Clearer prompt rules raised accuracy from 59% to 83%**, with no urgent ticket under-rated. The hold-out score of 80% shows the gain carries over to unseen tickets.
- **A wrong category didn't mean a wrong fix.** In every misclassified ticket the answer still cited the right article, so the agent only had to correct a label.
- **Model choice:** Claude Haiku tied on classification but cited the right article less often, so the demo uses OpenAI.
- **Confidence isn't reliable on its own.** The model reported 0.96 on right answers and 0.95 on wrong ones. Modern neural networks are known to be overconfident [13], which is why a human makes every final decision. The retrieval score, however, was lowest on the tickets that had no KB answer, which supports the "no match, no answer" rule.
- **Prompt injection:** of 7 attack tickets, the filter stopped 3 and the LLM ignored the other 4, so **0 of 7 changed the outcome**.
- **Duplicate detection** caught 8 of 10 duplicate pairs with no false alarms, at a similarity threshold of 0.60.

**Limits.** The test sets are small: one ticket is about 3 points out of 30, or 10 points out of 10. Each setup was run once, and the labels were written by the team. Full results are in `docs/eval/results.md`.

## 6.4 Risks and mitigations

| Risk | Mitigation |
|---|---|
| **Hallucinated fixes** | Answers only from retrieved KB sources; citations required and checked; no answer when nothing matches |
| **Wrong or overconfident triage** | Nothing is applied automatically; the agent accepts or overrides; low confidence is flagged for review; acceptance rate is tracked |
| **Prompt injection** [3] | Filter before the LLM; ticket text is passed as data, not instructions; output must match a fixed schema |
| **Personal data sent to the LLM** | Masking before every LLM call and KB load; secrets masked before saving; logs hold ids and counts only |
| **Agents-only content shown to employees** | Search is filtered by audience and role |
| **LLM outage, slowness or cost** | AI runs in a background worker, so tickets work without it; 60-second timeout on self-service; LLM mocked in CI; each eval run costs cents |
| **Small test set** | Hold-out set written after prompt changes; results reported as roughly ±10 points |

## References

[1] P. Lewis et al., "Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks," in *Proc. NeurIPS*, 2020.

[2] E. McCallister, T. Grance and K. Scarfone, "Guide to Protecting the Confidentiality of Personally Identifiable Information (PII)," NIST SP 800-122, 2010.

[3] OWASP, "LLM01:2025 Prompt Injection," OWASP Top 10 for LLM Applications. [Online]. Available: https://genai.owasp.org/llmrisk/llm01-prompt-injection/

[4] St. Louis Community College, "GlobalProtect won't connect after a password change." [Online]. Available: https://help.stlcc.edu/support/solutions/articles/23000133827

[5] University of Illinois, "VPN, Windows Network Sign-in After Password Change." [Online]. Available: https://answers.uillinois.edu/116364

[6] University of Illinois, "AITS VPN Password Update." [Online]. Available: https://answers.uillinois.edu/113104

[7] University at Buffalo, "Log in remotely after password change." [Online]. Available: https://buffalo.edu/ubit/service-guides/accounts/your-ubitname-account/managing-your-ubitname-and-password/log-in-remote.html

[8] N. Reimers and I. Gurevych, "Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks," in *Proc. EMNLP-IJCNLP*, 2019.

[9] Hugging Face, "sentence-transformers/all-MiniLM-L6-v2," model card. [Online]. Available: https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2

[10] pgvector: Open-source vector similarity search for Postgres. [Online]. Available: https://github.com/pgvector/pgvector

[11] OpenAI, "API documentation." [Online]. Available: https://platform.openai.com/docs

[12] Anthropic, "Claude API documentation." [Online]. Available: https://docs.anthropic.com

[13] C. Guo, G. Pleiss, Y. Sun and K. Q. Weinberger, "On Calibration of Modern Neural Networks," in *Proc. ICML*, 2017.
