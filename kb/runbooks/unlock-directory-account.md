---
id: KB-0033
title: Unlock a directory account and find the lockout source
type: guide
audience: agents
category: access
support_group: Identity & Access
keywords: active directory, account lockout, unlock account, event 4740, lockout source, bad password, repeated lockout
owner: Identity & Access
last_reviewed: 2026-11-13
---

# Unlock a directory account and find the lockout source

## When to use
A user is locked out (KB-0005), the 15-minute auto-unlock or self-service unlock didn't
work, or they get locked out again and again.

## Before you start
- Confirm the ticket came from the user's own account, or verify them as in KB-0032.
- You need the **account operator** role in the directory.

## Steps
1. In the directory admin tool, open the user and check that the account is **locked**.
2. Find **where** the bad passwords come from: on Windows domain controllers, lockouts are
   logged as **event 4740**, which names the calling computer.
3. **Unlock** the account.
4. Tell the user which device or app is sending the old password (for example a phone email
   app or a saved VPN password), and ask them to update it (KB-0005).

## Escalate
- If the source is a computer the user doesn't own, or the attempts come from outside the
  company, treat it as a security incident and set the ticket to **Critical**.

## Related
- KB-0005 Account locked out
- KB-0032 Reset a user's MFA (agent procedure)
