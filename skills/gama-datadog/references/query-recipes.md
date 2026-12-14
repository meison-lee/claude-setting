# execute_code recipes

Verified on 2026-12-14. If a call fails with an unknown member or request-shape error, look the operation up with
`search_datadog_sdk` before retrying.

## Peak per minute for a log query
```js
import { client, v2 } from "@datadog/datadog-api-client";
const logs = new v2.LogsApi(client.createConfiguration());
const r = await logs.aggregateLogs({ body: {
  filter: { query: 'service:gama-auth env:prod @method:\\/user.User\\/Login*',
            from: '2026-11-10T01:00:00Z', to: '2026-11-10T03:00:00Z' },   // leave storageTier unset
  compute: [{ aggregation: 'count', type: 'timeseries', interval: '1m' }],
}});
const pts = r.data?.buckets?.[0]?.computes?.c0 ?? [];   // [{ time, value }]
// return only the max point (time → 台灣時間) and the total, never the whole series
```

## Breakdown by a facet
```js
groupBy: [{ facet: '@client', limit: 20, sort: { type: 'measure', aggregation: 'count', order: 'desc' } }]
// compute: [{ aggregation: 'count' }]; read bucket.by and bucket.computes.c0
```
Without `type: 'measure'` the sort is alphabetical and the first bucket is not the top one. Never combine a
high-cardinality facet with a 1m timeseries over many hours.

## Loops over many queries
Pause about one second between calls; on 429 stop and return the partial result with a note.

## Did a cronjob／job run?
1. Kubernetes events or `kubernetes_state.job.*` for the job name in the window.
2. Its completion log message (gama-tags.md) in the same window.
3. Report the retention cutoff if nothing is found.
