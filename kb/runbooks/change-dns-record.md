---
id: KB-0091
title: Change an internal DNS record
type: guide
audience: agents
category: network
support_group: Network Ops
keywords: dns record, hostname, a record, cname, internal domain, name resolution, ttl, dns change request
owner: Network Ops
last_reviewed: 2026-11-20
---

# Change an internal DNS record

## When to use
A service request asks to add, change or remove an internal host name, for example for a
new server or a moved application.

## Before you start
- Check the request is approved by the **owner of the system** the name points to.
- Check the name follows the naming standard and isn't already in use.

## Steps
1. Note the record's current value, so you can roll back.
2. Lower the record's time-to-live (TTL) a day ahead for planned moves, so the change
   spreads faster.
3. Make the change in the DNS management console.
4. Check the new value resolves correctly from the office network and over VPN.
5. Record the old value, new value and time in the ticket.

## Escalate
- Changes to public (internet-facing) names need Security review.
- If resolution breaks after the change, roll back and escalate to the network lead.

## Related
- KB-0044 Can't reach an internal website
- KB-0089 Firewall rule request
