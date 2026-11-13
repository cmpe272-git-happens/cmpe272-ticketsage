---
id: KB-0049
title: Restore deleted files from a shared drive or OneDrive
type: guide
audience: agents
category: software
support_group: Service Desk
keywords: restore files, deleted files, recover folder, previous version, backup, recycle bin, overwritten file
owner: Service Desk
last_reviewed: 2026-11-13
---

# Restore deleted files from a shared drive or OneDrive

## When to use
A user deleted or overwrote work files and can't get them back themselves.

## Before you start
- Ask the user to check their **OneDrive recycle bin** and **Version history** first. Most
  files can be restored there without IT.
- For a shared drive, confirm the user had access to the folder (KB-0013). Never restore files
  into a folder the user couldn't see before.

## Steps
1. Get the exact file or folder path, and the date it was last correct.
2. **OneDrive:** use the admin restore for the user's OneDrive to that date.
3. **Shared drive:** restore from the nightly backup snapshot for that date into a
   **new folder** next to the original, so nothing current is overwritten.
4. Ask the user to check the restored files, then close the ticket.

## Escalate
- Large restores (whole team folders) or files older than the backup retention period:
  escalate to the storage owner.

## Related
- KB-0013 Shared drive access
- KB-0023 OneDrive file sync problems
