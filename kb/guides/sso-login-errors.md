---
id: KB-0007
title: SSO login errors
type: guide
audience: everyone
category: access
support_group: Identity & Access
keywords: sso, single sign-on, login loop, access denied, app login, redirect
owner: Identity & Access
last_reviewed: 2026-11-04
---

# SSO login errors

## Symptoms
- An app keeps sending you back to the sign-in page (login loop)
- "Access denied" or "You are not assigned to this app"
- SSO worked yesterday but not today

## Cause
Old browser cookies cause most login loops. "Not assigned" means you don't have
access to that app yet.

## Fix
1. Open the app in a **private / incognito** browser window. If that works, clear cookies
   for the sign-in site in your normal browser.
2. Sign out of all company apps, close the browser, then sign in again.
3. Make sure you're using your **work email**, not a personal account.

## Still not working?
- "Not assigned to this app" means you need access. Request it as described in
  KB-0016 Software and SaaS access approval.
- Otherwise, submit a ticket to **Identity & Access** with the app name and a screenshot of the error.

## Related
- KB-0006 MFA setup and new phone
- KB-0016 Software and SaaS access approval
