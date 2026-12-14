# Personal instructions

- Before opening or updating an MR, or writing or updating a Jira ticket description, load the `review-brief` skill
  and follow it: the ticket gets an ASCII 流程圖, the MR description gets
  Summary／Merge Danger／上線順序／Test／Ticket (no review checklist).
  This includes MRs opened through `gama-be:create-mr` (or a repo's own `/mr`) and tickets written through the `jira` skill.
- Before opening an MR (including through `gama-be:create-mr` or a repo's own `/mr`, in any repo), load the `quiz-me` skill and wait until I have answered
  its three questions before linting, pushing or creating the MR. Skip it only when I say so, for a docs-only or
  hotfix branch, or for a deploy-repo manifest MR (gama-*-deploy Helm templates／env values; 2026-11-02).
- Once a Bug ticket's fix MR is open, fill its Root Cause and Solution through the `jira`
  skill's "Closing out a Bug" section: written for QA, and the reporter's description stays as it is.
- The Gama Pass Admin token for **DEV** is the env var `GAMA_DEV_ADMIN_TOKEN`, exported from `~/.zshrc`. Use it as
  `$GAMA_DEV_ADMIN_TOKEN`; never print its value or paste it into chat, commits, MR/Jira text or memory. If a shell
  can't see it, `source ~/.zshrc`. There is no stored stg/prod admin token — ask instead of guessing.

## Working rules for every repo

### Git and MRs
- Commit locally at natural checkpoints, then ask before every `git push` and before opening or updating an MR.
  Approving a change is not approval to push it. Exception: ~/claude-dotfiles (private) — commit and push it
  directly, then report the SHA and what changed.
- Never `git stash`. To tell whether a failure predates the change, use `git log`／blame or run that one test.
  Verify the commit, not the working tree: stage explicitly (regenerated mocks included) and, before pushing,
  build and test the commit in a throwaway worktree.
- Before claiming anything about a remote branch, MR or `main`, or before a rebase, run `git fetch --prune` in every
  repo involved (submodules too) and quote the SHA. Branch from freshly fetched `origin/main`; rebase again right
  before push if `git log HEAD..origin/main` is not empty.
- One ticket with MRs in several repos: leave auto-merge off on all of them unless the current message asks.
- Commit messages, MRs and specs reference dev tickets only, never PM Stories (e.g. GAMAPASS-3792, 3541):
  release tooling scans commit messages for ticket keys.
- No revert／rollback section anywhere (MR description, spec, review-brief) — don't mention the topic at all.
- ~/claude-dotfiles works on its `live` branch (`main` is frozen): gama-be's protect-default-branch hook blocks
  commit／push on a repo's default branch. Never push dotfiles to `main` or make `live` the GitHub default.

### Google Chat notifications
- Notify by default: announce new MRs and pushes, tell the author when a review is posted, tag the reviewer when
  replying to a review. Skip only when the developer says not to notify (for that request).
- Send only through the gama-be notifier; never hand-build a webhook payload. Webhook posts cannot be edited or
  recalled: check the target MR before sending and never resend on a slow run.

### Go code navigation (LSP)
- In Go repos, reach for the `LSP` tool (gopls) before grep when the question is about code structure:
  find a symbol by name → `workspaceSymbol`; who calls X／what X calls → `incomingCalls`／`outgoingCalls`;
  implementations of an interface → `goToImplementation` (ignore `generate/mock/`); references, type or doc →
  `findReferences`／`hover`; a file's outline → `documentSymbol`.
- Renames: `gopls rename -w <file>:<line>:<col> <NewName>`, then build. Vulnerabilities: `govulncheck ./...`.
- grep stays right for strings, log messages, SQL, config keys and non-Go files.
- `LSP` is a deferred tool: load it with ToolSearch (`select:LSP`) first.

### Data safety
- Never query STG or PROD data, read-only included; DEV and TEST are fine. For STG/PROD questions, reason from code
  and deploy history and hand the user a query. Only an explicit per-request ask unlocks STG (SELECT only,
  `default_transaction_read_only=on`, IDs／booleans, no PII). PROD is always hand-over only.

### Docs, comments, reviews and naming
- Code comments describe current behavior only: no "no longer"／「已移除」／change history or rule-change tickets.
  Migration SQL may say what it replaces.
- Commit both `docs/superpowers/specs/` and `docs/superpowers/plans/` (team agreement, 2026-12-14; where plans
  should live is still being decided). Specs record design changes only, not pre-MR internal review findings or
  reviewer names.
- Post review findings on the MR(s), never as a Jira comment; the format is the review skill's.
- API JSON field names follow the FE spec; existing fields keep their names even when inconsistent. Answer naming
  review comments with the contract reason, don't rename.
- Terminology: coMarketing = 共同行銷 (not 聯合行銷).

<!-- postman-cli:installation:start -->
Postman CLI is installed on this device, and can be used for API Engineering work.
<!-- postman-cli:installation:end -->
