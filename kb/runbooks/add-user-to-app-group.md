---
id: KB-0073
title: Add a user to an application's access group
type: guide
audience: agents
category: access
support_group: Identity & Access
keywords: provisioning, add to group, app assignment, sso group, grant application access, role group
owner: Identity & Access
last_reviewed: 2026-11-20
---

# Add a user to an application's access group

## When to use
An access request (KB-0016) has all approvals and the application gives access through
a directory group.

## Before you start
- Check every required approval is in the ticket (manager, and app owner where needed).
- Find the group that matches the requested **role**, not the role of a colleague.

## Steps
1. In the identity admin portal, open the application's groups.
2. Add the user to the group for the approved role only.
3. Wait for the sync (usually under 30 minutes), then ask the user to sign in.
4. If the app creates accounts on first sign-in, confirm the account appeared.
5. Record the group and approvals in the ticket.

## Escalate
- If no group matches the requested role, ask the app owner which role to use. Don't
  create new groups without them.

## Related
- KB-0016 Software and SaaS access approval
- KB-0007 SSO login errors
