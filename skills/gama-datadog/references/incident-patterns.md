# Known incident shapes (gama-auth PROD)

1. **Login burst → CPU throttle** (P1 on 10/16, 10/29, 10/30, 11/10). Login traffic jumps 15–25× within a
   minute on weekday round hours; a few 1-core pods (often on one node) hit the limit and collapse with
   thousands of `context canceled` (gateway: DeadlineExceeded) while CloudSQL sits at 3–24% CPU. HPA
   scales after the peak. First check: login success per minute vs pod CPU throttling and replicas — before
   the DB.
2. **Nightly 00:00 台灣時間 CPU burst.** A batch bulk-calls `GetUserTermStatus` + `GetPasskeyUsedBefore`;
   per-pod CPU ~130% of request for ~13 min. Traffic-driven, not a deploy.
3. **504s that never reached gama-auth.** Search the gateway access log, not gama-auth logs; GCP LB logs
   are not in Datadog. Cause was the gateway's gRPC client (no keepalive, one HTTP/2 connection).
   Isolated 504s on email／CDP endpoints lined up with gama-auth "failed to publish" (Pub/Sub).
4. **Scale-in 504s.** Pods dropped in-flight requests on KEDA scale-in; SRE added preStop／drain／PDB and
   a +2 pods/min cap (SRE-4462, 2026-10-05). Check Kubernetes events for ScaleDown at the 504 times.
5. **Capacity reference.** After the CPU optimisation (PROD 2026-11-12 10:40) ≈10k req/min per pod before
   degradation; top RPC CheckIsAuthorizedDomain (32%, Redis, p95 1 ms).
