#!/usr/bin/env python3
"""Inspect and classify Dependabot pull requests.

The script can call `gh` in a repository or read fixture JSON with the same
general shape as `gh pr list --json ...`.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any


LOCKFILES = {
    "package-lock.json",
    "npm-shrinkwrap.json",
    "yarn.lock",
    "pnpm-lock.yaml",
    "poetry.lock",
    "pdm.lock",
    "Pipfile.lock",
    "Gemfile.lock",
    "Cargo.lock",
    "go.sum",
    "gradle.lockfile",
}

RISKY_NAME_PARTS = {
    "auth",
    "crypto",
    "django",
    "express",
    "jwt",
    "next",
    "oauth",
    "passport",
    "prisma",
    "rails",
    "react",
    "sequelize",
    "spring",
    "sql",
    "stripe",
}

BREAKING_WORDS = ("breaking", "deprecated", "deprecation", "migration", "permission", "auth", "schema")


def run_gh(repo: Path) -> list[dict[str, Any]]:
    fields = [
        "number",
        "title",
        "body",
        "author",
        "labels",
        "headRefName",
        "changedFiles",
        "files",
        "reviewDecision",
        "statusCheckRollup",
        "mergeStateStatus",
        "url",
    ]
    cmd = [
        "gh",
        "pr",
        "list",
        "--state",
        "open",
        "--author",
        "app/dependabot",
        "--limit",
        "100",
        "--json",
        ",".join(fields),
    ]
    proc = subprocess.run(cmd, cwd=repo, text=True, capture_output=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or proc.stdout.strip() or "gh pr list failed")
    data = json.loads(proc.stdout or "[]")
    if not isinstance(data, list):
        raise ValueError("gh returned a non-list JSON payload")
    return data


def load_prs(args: argparse.Namespace) -> list[dict[str, Any]]:
    if args.fixture:
        data = json.loads(Path(args.fixture).read_text(encoding="utf-8"))
        if isinstance(data, dict):
            data = data.get("pull_requests", data.get("prs", []))
        if not isinstance(data, list):
            raise ValueError("fixture must be a list or an object with pull_requests/prs")
        return data
    return run_gh(Path(args.repo))


def labels(pr: dict[str, Any]) -> list[str]:
    values = pr.get("labels") or []
    result = []
    for item in values:
        if isinstance(item, str):
            result.append(item)
        elif isinstance(item, dict) and item.get("name"):
            result.append(str(item["name"]))
    return result


def author_login(pr: dict[str, Any]) -> str:
    author = pr.get("author") or {}
    if isinstance(author, dict):
        return str(author.get("login") or author.get("name") or "")
    return str(author)


def is_dependabot(pr: dict[str, Any]) -> bool:
    login = author_login(pr).lower()
    head = str(pr.get("headRefName") or "").lower()
    return "dependabot" in login or head.startswith("dependabot/")


def changed_files(pr: dict[str, Any]) -> list[str]:
    files = pr.get("files") or pr.get("changed_files") or []
    result: list[str] = []
    if isinstance(files, int):
        return result
    for item in files:
        if isinstance(item, str):
            result.append(item)
        elif isinstance(item, dict):
            path = item.get("path") or item.get("filename") or item.get("name")
            if path:
                result.append(str(path))
    return result


def infer_ecosystem(files: list[str], title: str = "") -> str:
    haystack = " ".join(files + [title]).lower()
    if ".github/workflows/" in haystack or "github_actions" in haystack:
        return "github-actions"
    if any(name in haystack for name in ("package.json", "package-lock.json", "yarn.lock", "pnpm-lock.yaml")):
        return "npm"
    if any(name in haystack for name in ("requirements", "pyproject.toml", "poetry.lock", "pipfile")):
        return "pip"
    if any(name in haystack for name in ("go.mod", "go.sum")):
        return "gomod"
    if any(name in haystack for name in ("pom.xml", "build.gradle", "gradle.lockfile")):
        return "maven-gradle"
    if any(name in haystack for name in ("gemfile", "gemspec")):
        return "bundler"
    if any(name in haystack for name in ("cargo.toml", "cargo.lock")):
        return "cargo"
    if "dockerfile" in haystack or "docker-compose" in haystack or "compose.yaml" in haystack:
        return "docker"
    return "unknown"


def parse_update(title: str, head: str = "") -> dict[str, str]:
    patterns = [
        r"bump\s+(?P<package>.+?)\s+from\s+(?P<old>[^\s]+)\s+to\s+(?P<new>[^\s]+)",
        r"update\s+(?P<package>.+?)\s+from\s+(?P<old>[^\s]+)\s+to\s+(?P<new>[^\s]+)",
        r"(?P<package>[A-Za-z0-9_.@:/+-]+)\s+(?P<old>\d+[^\s]*)\s*->\s*(?P<new>\d+[^\s]*)",
    ]
    for pattern in patterns:
        match = re.search(pattern, title, flags=re.IGNORECASE)
        if match:
            return {key: clean_value(value) for key, value in match.groupdict().items()}
    head_match = re.search(r"dependabot/[^/]+/(?:.+/)?(?P<package>[^/]+)-(?P<new>v?\d[^/]+)$", head)
    if head_match:
        return {"package": clean_value(head_match.group("package")), "old": "", "new": clean_value(head_match.group("new"))}
    return {"package": title.strip() or "unknown", "old": "", "new": ""}


def clean_value(value: str) -> str:
    return value.strip(" `,.;)")


def semver_parts(version: str) -> tuple[int, int, int] | None:
    match = re.search(r"v?(\d+)(?:\.(\d+))?(?:\.(\d+))?", version)
    if not match:
        return None
    major = int(match.group(1))
    minor = int(match.group(2) or 0)
    patch = int(match.group(3) or 0)
    return major, minor, patch


def version_span(old: str, new: str) -> str:
    old_parts = semver_parts(old)
    new_parts = semver_parts(new)
    if not old_parts or not new_parts:
        return "unknown"
    if new_parts[0] != old_parts[0]:
        return "major"
    if new_parts[1] != old_parts[1]:
        return "minor"
    if new_parts[2] != old_parts[2]:
        return "patch"
    return "same"


def security_signal(pr: dict[str, Any]) -> bool:
    text = " ".join([str(pr.get("title") or ""), str(pr.get("body") or ""), " ".join(labels(pr))]).lower()
    return any(word in text for word in ("security", "vulnerab", "cve-", "ghsa-", "advisory"))


def file_scope(files: list[str]) -> str:
    if not files:
        return "unknown"
    names = {Path(path).name for path in files}
    if all(name in LOCKFILES or name.endswith(".lock") for name in names):
        return "lockfile-only"
    joined = " ".join(files).lower()
    if any(name in joined for name in ("package.json", "pyproject.toml", "requirements", "go.mod", "pom.xml", "cargo.toml")):
        return "manifest"
    if ".github/workflows/" in joined:
        return "workflow"
    return "mixed"


def ci_state(pr: dict[str, Any]) -> str:
    checks = pr.get("statusCheckRollup") or pr.get("checks") or []
    if not checks:
        return "unknown"
    states = []
    for check in checks:
        if isinstance(check, str):
            states.append(check.upper())
        elif isinstance(check, dict):
            states.append(str(check.get("conclusion") or check.get("state") or check.get("status") or "").upper())
    if any(state in {"FAILURE", "FAILED", "ERROR", "TIMED_OUT", "CANCELLED", "ACTION_REQUIRED"} for state in states):
        return "failing"
    if any(state in {"", "EXPECTED", "PENDING", "QUEUED", "IN_PROGRESS", "REQUESTED", "WAITING"} for state in states):
        return "pending"
    return "passing"


def has_review_blocker(pr: dict[str, Any]) -> bool:
    decision = str(pr.get("reviewDecision") or "").upper()
    return decision in {"CHANGES_REQUESTED", "REVIEW_REQUIRED"}


def has_breaking_signal(pr: dict[str, Any]) -> bool:
    text = " ".join([str(pr.get("title") or ""), str(pr.get("body") or "")]).lower()
    return any(word in text for word in BREAKING_WORDS)


def is_risky_package(package: str) -> bool:
    lowered = package.lower()
    return any(part in lowered for part in RISKY_NAME_PARTS)


def classify(pr: dict[str, Any]) -> dict[str, Any]:
    files = changed_files(pr)
    title = str(pr.get("title") or "")
    update = parse_update(title, str(pr.get("headRefName") or ""))
    span = version_span(update.get("old", ""), update.get("new", ""))
    ecosystem = infer_ecosystem(files, title)
    scope = file_scope(files)
    ci = ci_state(pr)
    security = security_signal(pr)
    review_blocker = has_review_blocker(pr)
    breaking = has_breaking_signal(pr)
    risky_package = is_risky_package(update["package"])

    risk = "medium"
    action = "wait-for-checks"
    if ci == "failing":
        risk, action = "high", "fix-ci-first"
    elif review_blocker:
        risk, action = "medium", "review-comments"
    elif span == "major" or breaking or risky_package:
        risk, action = "high", "human-review"
    elif ci in {"pending", "unknown"}:
        risk, action = "medium", "wait-for-checks"
    elif span in {"patch", "minor", "same"} and scope == "lockfile-only":
        risk, action = "low", "ready-to-merge-review"
    elif security and ci == "passing":
        risk, action = "medium", "security-priority"
    elif ci == "passing":
        risk, action = "medium", "human-review"

    return {
        "number": pr.get("number"),
        "title": title,
        "url": pr.get("url", ""),
        "package": update["package"],
        "old": update.get("old", ""),
        "new": update.get("new", ""),
        "version_span": span,
        "ecosystem": ecosystem,
        "security": security,
        "changed_files": files,
        "file_scope": scope,
        "ci_state": ci,
        "risk": risk,
        "action": action,
    }


def summarize(items: list[dict[str, Any]]) -> dict[str, int]:
    summary = {"ready": 0, "needs_ci_fix": 0, "needs_human_review": 0, "blocked_unknown": 0}
    for item in items:
        if item["action"] == "ready-to-merge-review":
            summary["ready"] += 1
        elif item["action"] == "fix-ci-first":
            summary["needs_ci_fix"] += 1
        elif item["action"] in {"human-review", "security-priority", "review-comments"}:
            summary["needs_human_review"] += 1
        else:
            summary["blocked_unknown"] += 1
    return summary


def render_markdown(items: list[dict[str, Any]]) -> str:
    summary = summarize(items)
    lines = [
        "# Dependabot PR Queue",
        "",
        f"- Ready: {summary['ready']}",
        f"- Needs CI fix: {summary['needs_ci_fix']}",
        f"- Needs human review: {summary['needs_human_review']}",
        f"- Blocked/unknown: {summary['blocked_unknown']}",
        "",
        "| PR | Package | Ecosystem | Version | Security | CI | Risk | Action |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for item in items:
        number = f"#{item['number']}" if item.get("number") is not None else "-"
        version = f"{item.get('old') or '?'} -> {item.get('new') or '?'} ({item['version_span']})"
        security = "yes" if item["security"] else "no"
        lines.append(
            f"| {number} | {item['package']} | {item['ecosystem']} | {version} | "
            f"{security} | {item['ci_state']} | {item['risk']} | {item['action']} |"
        )
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=".", help="Repository path for gh commands.")
    parser.add_argument("--fixture", help="Read PR JSON from a file instead of calling gh.")
    parser.add_argument("--format", choices=["markdown", "json"], default="markdown")
    args = parser.parse_args(argv)

    try:
        prs = [pr for pr in load_prs(args) if is_dependabot(pr)]
        items = [classify(pr) for pr in prs]
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if args.format == "json":
        print(json.dumps({"summary": summarize(items), "pull_requests": items}, indent=2, sort_keys=True))
    else:
        print(render_markdown(items), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
