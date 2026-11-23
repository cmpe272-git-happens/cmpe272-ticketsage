---
id: KB-0056
title: Tableau dashboard not refreshing
type: guide
audience: everyone
category: software
support_group: Service Desk
keywords: tableau, dashboard, report not updating, data refresh failed, extract refresh, stale data, bi report
owner: Service Desk
last_reviewed: 2026-11-20
---

# Tableau dashboard not refreshing

## Symptoms
- A dashboard still shows yesterday's (or older) numbers
- "Data source refresh failed" in the dashboard's details
- Some charts are empty or show an error icon

## Cause
Dashboards read from a saved copy of the data (an extract) that refreshes on a schedule.
Refreshes fail when the source database password changed, the source is down, or the
refresh took too long.

## Fix
1. Check the dashboard's **Data Sources** page for the last successful refresh time.
2. Reload the page and clear filters. Sometimes a filter hides new data.
3. If you own the dashboard, open the failed refresh and read the error. Update the saved
   database sign-in if it changed, then run the refresh again.

## Still not working?
- If you don't own the dashboard, contact its owner (shown on the dashboard page).
- Otherwise, submit a ticket to **Service Desk** with the dashboard name and the refresh error.

## Related
- KB-0060 Database client can't connect
- KB-0059 Informatica workflow failed
