---
name: review-brief
description: Use when opening or updating an MR, or writing or updating a Jira ticket description (GAMAPASS) — puts an ASCII 流程圖 on the ticket and a Summary／Merge Danger／上線順序／Test description on the MR.
---

# Review brief

Every GAMAPASS Jira description gets an ASCII **flowchart**, and every MR description gets the same short shape
(Summary, Merge Danger, 上線順序, Test, Ticket), so a reviewer sees what changed, how risky it is to land, and how it
ships.
The exemplar for the ticket is GAMAPASS-3690; match its shape when unsure.

Two branches; run the ones the task touches:

- **MR side**: creating an MR (including inside `gama-be:create-mr` or a repo's `/mr`, whose description you write here) or updating its description.
- **Jira side**: creating a ticket or rewriting its description (including through the `jira` skill's
  `build_ticket.py`). The `jira` skill still owns the section structure; this skill adds the 流程圖.

## Steps

### 1. Gather the facts

- Ticket: read it with the `jira` skill. MR: `glab mr view <iid>`, `git diff origin/main..HEAD`, the design doc if the
  ticket names one.
- Done when every branch you will draw and every change you will describe is traced to a line of code you have read
  (for a ticket written before implementation: to the agreed design).

### 2. Jira side: flowchart

- Updating an existing ticket: PUT overwrites the whole description, so first check nobody else edited it
  (`.../issue/<KEY>?fields=updated&expand=changelog`) and rebuild from the current description, not from memory.
- Placement: inside 【實作方式】, a `{"h": "流程圖"}` block, then for each diagram a `{"p": "N. <對象／階段>"}` caption
  followed by `{"code": ..., "lang": "text"}`. One diagram per actor or phase (e.g. the job itself, then rollout).
- Style: a vertical **tree** drawn with `│ ▼ ├─ └─ ─►`, left edge only. Boxes and right-hand borders misalign once
  CJK characters render, so the tree is the whole vocabulary.
- Draw failure branches too (what happens on error, where it resumes). Identifiers stay in English verbatim.
- Send with `build_ticket.py`: `--dry-run`, read the preview, then send.

### 3. MR side: description

Write the description to a scratchpad file. New MR: pass it to `glab mr create --description "$(cat <file>)"`.
Existing MR: `glab mr update <iid> --description "$(cat <file>)"`, then confirm `merge_when_pipeline_succeeds`
is unchanged.

Sections, in order:

1. `## Summary` — what changes and why it is needed, as bullets naming the new functions/RPCs/jobs.
2. `## Merge Danger` — the door call and 影響範圍 (see below).
3. `## 上線順序` (or `## 合併／上線順序`) — numbered, including cross-repo and deploy steps.
4. `## Test` — a before and an after: the test this MR adds or that failed before it, or the output on DEV before
   and after. Name any pre-existing failure on main as unrelated.
5. `## Ticket` link, then the attribution footer.

No review checklist section.

#### Merge Danger

Every MR carries it, including docs-only, hotfix and deploy-repo MRs that skip `quiz-me`. It tells the reviewer how
slowly to read: skim a two-way door with a small 影響範圍, read a one-way door line by line.

You make the call from `git diff origin/main..HEAD` and the ticket or spec, and write it without asking the author:

```
## Merge Danger
- Door：one-way｜需手動修復｜two-way — <為什麼；one-way 寫上線順序第幾步之後回不去，two-way 寫怎麼退回>
- 影響範圍：<誰／什麼會壞：哪些 client、哪個環境、哪張表>
```

The **revert test** decides the door: after this MR is merged and deployed, does reverting it and redeploying put
the world back? Answer each question from a line of the diff you have read:

1. **State outside the code**: is data deleted, rewritten or backfilled? A revert leaves it as it is.
2. **Left the system**: is anything sent out (a notification, a webhook, an issued token, a response to a service
   provider)? It stays sent.
3. **Depended on**: can an external client, another team or a released app version start relying on the new
   behaviour? Reverting then breaks them.
4. **Old code, new data**: will the reverted code meet data written while this MR was live (a new enum value, a new
   Redis value format, a new column value) and fail on it?

Grade by the worst answer:

- **two-way**: all four are no; a revert MR restores everything.
- **需手動修復**: a revert plus a manual data fix or cleanup restores it; name the fix.
- **one-way**: some effect stays whatever is done afterwards.

The door opens at a step of 上線順序, not always at merge: behind a toggle, merging is two-way and switching the
toggle on is the one-way step. Name that step.

Examples of one-way in Gama repos: a migration that drops or renames a column or table; a proto field removed or
renumbered; a behaviour change on an externally consumed API (e.g. an OpenID endpoint); a notification already sent;
a one-off data backfill.

Updating an existing MR: rerun the revert test on the new diff and rewrite the section when the grade or the
影響範圍 changes. Report the door call in your reply so the author can overrule it.

## Done when

- Jira side: the preview shows the 流程圖 under 【實作方式】 and the send succeeded.
- MR side: the description has all five sections, Merge Danger states a door graded by the revert test (all four
  questions answered) and an 影響範圍, and auto-merge state is as before.
- Report the links. Notify Google Chat only if the user asks in this message.
