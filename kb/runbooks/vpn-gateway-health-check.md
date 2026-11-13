---
id: KB-0035
title: VPN gateway health check
type: guide
audience: agents
category: network
support_group: Network Ops
keywords: vpn gateway, vpn outage, many users can't connect, certificate expired, radius, capacity, licenses
owner: Network Ops
last_reviewed: 2026-11-13
---

# VPN gateway health check

## When to use
Several users report VPN problems at the same time, or KB-0001 didn't help a user whose
password and account are fine.

## Steps
1. Check the **monitoring dashboard** for the VPN gateways: status, CPU, and number of connected users.
2. Compare connected users with the **licence or capacity limit**. Near the limit, new users are refused.
3. Check that the gateway can reach the **authentication service** (directory or RADIUS). If it
   can't, every login fails with "authentication failed".
4. Check the **certificate expiry date** on the gateway. An expired certificate blocks all clients.
5. Try connecting with a test account to confirm the problem.

## If it's an outage
- Set one ticket to **Critical**, link the other users' tickets to it, and post a status
  message so users don't keep submitting new tickets.

## Escalate
- Hardware failure or a vendor bug: open a case with the VPN vendor and note it in the ticket.

## Related
- KB-0001 VPN not connecting
- KB-0003 Slow internet or network
