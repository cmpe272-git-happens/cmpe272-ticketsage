---
id: KB-0089
title: Firewall rule request
type: policy
audience: everyone
category: network
support_group: Network Ops
keywords: firewall rule, open port, allow traffic, network access between systems, connection blocked, security group change
owner: Network Ops
last_reviewed: 2026-11-20
---

# Firewall rule request

## Purpose
Allow only the network traffic that systems need, so a problem in one system can't
spread to others.

## Rule
- By default, traffic between systems is blocked unless a rule allows it.
- Rules are as narrow as possible: specific source, destination, port and protocol.
- Rules opening a system to the whole internet need Security approval.
- Every rule has an owner and is reviewed yearly; unused rules are removed.

## Who approves
- The **owner of the destination system**.
- **Network Ops** reviews and applies it. Security reviews internet-facing rules.

## How to request
1. Submit a **service request** with the source, destination, port, protocol and the reason.
2. Include an end date if it's temporary.
3. Standard rules are done within 3 working days.

## Related
- KB-0015 Cloud VM not reachable
- KB-0060 Database client can't connect
