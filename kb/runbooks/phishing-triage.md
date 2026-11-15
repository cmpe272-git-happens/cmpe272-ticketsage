---
id: KB-0047
title: Triage a reported phishing email
type: guide
audience: agents
category: security
support_group: Service Desk
keywords: phishing triage, reported email, email headers, malicious link, block sender, purge email, user clicked
owner: Service Desk
last_reviewed: 2026-11-13
---

# Triage a reported phishing email

## When to use
A user reports a suspicious email (KB-0025), or forwards one in a ticket.

## Steps
1. **Don't open links or attachments** on your own laptop. Use the email security tool's preview.
2. Check the sender's real address and the email headers. Look for look-alike domains.
3. Decide: **phishing**, **spam**, or **safe**. Note the reason in the ticket.
4. For phishing: block the sender and the link in the email security tool, and remove the same
   email from other mailboxes that received it.
5. Ask the user: **did you click the link, open an attachment, or enter your password?**

## If the user clicked or entered a password
- Set the ticket to **Critical**, ask the user to change their password now (KB-0004), and
  check their recent sign-ins as in KB-0032.

## Escalate
- Many users affected, or a password was entered: escalate to the security team.

## Related
- KB-0025 Report a phishing email
- KB-0026 Sign-in alert or MFA prompt you didn't expect
