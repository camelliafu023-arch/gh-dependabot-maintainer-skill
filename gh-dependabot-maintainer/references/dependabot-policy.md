# Dependabot Policy

Use this reference when creating or optimizing `.github/dependabot.yml`.

## Configuration Priorities

1. Keep security updates fast and visible.
2. Reduce version-update noise with small, explainable groups.
3. Keep risky ecosystems or runtime frameworks separate from bulk update groups.
4. Preserve repository-owned conventions for labels, reviewers, assignees, target branches, registries, and ignore rules.

## Ecosystem Discovery

Map repository files to package ecosystems before editing configuration:

- npm: `package.json`, `package-lock.json`, `yarn.lock`, `pnpm-lock.yaml`
- pip: `requirements*.txt`, `pyproject.toml`, `poetry.lock`, `Pipfile.lock`
- GitHub Actions: `.github/workflows/*.yml`, `.github/workflows/*.yaml`
- Go modules: `go.mod`, `go.sum`
- Maven or Gradle: `pom.xml`, `build.gradle`, `build.gradle.kts`, `gradle.lockfile`
- Ruby: `Gemfile`, `Gemfile.lock`
- Rust: `Cargo.toml`, `Cargo.lock`
- Docker: `Dockerfile`, `docker-compose.yml`, `compose.yaml`

## Grouping Guidance

- Group patch and minor development dependencies when CI is reliable.
- Keep major updates out of broad groups.
- Keep runtime frameworks, database clients, authentication libraries, security libraries, and migration tooling separate.
- In monorepos, group by ownership or package directory when teams can review independently.
- For GitHub Actions, group low-risk action patch/minor updates, but inspect major action updates for permission or runtime changes.

## Security Updates

- Prefer labels such as `dependencies` and `security` so security PRs are easy to filter.
- Do not delay security updates behind broad version-update groups.
- When a security update fails CI, diagnose and fix it before suggesting dismissal or ignore rules.
- Do not close or dismiss alerts unless the user explicitly asks and the repository policy permits it.

## Auto-Triage Rules

Good automatic-advance candidates:

- patch or minor update
- lockfile-only or test/dev dependency update
- passing checks
- no unresolved review threads
- no release-note signal for breaking, deprecated, migration, auth, permissions, or data behavior

Require human review:

- major update
- production runtime framework
- auth, crypto, security, database, ORM, migration, queue, payment, or cloud SDK dependency
- failing checks
- broad grouped PR that spans multiple ownership areas
- generated lockfile changes that remove or downgrade unrelated dependencies
