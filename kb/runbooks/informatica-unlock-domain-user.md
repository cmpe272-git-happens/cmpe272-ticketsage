---
id: KB-0031
title: Informatica BDM - unlock or reset a domain user
type: guide
audience: agents
category: access
support_group: Identity & Access
keywords: informatica, bdm, administrator, domain user, account locked, unlock user, security domain, ldap sync
owner: Identity & Access
last_reviewed: 2026-11-13
---

# Informatica BDM - unlock or reset a domain user

## When to use
A user gets "User authentication failed" in Informatica after following KB-0021, and their
company account is not locked (KB-0033).

## Before you start
- Confirm the ticket came from the user's own company account.
- You need the **Informatica administrator** role for the domain.

## Steps
1. Sign in to **Informatica Administrator** with your admin account.
2. Open the **Security** area and find the user in the **company directory** security domain.
3. If the account shows as **locked**, unlock it. Informatica locks users after repeated failed logins.
4. If the user is missing, run a **directory sync** for the security domain, then search again.
5. Users in the **Native** domain have separate passwords. Don't create Native users for
   employees; they should use the company directory domain.
6. Ask the user to sign in again and confirm in the ticket.

Menu names vary between Informatica versions; use the version's admin guide if a step differs.

## Escalate
- If unlocking doesn't help and other users are affected, escalate to the Informatica platform
  owner as a possible domain or directory connection problem.

## Related
- KB-0021 Informatica BDM login problems
- KB-0033 Unlock a directory account and find the lockout source
