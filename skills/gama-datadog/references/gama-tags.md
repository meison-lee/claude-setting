# Gama Pass tags in Datadog

## Services
`gama-auth` (most traffic), `gama-api-gateway`, `gama-backpack`, `gama-sender`, `gama-backstage-web-server`,
`gama-oauth-web`, `gama-official-website`, `gama-auth-migrator`; workers such as
`gama-auth-process-cdp-worker`. `gama-pack-api` is a different product ("Gama Pass" app) in its own cluster.

## Environments and Kubernetes
| env | cluster | namespace |
|---|---|---|
| prod | `gke-prod` (BCP: `gke-prod-bcp`), GCP project `hidol-prod` | `gama-accounts-prod` |
| stg | `gke-shared-stg` (BCP: `gke-shared-stg-bcp`) | `gama-accounts-stg` |
| test／dev | `gke-shared-test`／`gke-shared-dev` | — |
gama-pack-api: cluster `gke-gama-pack-prod`, project `gama-pack-prod`.

- In `gke-prod`, CPU and memory are tagged by `kube_deployment`, not `service`:
  `kubernetes.cpu.usage.total{kube_deployment:gama-auth,kube_cluster_name:gke-prod}`.
- Jobs and cronjobs: `kube_job:gama-auth-backfill-<id>`, `kube_cronjob:<name>`, `pod_name:<prefix>-*`,
  `image_tag`. Cron schedules are UTC (`0 19 * * *` = 03:00 台灣時間).
- DEV／TEST scale to zero at night: errors around those hours are not bugs.
- Kubernetes events: `source:kubernetes kube_namespace:gama-accounts-prod`, excluding `kube_cronjob:*`
  (risk-mark-job runs every minute). Look for ScalingReplicaSet, cluster-autoscaler ScaleDown, Unhealthy,
  KEDAScalersStarted.

## Log attributes
- gRPC: `@method` (full method), `@error.code`, `@error`, `@trace_id`.
- Gateway access log (`service:gama-api-gateway "access log"`): `@status` (bigint), `@url`,
  `@response_time` (ms; ~10000 = gateway timeout), `@headers` (`X-Client-Id`, `X-Client-Path-Name`),
  `@request.*`, `@response.errorCode`, `@app_code`.
- Domain: `@client`, `@client_name`, `@cdp_account`, `@sendgrid_status`, `@raw_res`, `@http_status`,
  `@sender_domain`, `@sender_source`, `@hash_key_fingerprint`, `@hash_key_is_default`, `@table`, `@backfill`.

## Log messages worth searching
`"access log"`, `"gRPC request failed"`, `"email published"`, `"CDPWorker processCDP success"`／`failed`,
`"rehash_user_hash page done"`, `"hash key fingerprint"`, `"Processing <table> day"`, `"uploaded part"`,
`"Purge expired tokens completed"`, `"ppid not found for client"`. Noise: `"verify info token failed"`,
`"traces export"`.

## Metrics
gama-auth's own metrics and their Datadog names (`_total` → `.count`, namespace `gama_auth`): see
`docs/metrics.md` in the gama-auth repo. Infrastructure: `kubernetes.memory.usage`／`.limits`,
`kubernetes.containers.restarts`, `kubernetes_state.deployment.replicas_desired`／`_available`,
`kubernetes_state.job.*`, `gcp.pubsub.subscription.{oldest_unacked_message_age,num_undelivered_messages,dead_letter_message_count}`,
`postgresql.{dead_rows,live_rows,last_vacuum_age,queries.*}`.

## Monitors
`search_datadog_monitors` with `status:(alert OR warn OR "no data") (gama OR auth OR cdp OR pubsub)`.
Alert events: `source:alert team:gamapass-rd`.
