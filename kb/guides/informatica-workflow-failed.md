---
id: KB-0059
title: Informatica workflow failed
type: guide
audience: everyone
category: software
support_group: Service Desk
keywords: informatica, workflow failed, mapping error, session failed, etl job, data load failed, connection error
owner: Service Desk
last_reviewed: 2026-11-20
---

# Informatica workflow failed

## Symptoms
- A scheduled workflow or mapping shows **Failed** in the monitor
- A data load didn't finish and reports are missing data
- The session log mentions a connection or database error

## Cause
Most failures come from a source or target database that was unavailable, a changed
database password in a saved connection, or bad data in the input.

## Fix
1. Open the run in the monitor and read the **first** error in the session log. Later
   errors are often caused by the first one.
2. Connection errors: check the source and target systems are up, and that the saved
   connection's database sign-in is current.
3. Data errors: find the rejected rows and fix the data at the source.
4. Re-run the workflow only after the cause is fixed, so data isn't loaded twice.

## Still not working?
- Submit a ticket to **Service Desk** with the workflow name, run time and the first error.

## Related
- KB-0021 Informatica BDM login problems
- KB-0060 Database client can't connect
