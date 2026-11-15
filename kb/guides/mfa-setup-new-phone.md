---
id: KB-0006
title: MFA setup and new phone
type: guide
audience: everyone
category: access
support_group: Identity & Access
keywords: mfa, 2fa, two-factor, authenticator app, new phone, lost phone, verification code
owner: Identity & Access
last_reviewed: 2026-11-04
---

# MFA setup and new phone

## Symptoms
- You're setting up multi-factor authentication (MFA) for the first time
- You got a new phone and no longer get MFA prompts
- Your codes are rejected

## Cause
MFA is linked to one phone. A new phone, a reinstalled app, or a wrong phone clock
stops the prompts and codes from working.

## Fix
**First-time setup**
1. Install the company **Authenticator app** on your phone.
2. Sign in to the **IT Self-Service portal** and open **Security → Set up MFA**.
3. Scan the QR code with the app and approve the test prompt.

**New phone (old phone still works)**
1. In the portal, open **Security → Add device** and scan the QR code with the new phone.
2. Remove the old phone from the list.

**Codes are rejected**
- Set your phone's date and time to **automatic**, then try again.

## Still not working?
- If you no longer have your old phone, submit a ticket to **Identity & Access**. They will
  confirm your identity and reset MFA.

## Related
- KB-0004 Password reset
- KB-0007 SSO login errors
- KB-0018 Lost or stolen device policy
