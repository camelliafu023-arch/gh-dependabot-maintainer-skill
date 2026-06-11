---
name: gh-dependabot-maintainer
description: "Use when a GitHub repository needs Dependabot maintenance: creating or optimizing .github/dependabot.yml, triaging Dependabot pull requests, classifying dependency update risk, diagnosing CI failures caused by dependency updates, handling review feedback on dependency PRs, or deciding whether Dependabot PRs can safely merge."
---

# GitHub Dependabot Maintainer

## Overview

Use this skill to manage Dependabot work as a safe review pipeline. It connects Dependabot configuration, dependency PR triage, CI investigation, review feedback, and merge readiness without approving, merging, or closing alerts unless the user explicitly asks for that write action.

## Workflow

1. **Resolve repo and scope**
   - If the user gives a repo, PR, branch, or URL, use it.
   - If the request is about the current checkout, inspect local git context first.
   - Use the GitHub plugin for repository, PR, issue, and patch context when available; use `gh` for current-branch discovery and check status gaps.

2. **Inspect Dependabot configuration**
   - Read `.github/dependabot.yml` when the task involves setup, grouping, cadence, ecosystems, or noisy PR volume.
   - Prefer `scripts/inspect_dependabot_config.py --repo <path> --format markdown` to detect missing config, uncovered ecosystems, missing schedules, and grouping opportunities.
   - Load `references/dependabot-policy.md` for grouping, monorepo, multi-ecosystem, security update, and auto-triage guidance.
   - Preserve existing schedules, target branches, registries, reviewers, assignees, labels, and ignore rules unless the requested optimization needs a change.

3. **Build the Dependabot PR queue**
   - Prefer `scripts/inspect_dependabot_prs.py --repo <path> --format markdown` for a first pass.
   - Use `--fixture <json>` only for offline analysis or tests.
   - For each PR, report package, ecosystem, version span, security signal, changed files, CI state, risk, and recommended next action.

4. **Classify risk and action**
   - Load `references/risk-classification.md` when deciding merge readiness or explaining why a PR is blocked.
   - Treat patch or minor lockfile-only PRs with passing checks and no unresolved review as the safest automatic-advance candidates.
   - Treat major updates, framework/runtime packages, auth/security/database/migration packages, failing checks, and breaking/deprecated release-note signals as human-review candidates.
   - Treat security updates as high priority even when their implementation risk is low.

5. **Route specialist work**
   - If GitHub Actions checks fail, switch to the GitHub plugin `gh-fix-ci` workflow and inspect logs before proposing code changes.
   - If unresolved review threads or requested changes matter, switch to `gh-address-comments`.
   - If the user asks to commit, push, or open a PR for maintenance fixes, switch to `yeet`.

6. **Report merge readiness**
   - Default to analysis and recommendations only.
   - Do not merge, approve, auto-resolve threads, close alerts, or change Dependabot settings without explicit user approval.
   - When the user asks to process all Dependabot PRs, group them into `ready`, `needs-ci-fix`, `needs-human-review`, and `blocked/unknown`; only provide executable next steps for low-risk ready PRs.

## Output Format

Return a compact status report:

- **Queue summary**: counts by ready, CI failing, human review, blocked/unknown.
- **PR table**: PR, package, ecosystem, version span, security, CI, risk, action.
- **Config findings**: only include when `.github/dependabot.yml` was inspected.
- **Next steps**: specialist workflows to invoke, checks to rerun, or human decisions needed.

## Safety Rules

- Do not run Dependabot updates manually against production systems.
- Do not hide major updates inside broad grouped PRs unless the repo already uses that policy.
- Do not treat a passing lockfile update as safe when changed package release notes mention breaking, deprecated, migration, auth, permissions, or data changes.
- Do not imply security alerts are remediated until the relevant Dependabot PR is merged and GitHub confirms the alert state.

## Scripts

- `scripts/inspect_dependabot_prs.py`: list and classify Dependabot PRs from `gh` output or a fixture JSON file.
- `scripts/inspect_dependabot_config.py`: inspect `.github/dependabot.yml` and discovered package ecosystems without requiring non-stdlib YAML dependencies.

## References

- Read `references/dependabot-policy.md` for configuration and grouping decisions.
- Read `references/risk-classification.md` for merge-readiness and risk scoring details.
