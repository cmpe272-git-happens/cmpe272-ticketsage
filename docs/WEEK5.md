# Week 5 Step-by-Step: Mon Nov 23 to Tue Dec 1 (Polish, documents, demo)

**Goal:** everything submitted to Canvas by **Mon Nov 30** (one day early), then present on **Tue Dec 1**. Submissions: report (.docx), slides (.pptx), demo video (link or file), GitHub repo link. Thanksgiving is Thu Nov 26, so the heavy work is Mon to Wed and Sat to Mon.

## What blocks what

```
Bug bash (Mon) ─▶ fixes (Mon–Tue) ─▶ test screenshots (Tue) ─▶ README final (Tue)
Report sections to Juilee (Tue noon) ─▶ report first draft (Tue night) ─▶ review over Thanksgiving ─▶ final (Sun) ─▶ edit (Mon)
Slides from each person (Wed noon) ─▶ slides draft (Wed night) ─▶ slides final (Sat)
Demo script final (Wed) ─▶ demo video (Sat) ─▶ rehearsals (Sun, Mon) ─▶ present (Tue)
```

---

## Mon Nov 23: Bug bash

| # | Who | Task |
|---|---|---|
| 1 | All | Bug bash on AWS, each person testing someone else's area: Thanzeel tests AI and RAG, Navaneeth tests the frontend, Sukruti tests the workflow and SLA, Juilee tests the full demo script. File issues |
| 2 | All | Fix the bugs assigned to you (bug fixes only, no new features) |

## Tue Nov 24

| # | Who | Task |
|---|---|---|
| 3 | All | Finish bug fixes. Run your test suites and save **screenshots of passing tests** to `docs/test-results/` (backend pytest, frontend Vitest, Playwright E2E, CI run on GitHub) |
| 4 | All | Send your report sections to Juilee **by noon** |
| 5 | Juilee | Merge sections into the Canvas template; first full draft by tonight |
| 6 | Thanzeel | README final: core vs. extra features list with screenshots, setup steps checked on a clean clone, test results section, link to the demo video placeholder |

## Wed Nov 25: Sync (30 min)

| # | Who | Task |
|---|---|---|
| 7 | All | Send Sukruti 2 to 3 slides for your area **by noon** (with screenshots or diagrams) |
| 8 | Sukruti | Slides first draft: problem, goals, architecture, features, AI evaluation, enterprise concepts, demo, results, lessons learned |
| 9 | Thanzeel | Final demo script: who presents which part, timing (8 to 10 minutes), exact clicks and inputs |
| 10 | All | Sync: walk through the slides draft and demo script |

## Thu Nov 26 to Fri Nov 27: Thanksgiving (light, async)

| # | Who | Task |
|---|---|---|
| 11 | All | Read the full report and slides; leave comments. Fix any small bugs you find |
| 12 | Juilee | Apply report comments; table of contents, figure numbers, references (libraries, datasets, papers, tools, including AI tools used) |

## Sat Nov 28: Video day

| # | Who | Task |
|---|---|---|
| 13 | Thanzeel + all | **Record the demo video** following the script; each person narrates their part. Thanzeel edits and uploads it (YouTube unlisted or Google Drive) and adds the link to the README |
| 14 | Sukruti | Slides final, including demo screenshots and the video link |

## Sun Nov 29: Code freeze

| # | Who | Task |
|---|---|---|
| 15 | All | **Rehearsal 1**, timed, using the live AWS app. Note anything slow or confusing |
| 16 | Thanzeel | Code freeze: merge last fixes, tag `v1.0` on GitHub |
| 17 | Juilee | Report final draft with architecture and ER diagrams, test results and evaluation numbers |

## Mon Nov 30: Submit

| # | Who | Task |
|---|---|---|
| 18 | All | **Rehearsal 2** with the changes from rehearsal 1 |
| 19 | Thanzeel | Final editing pass on the report (tone, grammar, consistency); export .docx |
| 20 | Thanzeel | **Submit to Canvas:** report .docx, slides .pptx, demo video link/file, GitHub repo link. You can resubmit tomorrow if anything changes |

## Tue Dec 1: Presentation day

| # | Who | Task |
|---|---|---|
| 21 | Thanzeel | One hour before: check the AWS app (`/health`, log in with each persona), reset the demo data with the seed script |
| 22 | Navaneeth | Have the full app running locally with Docker Compose on a laptop as a backup |
| 23 | All | Present. If the live demo fails, switch to the video |
| 24 | Thanzeel | Resubmit to Canvas only if something changed; deadline 11:59 pm |

---

## Per-person order

**Thanzeel:** 1 → 2 → 3 → 4 → 6 → 7 → 9 → 10 → 11 → 13 → 15 → 16 → 18 → 19 → 20 → 21 → 23 → 24
**Navaneeth:** 1 → 2 → 3 → 4 → 7 → 10 → 11 → 13 → 15 → 18 → 22 → 23
**Sukruti:** 1 → 2 → 3 → 4 → 7 → 8 → 10 → 11 → 13 → 14 → 15 → 18 → 23
**Juilee:** 1 → 2 → 3 → 4 → 5 → 7 → 10 → 11 → 12 → 13 → 15 → 17 → 18 → 23
