# Milestone records

The [submission review](../docs/evidence/submission-review.md) tracks the current checks separately from the original milestone results.

Use this folder to track each milestone from planning through review and publication. Keep one record per milestone, link to supporting material in `docs/`, and update the record as decisions and evidence change.

## Workflow

1. Record the agreed objective, scope, prerequisites, acceptance criteria, and deliverables before implementation.
2. During the milestone, add dated progress notes and link relevant code, docs, tests, screenshots, and decisions. Record only work actually performed and verified.
3. At completion, record verification results, open issues, and the user's review/approval outcome.
4. Do not mark a milestone approved or start the next milestone until the user has reviewed and approved it.
5. At completion, update the milestone record and this index, commit the milestone deliverables, and push the commit to the configured Git remote. Record the commit and verified push result in the milestone record.
6. If no remote exists, report this explicitly and leave the push pending; do not claim that the milestone was pushed.

## Index

| Milestone | Stage | Status | Record |
|---|---|---|---|
| 01 | Understand and Plan | Approved and pushed (`a062548`) | [01-understand-and-plan.md](01-understand-and-plan.md) |
| 02 | Project foundation and upload | Approved and pushed (`d671f1a`) | [02-foundation-and-upload.md](02-foundation-and-upload.md) |
| 03 | Profiling and quality investigation | Approved and pushed (`6a27589`) | [03-profiling-and-quality.md](03-profiling-and-quality.md) |
| 04 | Controlled data cleaning | Approved and pushed (`43198dc`) | [04-controlled-cleaning.md](04-controlled-cleaning.md) |
| 05 | Deterministic analysis and visualizations | Approved and pushed (`ab1e0ad`) | [05-analysis-and-visualizations.md](05-analysis-and-visualizations.md) |
| 06 | Bounded Ask Your Data | Approved and pushed (`3551d3d`, phrasing fix `70d315b`) | [06-bounded-ask-your-data.md](06-bounded-ask-your-data.md) |
| 07 | Model assistance removal | Removed and verified; cleanup commit `ba808ee` pushed to `origin/main` | [07-model-assistance-removal.md](07-model-assistance-removal.md) |
| 08 | Dashboard UI/UX and themes | Approved and pushed (`0932c30`, navigation fix `70d315b`) | [08-dashboard-ui-ux.md](08-dashboard-ui-ux.md) |
| 09 | Deterministic insights | Approved and pushed (`22b2e27`) | [09-deterministic-insights.md](09-deterministic-insights.md) |
| 10 | Session report and exports | Approved and pushed (`4fef259`) | [10-session-reports.md](10-session-reports.md) |
| 11 | End-to-end verification and release review | Approved and pushed (`aab6184`) | [11-end-to-end-verification.md](11-end-to-end-verification.md) |
| 12 | Documentation and deployment | Public app deployed; synthetic live workflow and session reset verified; host-retention and screen-reader limits documented | [12-documentation-and-deployment.md](12-documentation-and-deployment.md) |

## Proposed roadmap

Milestones 5–13 follow the user-approved [Updated Roadmap](roadmap-v2.md). Milestone 7 records removal of model-backed features; the deterministic question contract remains in Milestone 6.

Update this index whenever milestone status changes. Supporting requirements, architecture, test strategy, and risk documents currently live in `docs/` and are linked from milestone records. The milestone record is authoritative for progress and approval status.
