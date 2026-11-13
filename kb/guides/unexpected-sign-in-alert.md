---
id: KB-0026
title: Sign-in alert or MFA prompt you didn't expect
type: guide
audience: everyone
category: security
support_group: Identity & Access
keywords: unexpected mfa prompt, sign-in alert, unknown login, account compromised, suspicious activity, mfa fatigue
owner: Identity & Access
last_reviewed: 2026-11-13
---

# Sign-in alert or MFA prompt you didn't expect

## Symptoms
- Your phone shows an MFA approval request when you weren't signing in
- You get an email about a sign-in from a new location or device
- You get many MFA prompts in a row

## Cause
Someone may know your password and is trying to sign in. Sending many prompts in the
hope that you approve one by mistake is a common attack.

## Fix
1. **Deny** the MFA prompt. Never approve a prompt you didn't start.
2. Change your company password now (KB-0004).
3. Submit an incident marked **Critical** to **Identity & Access**, with the time of the
   alert and a screenshot.

## Still not working?
- If prompts keep coming after the password change, call the Service Desk right away.
- If you approved a prompt by mistake, say so in the ticket. That's important information.

## Related
- KB-0004 Password reset
- KB-0006 MFA setup and new phone
- KB-0025 Report a phishing email
