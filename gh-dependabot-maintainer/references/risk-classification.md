# Risk Classification

Use this reference when explaining whether a Dependabot PR is ready, blocked, or needs human review.

## Version Span

- `patch`: same major and minor, newer patch.
- `minor`: same major, newer minor.
- `major`: newer major.
- `unknown`: non-semver, digest, date-based, branch, tag, or unparsable version.

## Changed Files

- `lockfile-only`: all changed files are lockfiles such as `package-lock.json`, `yarn.lock`, `pnpm-lock.yaml`, `poetry.lock`, `Pipfile.lock`, `Gemfile.lock`, `Cargo.lock`, `go.sum`, or Gradle lockfiles.
- `manifest`: package manifests changed, such as `package.json`, `pyproject.toml`, `requirements.txt`, `go.mod`, or `pom.xml`.
- `workflow`: GitHub Actions workflow files changed.
- `mixed`: source, config, generated files, or multiple ecosystem areas changed.

## CI State

- `passing`: all known required checks succeeded, skipped, or are neutral.
- `failing`: any known check failed, timed out, was cancelled, or requires action.
- `pending`: at least one known check is queued or in progress, with no failing checks.
- `unknown`: no check data was available.

## Risk Levels

- `low`: patch or minor, lockfile-only or narrow dev dependency change, passing CI, no review blockers, no breaking release-note signal.
- `medium`: security update with passing CI, manifest update, minor runtime dependency, pending/unknown checks, or a grouped PR within one ownership area.
- `high`: major update, failing CI, risky runtime/security/database/auth/migration dependency, broad mixed change, or breaking/deprecated release-note signal.

## Recommended Actions

- `ready-to-merge-review`: low risk and passing checks; ask for final human approval before merge unless the user has explicitly authorized automation.
- `wait-for-checks`: checks are pending or absent; rerun or inspect checks before code changes.
- `fix-ci-first`: at least one check failed; use `gh-fix-ci`.
- `human-review`: high-risk update, broad change, or release-note concern.
- `review-comments`: unresolved review threads or requested changes exist; use `gh-address-comments`.
- `security-priority`: security update; prioritize, but still respect CI and risk classification.
