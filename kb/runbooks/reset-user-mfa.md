---
id: KB-0032
title: Reset a user's MFA (agent procedure)
type: guide
audience: agents
category: access
support_group: Identity & Access
keywords: mfa reset, lost phone, new phone, authenticator, identity verification, re-register mfa
owner: Identity & Access
last_reviewed: 2026-11-13
---

# Reset a user's MFA (agent procedure)

## When to use
A user lost their phone or can't use their old one, and the self-service steps in KB-0006 don't work.

## Before you start: verify identity
MFA resets are a common target for social engineering. **Never reset MFA based on a chat or
email alone.** Verify the user in one of these ways:
- A video call where the user shows their company ID badge, or
- Confirmation from the user's manager in the ticket.

Record which method you used in the ticket.

## Steps
1. In the **identity admin portal**, open the user's account and go to the MFA methods.
2. **Remove all registered methods** (old phone, old app).
3. Require the user to **register MFA at next sign-in**.
4. Tell the user to sign in and follow the setup in KB-0006 right away.
5. Check the recent sign-in log for the user. Look for sign-ins from unknown locations.

## Escalate
- If the sign-in log shows activity the user doesn't recognize, treat it as a security incident:
  set the ticket to **Critical** and follow KB-0026.

## Related
- KB-0006 MFA setup and new phone
- KB-0018 Lost or stolen device policy
- KB-0026 Sign-in alert or MFA prompt you didn't expect
