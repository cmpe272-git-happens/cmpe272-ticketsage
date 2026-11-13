---
id: KB-0015
title: Cloud VM not reachable
type: guide
audience: everyone
category: cloud
support_group: Cloud
keywords: vm, ec2, virtual machine, ssh, timeout, server down, can't connect to server
owner: Cloud
last_reviewed: 2026-11-04
---

# Cloud VM not reachable

## Symptoms
- SSH or remote desktop to a cloud VM times out
- A web app hosted on a VM doesn't load
- "Connection refused" or "Permission denied (publickey)"

## Cause
Common causes: the VM is stopped, you're not on VPN, a firewall (security group) rule
blocks you, or you're using the wrong SSH key.

## Fix
1. Connect to the VPN. Company VMs only accept connections from the company network.
2. In the AWS console, check the VM is **running** and its status checks pass.
3. Check you're using the correct host name and SSH key for that VM.
4. "Timeout" usually means a network or firewall rule; "Permission denied" usually means the wrong key.

## Still not working?
- Don't open firewall rules to the whole internet yourself.
- Submit a ticket to **Cloud** with the VM name, account, the exact error and when it started.

## Related
- KB-0001 VPN not connecting
- KB-0014 AWS console access
