---
id: KB-0014
title: AWS console access
type: guide
audience: everyone
category: cloud
support_group: Cloud
keywords: aws, aws console, cloud access, iam, role, permission denied, sso
owner: Cloud
last_reviewed: 2026-11-04
---

# AWS console access

## Symptoms
- You can't sign in to the AWS console
- You see the wrong AWS accounts, or none
- "You are not authorized to perform this action"

## Cause
AWS access goes through **company SSO**. You see only the accounts and roles your team
has been approved for.

## Fix
1. Open the **AWS access portal** from the IT Self-Service portal, not the public AWS sign-in page.
2. Sign in with your work email and MFA.
3. Pick the right account and role (for example, **Developer** or **ReadOnly**).
4. For "not authorized", check you picked the right role for the task.

## Still not working?
- New access or a higher role needs manager approval. Request it as described in
  KB-0016 Software and SaaS access approval.
- Submit a ticket to **Cloud** with the account name, role and the exact error.

## Related
- KB-0007 SSO login errors
- KB-0015 Cloud VM not reachable
- KB-0016 Software and SaaS access approval
