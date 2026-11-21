---
id: KB-0062
title: App deployment failed on a device
type: guide
audience: agents
category: software
support_group: Service Desk
keywords: company portal install failed, app deployment, device management, install error code, app not showing, assignment
owner: Service Desk
last_reviewed: 2026-11-20
---

# App deployment failed on a device

## When to use
An app from the Company Portal won't install, or an assigned app never appears on a
user's laptop.

## Steps
1. In **device management**, open the device and check the app's install status and error code.
2. Check the device last synced recently. If not, ask the user to restart and sync from
   the Company Portal.
3. Check the app is **assigned** to a group the user is in.
4. Check free disk space and that the operating system version meets the app's requirements.
5. Retry the install from device management.

## Common causes
- Not enough disk space (most common)
- The user isn't in the assignment group
- A previous version is half-installed: remove it, then retry

## Escalate
- If the same error appears on many devices, the app package may be broken. Inform the
  app packaging owner with the error code.

## Related
- KB-0011 Installing approved software
- KB-0061 Repair or reinstall Office on a user's laptop
