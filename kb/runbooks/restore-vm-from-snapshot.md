---
id: KB-0100
title: Restore a cloud server from a snapshot
type: guide
audience: agents
category: cloud
support_group: Cloud
keywords: restore snapshot, vm restore, ec2 snapshot, rollback server, broken server, disk restore, backup
owner: Cloud
last_reviewed: 2026-11-20
---

# Restore a cloud server from a snapshot

## When to use
A cloud server is broken after a bad change or data loss, and the owner asks to roll back.

## Before you start
- Confirm with the server **owner** which date to restore to. Anything written after it is lost.
- Check a snapshot exists for that date.

## Steps
1. Create a **new disk** from the chosen snapshot, in the same zone as the server.
2. Stop the server, swap the old disk for the restored one, and keep the old disk.
3. Start the server and ask the owner to check the application and data.
4. When the owner confirms, delete the old disk after 7 days.
5. Record the snapshot date and steps in the ticket.

## Escalate
- No snapshot for the needed date, or a production database server: escalate to the Cloud
  lead before changing anything.

## Related
- KB-0015 Cloud VM not reachable
- KB-0049 Restore deleted files from a shared drive or OneDrive
