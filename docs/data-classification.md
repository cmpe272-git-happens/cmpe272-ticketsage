# Data classification

How TicketSage treats each kind of data in tickets, the knowledge base, AI calls and logs.
The code that applies this policy is [`backend/app/pii.py`](../backend/app/pii.py).

Based on: NIST SP 800-122 (PII), NIST SP 800-63 (authenticators such as passwords and MFA
codes), GDPR (personal data) and PCI DSS (card data).

## Classes

| Class | Examples | Who may see it | Handling |
|---|---|---|---|
| **Secret** | Passwords, MFA or verification codes, API keys, access tokens, private keys | **Nobody**, including agents and admins | Masked **before the ticket is saved** (`mask_secrets`) |
| **Sensitive PII** | Card numbers, US Social Security numbers | **Nobody** in IT tickets | Masked before the ticket is saved (`mask_secrets`) |
| **Contact PII** | Names, email addresses, phone numbers, usernames | The requester, agents working the ticket, admins | Masked before the **LLM, the knowledge base and logs** (`mask_pii`) |
| **Internal** | IP addresses, hostnames, asset tags, desk port labels, error codes | Employees and agents | **Kept**: needed for troubleshooting, not personal |
| **Public** | KB articles for everyone, ticket numbers (`INC-1001`) | Everyone | No masking |

**Quick test:**
1. Could it sign someone in or move money? → **Secret** or **Sensitive PII**: mask everywhere, on save.
2. Does it point to a specific person? → **Contact PII**: hide from the LLM, the KB and logs.
3. Neither? → keep it.

## Where masking happens

| Data flow | Function | Owner |
|---|---|---|
| Ticket saved to the database | `mask_secrets()` | Ticket API (#13) |
| Ticket text sent to the LLM (triage, RAG, self-service) | `mask_pii()`; the LLM code only accepts its `MaskedText` result | AI service (#33, #45, #56) |
| KB documents and resolved tickets loaded into search | `mask_pii()` during ingestion | KB ingestion (#29) |
| Logs and metrics | Never contain ticket, document or question text; only counts and timings | Everyone |
| Notifications and queue events | Carry ticket ids and titles, not descriptions | Notification worker, events |

Masked values are replaced with placeholders such as `[EMAIL]`, `[PHONE]`, `[SECRET]`, `[CARD]`,
`[SSN]`, `[NAME]` and `[USERNAME]`. Masking is one-way: the original ticket keeps the contact
details agents need, but never secrets.

## Limits

Masking is pattern-based. It can miss personal data written in free text, such as a
colleague's name. To reduce that risk:
- KB-0030 asks users not to include personal data or secrets in tickets.
- The LLM provider should be configured not to retain or train on our data.
- Repository tests fail if any KB article or resolved ticket contains detectable PII.
