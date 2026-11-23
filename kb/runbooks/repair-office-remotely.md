---
id: KB-0061
title: Repair or reinstall Office on a user's laptop
type: guide
audience: agents
category: software
support_group: Service Desk
keywords: office repair, reinstall office, remote support, device management, outlook broken, office corrupted
owner: Service Desk
last_reviewed: 2026-11-20
---

# Repair or reinstall Office on a user's laptop

## When to use
Office apps keep crashing or won't open after the user tried KB-0041.

## Before you start
- Confirm the laptop is online in the **device management** console.
- Ask the user to save and close all Office files.

## Steps
1. From device management, run the **Office quick repair** action on the device.
2. If the problem stays, run the **online repair**. It needs the network and takes longer.
3. If repair fails, uninstall Office from device management, then reassign the Office app
   so it reinstalls automatically.
4. Ask the user to sign in to Office with their work account and test the failing app.
5. Note in the ticket which step fixed it.

## Escalate
- If several users see the same crash after an update, open a parent ticket and inform
  the Office service owner.

## Related
- KB-0041 Word, Excel or PowerPoint keeps crashing
- KB-0062 App deployment failed on a device
