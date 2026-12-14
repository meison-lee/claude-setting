# claude-dotfiles

Personal Claude Code configuration, synced across machines.

> **Use the `live` branch.** `main` is frozen at 2026-12-14: gama-be's protect-default-branch hook blocks commits
> on a repo's default branch, so all work goes to `live` (GitHub's default stays `main` on purpose — making `live`
> the default would make the hook block it too).

## What's here

| Path | Purpose |
|---|---|
| `CLAUDE.md` | Global personal instructions loaded in every session: MR/Jira skills to run, and the cross-repo working rules (git/MR, Google Chat, data safety, docs and naming) |
| `settings.json` | Model and per-model effort, enabled plugins, hooks (tab titles, proto auto-format, done-notification, settings re-link), statusline wiring |
| `statusline-command.sh` | Custom statusline: dir, branch, model, ctx %, session cost, 5h/7d usage (health-colored) |
| `tab-title.sh` | Terminal tab title hook: state emoji + repo + task/`/rename` name |
| `hooks/relink-settings.sh` | SessionStart hook: if Claude Code replaced the `settings.json` link with a real file, copies it back here and re-links it (see below) |
| `skills/` | Personal skills (`/jira`, `/review-brief`, `/quiz-me`, `/respond-to-review`, `/gchat-bridge`, …) |
| `install.sh` | Symlinks `settings.json`, `CLAUDE.md`, the two scripts and `skills/` into `~/.claude/` (re-runnable) |
| `.gitignore` | Keeps out Python caches and the Claude app's synced built-in skills |

## New machine setup

```sh
git clone -b live git@github.com:<me>/claude-setting.git ~/claude-dotfiles   # must live at ~/claude-dotfiles
# a machine that cloned before 2026-12-14: cd ~/claude-dotfiles && git fetch && git checkout live
~/claude-dotfiles/install.sh
```

Then inside Claude Code, install plugins (per-machine; `settings.json` only records which are enabled):

- `/plugin` → from `claude-plugins-official`: **superpowers**, **gopls-lsp**, **postman**
- gopls-lsp needs `gopls` on PATH: `go install golang.org/x/tools/gopls@latest`
- Datadog comes from the claude.ai Datadog connector (account level), not a plugin
- **gama-be** (team plugin): `/plugin marketplace add https://gitlab.gamania.com/gama-pass/backend/claude-plugins.git`,
  then install `gama-be`. Opening a gama-* repo also offers it, through that repo's `.claude/settings.json`.

## Updating settings

Files in `~/.claude/` are symlinks into this repo, so an edit normally lands here directly.
After changing settings or skills, review and commit (push when ready):

```sh
cd ~/claude-dotfiles && git diff && git add -A && git commit -m "update settings" && git push
```

On other machines: `git pull`.

**The `settings.json` link breaks by itself.** When Claude Code saves settings (`/config`, `/model`, installing a
plugin), it can write a new file over the link instead of through it. Changes then stay in `~/.claude/settings.json`
and never reach this repo; this went unnoticed for two months once (fixed 2026-12-13).
`hooks/relink-settings.sh` runs at every SessionStart: when the link is intact it does nothing; when it is not, it
copies the current file here (backup at `~/.claude/settings.json.relink-backup`), restores the link and shows a
one-line notice. It never commits — check `git diff` and commit yourself. `install.sh` still works for a manual fix,
but it backs up and links rather than copying the newer file back, so prefer the hook's behaviour.

## Never put in this repo

Session transcripts (`projects/`), prompt history (`history.jsonl`), `settings.local.json`,
credentials, `tmp/`, caches. `skills/synced/` and `skills/.trash/` belong to the Claude app (its built-in skills
sync into `~/.claude/skills/`, which is this repo's `skills/`): they are gitignored, not deleted. Keep the repo
**private** regardless.
