---
id: KB-0034
title: Grant an AWS role through SSO
type: guide
audience: agents
category: cloud
support_group: Cloud
keywords: aws, iam identity center, permission set, grant access, role assignment, least privilege, sso
owner: Cloud
last_reviewed: 2026-11-13
---

# Grant an AWS role through SSO

## When to use
An **approved** access request (KB-0016) asks for AWS console access or a higher role.

## Before you start
- Check that the ticket has **manager approval**. For production accounts, the account owner
  must approve too.
- Give the **smallest role** that does the job (for example **ReadOnly** before **Developer**).
  Never grant administrator access on request alone.

## Steps
1. In **AWS IAM Identity Center**, find the user (synced from the company directory).
2. Assign the requested **permission set** for the requested **AWS account** only.
3. For temporary needs, add an end date to the ticket and set a reminder to remove it.
4. Ask the user to open the AWS access portal (KB-0014) and confirm they see the account.
5. Record the account, permission set and approval in the ticket for the audit log.

## Escalate
- Requests for administrator access, or access to billing or security accounts, go to the
  Cloud team lead.

## Related
- KB-0014 AWS console access
- KB-0016 Software and SaaS access approval
- KB-0028 Request a new cloud resource
