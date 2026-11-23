---
id: KB-0087
title: Limited connectivity or IP address conflict
type: guide
audience: everyone
category: network
support_group: Network Ops
keywords: limited connectivity, ip address conflict, no valid ip configuration, self-assigned ip, dhcp, unidentified network
owner: Network Ops
last_reviewed: 2026-11-20
---

# Limited connectivity or IP address conflict

## Symptoms
- "Limited connectivity", "No internet" or "Unidentified network"
- "Windows has detected an IP address conflict"
- The network settings show an address starting with 169.254

## Cause
Your laptop didn't get a network address from the network (DHCP), or another device is
using the same address.

## Fix
1. Turn Wi-Fi off and on, or unplug and replug the network cable.
2. Restart the laptop to request a new network address.
3. Run the operating system's **network troubleshooter**.
4. Don't set a fixed IP address yourself unless Network Ops told you to.

## Still not working?
- If several people nearby have the same problem, it's likely a network fault.
- Submit a ticket to **Network Ops** with your location and the address shown in network settings.

## Related
- KB-0002 Wi-Fi connection problems
- KB-0045 Wired network port not working
