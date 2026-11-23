---
id: KB-0060
title: Database client can't connect
type: guide
audience: everyone
category: software
support_group: Service Desk
keywords: database, sql client, dbeaver, connection refused, timeout, login failed for user, postgres, sql server
owner: Service Desk
last_reviewed: 2026-11-20
---

# Database client can't connect

## Symptoms
- The SQL client shows "Connection refused" or a timeout
- "Login failed for user" when connecting
- It worked last week and stopped without changes on your side

## Cause
Company databases only accept connections from the company network. Login failures
usually mean an expired database password or a missing database role.

## Fix
1. Connect to the VPN if you're remote.
2. Check the host name, port and database name against your team's connection details.
3. Timeout: the database may be down for maintenance; check the IT status page (KB-0088).
4. Login failed: sign in with your current company account if the database uses it, or
   ask the database owner to confirm your access.

## Still not working?
- New database access needs approval (KB-0016).
- Submit a ticket to **Service Desk** with the database name and the exact error.

## Related
- KB-0015 Cloud VM not reachable
- KB-0088 Check the IT status page during an outage
