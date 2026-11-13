---
id: KB-0028
title: Request a new cloud resource
type: policy
audience: everyone
category: cloud
support_group: Cloud
keywords: new vm, new server, s3 bucket, database, cloud account, aws resource, sandbox, cost
owner: Cloud
last_reviewed: 2026-11-13
---

# Request a new cloud resource

## Purpose
Keep cloud resources secure, tagged and within budget.

## Rule
- New cloud resources (servers, databases, storage buckets) are created by the **Cloud** team
  or through approved templates, not by hand in production accounts.
- Every resource needs an **owner**, a **cost center** and an **end date** or review date.
- Storage must not be public unless the Cloud team and Security approve it.
- Sandbox accounts are deleted after 30 days unless renewed.

## Who approves
1. **Your manager** approves the business need and cost.
2. The **Cloud** team checks size, security and cost before creating it.

## How to request
1. Submit a **service request** in TicketSage, for example "Need a test database for the
   reporting project".
2. Include the purpose, size, how long you need it, the cost center and the owner.
3. The Cloud team replies with the access details, usually within 2 working days.

## Related
- KB-0014 AWS console access
- KB-0015 Cloud VM not reachable
