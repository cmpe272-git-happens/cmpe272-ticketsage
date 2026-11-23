---
id: KB-0099
title: Respond to a leaked cloud access key
type: guide
audience: agents
category: cloud
support_group: Cloud
keywords: leaked access key, exposed credentials, key in git, rotate keys, revoke access key, compromised credentials
owner: Cloud
last_reviewed: 2026-11-20
---

# Respond to a leaked cloud access key

## When to use
A cloud access key was found in code, a ticket, chat or a public repository, or a
security alert says a key was exposed. Always **Critical**.

## Steps
1. **Deactivate the key immediately** in the cloud console. Don't wait to find out who uses it.
2. Check the key's recent activity in the audit logs for unknown actions or locations.
3. Look for new resources, users or roles created with the key, and remove anything
   unauthorized.
4. Create a replacement through the secrets vault for the owner, and update the
   application to read it from there, not from code.
5. Remove the key from the place it leaked, including Git history.
6. Record the timeline in the ticket.

## Escalate
- Any sign the key was used by someone else: escalate to the security team at once.

## Related
- KB-0065 Service account request
- KB-0050 Run a major incident and keep users informed
