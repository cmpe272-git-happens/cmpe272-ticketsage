---
id: KB-0086
title: Mapped network drive disconnected
type: guide
audience: everyone
category: network
support_group: Network Ops
keywords: mapped drive, network drive, drive letter missing, red x on drive, reconnect drive, unc path
owner: Network Ops
last_reviewed: 2026-11-20
---

# Mapped network drive disconnected

## Symptoms
- A network drive letter shows a **red X** or is missing
- "The network path was not found" when opening it
- The drive works in the office but not at home

## Cause
Mapped drives connect at sign-in. If you signed in before connecting to the network or
VPN, the drive stays disconnected until it reconnects.

## Fix
1. Connect to the VPN if you're remote.
2. Open the drive once; Windows often reconnects it automatically.
3. Sign out and back in, so the drives map again.
4. If the letter is gone, open the folder by its full network path from your team's
   documentation, and add it again with **Map network drive**.

## Still not working?
- **Access denied** on the folder is a permissions issue instead: see KB-0013.
- Otherwise, submit a ticket to **Network Ops** with the drive letter and path.

## Related
- KB-0013 Shared drive access
- KB-0001 VPN not connecting
