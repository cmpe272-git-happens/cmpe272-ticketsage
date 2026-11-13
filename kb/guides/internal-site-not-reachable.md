---
id: KB-0044
title: Can't reach an internal website
type: guide
audience: everyone
category: network
support_group: Network Ops
keywords: intranet, internal site, site can't be reached, dns, server not found, internal url, works in office only
owner: Network Ops
last_reviewed: 2026-11-13
---

# Can't reach an internal website

## Symptoms
- An internal site says "This site can't be reached" or "Server not found"
- It works in the office but not at home
- Public websites work fine

## Cause
Internal sites are only available on the company network. From outside the office you
must be on the VPN, and the address must be typed exactly.

## Fix
1. Connect to the **VPN** (KB-0001), then reload the page.
2. Check the address. Use the link from the intranet home page or your bookmarks.
3. Close and reopen the browser after connecting to the VPN.
4. Try another internal site. If none work, the VPN or network is the problem, not the site.

## Still not working?
- If only one site fails for everyone, the site itself may be down.
- Submit a ticket to **Network Ops** with the site address, the error, and whether you're in the
  office or on VPN.

## Related
- KB-0001 VPN not connecting
- KB-0003 Slow internet or network
