---
id: KB-0058
title: SAP GUI connection errors
type: guide
audience: everyone
category: software
support_group: Service Desk
keywords: sap, sap gui, sap logon, partner not reached, connection to system failed, erp, transaction error
owner: Service Desk
last_reviewed: 2026-11-20
---

# SAP GUI connection errors

## Symptoms
- SAP Logon says "Partner not reached" or "Connection to system failed"
- The system you need is missing from the SAP Logon list
- A transaction stops with an authorization message

## Cause
SAP systems are only reachable on the company network, and the list of systems comes
from a central configuration. Authorization messages mean your SAP role is missing a
permission, not that SAP is broken.

## Fix
1. Connect to the VPN if you're remote, then try again.
2. Close SAP Logon and open it again to reload the system list.
3. Update SAP GUI from the **Company Portal** if you see a version warning.
4. For an authorization message, note the transaction code and the message text.

## Still not working?
- Missing permissions need approval: request the role with KB-0016, including the
  transaction code.
- For connection errors, submit a ticket to **Service Desk** with the system name.

## Related
- KB-0016 Software and SaaS access approval
- KB-0044 Can't reach an internal website
