# GitHub Dependabot Maintainer Skill

[![tests](https://github.com/camelliafu023-arch/gh-dependabot-maintainer-skill/actions/workflows/test.yml/badge.svg)](https://github.com/camelliafu023-arch/gh-dependabot-maintainer-skill/actions/workflows/test.yml)
![python-stdlib-only](https://img.shields.io/badge/python-stdlib%20only-3776AB)
![codex-skill](https://img.shields.io/badge/Codex-skill-111827)
![license](https://img.shields.io/badge/license-MIT-green)

Dependabot maintenance workflow for agentic GitHub repository work.

This Codex/agent skill helps maintainers configure Dependabot, triage dependency update pull requests, classify update risk, route CI failures to GitHub Actions log investigation, and decide which Dependabot PRs can safely move forward.

```bash
python gh-dependabot-maintainer/scripts/inspect_dependabot_config.py --repo . --format markdown
python gh-dependabot-maintainer/scripts/inspect_dependabot_prs.py --repo . --format markdown
```

## Who It Is For

Use this when a repository has Dependabot PRs or needs Dependabot setup and you want Codex or another coding agent to:

- optimize `.github/dependabot.yml`
- find uncovered package ecosystems
- summarize open Dependabot PRs
- classify patch, minor, major, security, lockfile-only, and risky runtime updates
- identify CI-failing dependency PRs that should route into a CI-fix workflow
- recommend merge readiness without approving or merging automatically

## Why This Exists

Dependabot creates useful but noisy work. Existing GitHub workflows usually treat configuration, PR triage, CI debugging, review feedback, and merge decisions as separate tasks.

This skill packages that work into one safe maintainer loop: inspect config, build the PR queue, classify risk, route specialist follow-up, and report what can move forward.

## Quick Start

Inspect Dependabot configuration:

```bash
python gh-dependabot-maintainer/scripts/inspect_dependabot_config.py --repo . --format markdown
```

Inspect open Dependabot PRs:

```bash
python gh-dependabot-maintainer/scripts/inspect_dependabot_prs.py --repo . --format markdown
```

The PR inspector requires GitHub CLI authentication for live repository reads:

```bash
gh auth login
```

Offline fixture mode is available for tests and examples:

```bash
python gh-dependabot-maintainer/scripts/inspect_dependabot_prs.py --fixture tests/fixtures/dependabot_prs.json --format markdown
```

## Install As A Codex Skill

Copy `gh-dependabot-maintainer/` into your Codex skills directory, or install this repository as a skill if your Codex setup supports GitHub skill installation.

Invoke it with prompts like:

```text
Use $gh-dependabot-maintainer to inspect this repo's Dependabot configuration and PR queue.
```

```text
Use $gh-dependabot-maintainer to decide which Dependabot PRs are ready, blocked by CI, or need human review.
```

## Repository Layout

```text
gh-dependabot-maintainer/
  SKILL.md
  agents/openai.yaml
  references/
    dependabot-policy.md
    risk-classification.md
  scripts/
    inspect_dependabot_config.py
    inspect_dependabot_prs.py
tests/
  test_dependabot_maintainer.py
.github/workflows/test.yml
```

## GitHub Topics

Recommended repository topics:

```text
codex-skill agent-skill dependabot github-actions dependency-management security ci
```

## Safety

- The skill defaults to analysis and recommendations only.
- It does not merge, approve, resolve review threads, dismiss alerts, or edit GitHub settings unless the user explicitly asks for that write action.
- Security updates are prioritized, but still respect CI and human review boundaries.
