---
name: gama-datadog
description: Use when investigating Gama Pass services in Datadog — logs, errors, P1/P2 alerts, pods/cronjobs/jobs, load or latency, whether something ran or is still called in DEV/TEST/STG/PROD, or watching a rollout or backfill.
---

# gama-datadog

Datadog for Gama Pass lives on the **us5** site and is reached through the claude.ai Datadog connector
(`mcp__claude_ai_Datadog__*`), **read-only**. Tags, attributes, log messages and metric names are in
[references/gama-tags.md](references/gama-tags.md); known incident shapes in
[references/incident-patterns.md](references/incident-patterns.md); `execute_code` recipes in
[references/query-recipes.md](references/query-recipes.md).

## Steps

1. **Pin the scope.** Service (ask when the user says "Gama Pass": it can mean gama-auth or the separate
   gama-pack-api), env, and the time window. The user speaks 台灣時間 (UTC+8); queries take UTC `…Z`.
   Done when service, env and a UTC window are written down.
2. **Pick the lane.**
   - *Quick check* — one question, about five calls: run it inline.
   - *Investigation* — several hypotheses, alert triage, large result sets: dispatch a subagent with the
     brief below. It returns conclusions and evidence, never raw logs.
   - *Watch* — a rollout, job or backfill over hours: a `/loop` prompt naming the job／pod, cluster,
     namespace, start time and the messages to watch; it reports anomalies only.
3. **Query** under the rules below. Before blaming a component, check the matching shape in
   incident-patterns.md.
4. **Report.** Conclusion first, every time in 台灣時間, the numbers behind it, and for each claim the user may
   want to recheck an Explorer query plus its `https://us5.datadoghq.com/...` link. Concluding that something
   never happened also states the retention cutoff.

## Query rules

- Counts, peaks and breakdowns go through `execute_code` aggregates (recipes file): facet `limit` ≤ 50,
  coarse time buckets, a pause between calls. A 400 group-limit error means fewer groups or wider buckets;
  a 429 means back off and return what you have.
- `search_datadog_logs` is for reading samples: `limit` ≤ 20 and the named fields you need.
  `extra_fields: ["*"]` with a high limit has flooded context to 80 KB.
- Load questions are answered with **peaks** (per-minute or per-second max), not daily averages.
- DEV／TEST／STG gateway and backstage logs often lack `env:` — filter `host:*shared-<env>*` instead.
- Identify a caller by `client_id` mapped through the deploy repo; `redirect_uri` has misled before.
- Absence is not proof: PROD log retention is about 15 days, and a deleted pod leaves no exit code (use
  Kubernetes events).
- A claim that Redis or the DB is healthy needs a metric behind it.
- Escape `/` in `@method` values (`@method:\/user.User\/GetUsersByOpenIDs`).
- Out of reach for this account: log pipelines, the Flex tier (403: Flex is not available for the organization),
  `search_datadog_services`, every write tool. Leave `storageTier` unset in `execute_code` (default `indexes`).

## Subagent brief

```
Read-only Datadog investigation via mcp__claude_ai_Datadog__* (us5). Load the gama-datadog skill first.
Question: <one sentence>
Scope: service <…>, env <…>, window <UTC start>–<UTC end> (= 台灣時間 <…>)
Already known / ruled out: <…>
Return (under 400 words): conclusion; the numbers behind it; Explorer queries + us5 links;
retention or permission limits hit. No raw log dumps, no emails／phones／tokens.
```
