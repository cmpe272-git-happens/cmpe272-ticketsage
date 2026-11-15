---
id: KB-0001
title: VPN not connecting
type: guide
audience: everyone
category: network
support_group: Network Ops
keywords: vpn, remote access, password change, authentication failed, globalprotect
owner: Network Ops
last_reviewed: 2026-11-04
---

# VPN not connecting

## Symptoms
- VPN app says "Authentication failed" or keeps reconnecting
- Started right after you changed your company password
- Your work laptop won't accept your new password when you're away from the office

## Cause
The VPN app still has your **old saved password**. Work laptops also remember the old
password until they reach the company network.

## Fix
1. In the VPN app, click **Disconnect**, then **Settings → Account → Sign out**.
2. Sign in with your **new** password and approve the MFA prompt.
3. Click **Connect**.
4. If your laptop rejects the new password, sign in with the **old** one, connect to the
   VPN, then lock and unlock the laptop with the new password.

## Still not working?
- Restart and try a different VPN server in the app.
- Check that your account isn't locked (KB-0005).
- Submit a ticket to **Network Ops** with the error message and a screenshot.

## Related
- KB-0004 Password reset
- KB-0005 Account locked out
- KB-0006 MFA setup and new phone
