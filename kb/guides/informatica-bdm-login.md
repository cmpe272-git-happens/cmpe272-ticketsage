---
id: KB-0021
title: Informatica BDM login problems
type: guide
audience: everyone
category: software
support_group: Identity & Access
keywords: informatica, bdm, big data management, developer tool, login failed, user authentication failed, security domain
owner: Identity & Access
last_reviewed: 2026-11-13
---

# Informatica BDM login problems

## Symptoms
- The Informatica Developer tool or Administrator page says "User authentication failed"
- Login worked before, but stopped after a password change
- You can sign in to other company apps, but not Informatica

## Cause
Informatica checks your login against a **security domain**. Most problems come from
choosing the wrong domain, using an old password, or an Informatica account that is
locked after too many failed attempts.

## Fix
1. On the login screen, choose the **company directory** security domain, not **Native**.
2. Sign in with your **company username and current password** (the same one you use for email).
3. If you recently changed your password, close the Developer tool fully and open it again.
4. Wait 15 minutes if you tried several times. Repeated failures can lock the account.

## Still not working?
- Check that your company account isn't locked (KB-0005).
- If you never had Informatica access, request it as described in KB-0016.
- Submit a ticket to **Identity & Access** with the exact error, the time, and whether you use
  the Developer tool or the web Administrator.

## Related
- KB-0005 Account locked out
- KB-0016 Software and SaaS access approval
- KB-0007 SSO login errors
