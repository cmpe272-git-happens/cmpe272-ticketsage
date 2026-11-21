---
id: KB-0097
title: Cloud cost alert received
type: guide
audience: everyone
category: cloud
support_group: Cloud
keywords: cost alert, budget exceeded, aws bill, unexpected cloud cost, spending alarm, cost anomaly
owner: Cloud
last_reviewed: 2026-11-20
---

# Cloud cost alert received

## Symptoms
- An email says your team's cloud budget is over its limit
- A cost anomaly alert names a service or account
- Your project's monthly cloud cost jumped suddenly

## Cause
Common causes are resources left running after testing, large data transfers, or a
script creating resources in a loop.

## Fix
1. Open the alert and note the **account**, **service** and **date** with the extra cost.
2. In the cloud console, check for servers, databases or storage you no longer need.
3. Stop or delete unused test resources. Check with your team before deleting anything shared.
4. Turn on automatic stop schedules for development servers outside working hours.

## Still not working?
- If you can't find the cause, or the cost keeps rising, submit a ticket to **Cloud** with
  the alert details. Mark it **High** if costs are still growing quickly.

## Related
- KB-0028 Request a new cloud resource
- KB-0014 AWS console access
