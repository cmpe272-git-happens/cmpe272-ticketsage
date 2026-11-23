---
id: KB-0096
title: Trace a missing email
type: guide
audience: agents
category: email
support_group: Service Desk
keywords: message trace, email not delivered, missing email, quarantine, spam filter, delivery status, bounced
owner: Service Desk
last_reviewed: 2026-11-20
---

# Trace a missing email

## When to use
A user says an expected email never arrived, or an email they sent never reached the recipient.

## Before you start
- Get the sender address, recipient address, approximate time and subject.

## Steps
1. In the mail admin center, run a **message trace** for the sender, recipient and time window.
2. Read the delivery status:
   - **Delivered:** check the user's Junk folder and inbox rules.
   - **Quarantined:** review it; release it only if it's clearly safe.
   - **Failed:** read the error, such as size limit (KB-0094) or unknown recipient.
   - **Not found:** the email never reached our system; ask the sender to check their side.
3. Tell the user the result and close the ticket.

## Escalate
- If a quarantined email looks like phishing, don't release it; follow KB-0047.

## Related
- KB-0047 Triage a reported phishing email
- KB-0094 Attachment too large to send
