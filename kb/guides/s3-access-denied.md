---
id: KB-0098
title: Cloud storage bucket access denied
type: guide
audience: everyone
category: cloud
support_group: Cloud
keywords: s3, bucket, access denied, 403 forbidden, cannot read file from bucket, upload failed, storage permissions
owner: Cloud
last_reviewed: 2026-11-20
---

# Cloud storage bucket access denied

## Symptoms
- "Access Denied" or "403 Forbidden" when reading or uploading to a storage bucket
- You can list files but can't download them
- A script that worked before now fails with a permissions error

## Cause
Bucket access depends on your role, the bucket's own rules, and sometimes encryption key
permissions. Changing to a different role or account is the most common cause.

## Fix
1. Check you're signed in to the **right account and role** in the AWS access portal (KB-0014).
2. Check the bucket name and path; a typo can also show as access denied.
3. If downloads fail but listing works, you may be missing permission to the encryption key.
4. For scripts, check which role they run as; it may differ from yours.

## Still not working?
- New access needs approval (KB-0016).
- Submit a ticket to **Cloud** with the bucket name, the action that failed and the role you used.

## Related
- KB-0014 AWS console access
- KB-0034 Grant an AWS role through SSO
