---
id: KB-0052
title: Macros blocked or file opens in Protected View
type: guide
audience: everyone
category: software
support_group: Service Desk
keywords: macros blocked, protected view, enable editing, security risk banner, excel macro, vba, read only file
owner: Service Desk
last_reviewed: 2026-11-20
---

# Macros blocked or file opens in Protected View

## Symptoms
- A yellow **Protected View** banner and you can't edit the file
- A red banner says "Microsoft has blocked macros from running"
- A spreadsheet's buttons or automation stopped working

## Cause
Files that come from the internet or email are opened read-only to protect you. Macros in
those files are blocked, because macros are a common way to spread malware.

## Fix
1. If you trust the sender and expected the file, click **Enable Editing**.
2. For macros in a trusted work file, save it to your **OneDrive or a shared drive** first,
   then open it from there.
3. **Never enable macros in a file you didn't expect**, even if it looks like it's from a
   colleague. Report it as phishing instead (KB-0025).

## Still not working?
- If a team tool relies on macros, ask your manager to request that the file's location be
  added to the trusted locations. Submit a ticket to **Service Desk** with the file path.

## Related
- KB-0025 Report a phishing email
- KB-0041 Word, Excel or PowerPoint keeps crashing
