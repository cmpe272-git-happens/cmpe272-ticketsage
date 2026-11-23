---
id: KB-0065
title: Service account request
type: policy
audience: everyone
category: access
support_group: Identity & Access
keywords: service account, system account, non-human account, integration account, application account, shared login
owner: Identity & Access
last_reviewed: 2026-11-20
---

# Service account request

## Purpose
Let applications and scripts sign in to systems safely, without using a person's account.

## Rule
- Applications must use a **service account**, never an employee's personal account.
- Every service account has a named **owner** and a backup owner.
- It gets only the permissions the application needs, and can't be used for interactive sign-in.
- Its credentials are stored in a secrets vault and rotated at least yearly.
- Accounts unused for 90 days are disabled.

## Who approves
- The **system owner** of each system the account will access.
- **Identity & Access** reviews and creates it.

## How to request
1. Submit a **service request** with the application name, owner, systems and permissions needed.
2. Identity & Access delivers the credentials through the secrets vault, never by email or chat.

## Related
- KB-0017 Password policy
- KB-0064 Using the company password manager
