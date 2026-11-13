---
id: KB-0048
title: Lock and wipe a lost or stolen device
type: guide
audience: agents
category: security
support_group: Service Desk
keywords: remote wipe, lock device, lost laptop, stolen phone, device management, retire device, mdm
owner: Service Desk
last_reviewed: 2026-11-13
---

# Lock and wipe a lost or stolen device

## When to use
A user reports a lost or stolen laptop or phone (KB-0018). Handle it as **Critical**.

## Before you start
- Confirm the report came from the device owner or their manager.
- Find the device in the **device management** console by the user or asset tag.

## Steps
1. **Lock** the device remotely right away.
2. **Reset the user's password** and sign them out of all sessions.
3. Remove the lost device from the user's MFA methods (KB-0032) if it was their phone.
4. **Wipe** the device:
   - Company laptop: full wipe.
   - Personal phone with company apps: wipe **company data only**, not the user's personal data.
5. Record the time of the lock and wipe, and the police report number if stolen.

## Escalate
- If the device held sensitive data (customer, finance or HR files), inform the security team.

## Related
- KB-0018 Lost or stolen device policy
- KB-0032 Reset a user's MFA (agent procedure)
