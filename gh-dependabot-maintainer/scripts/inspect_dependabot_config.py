#!/usr/bin/env python3
"""Inspect Dependabot configuration and repository package ecosystems.

This is a lightweight stdlib-only checker. It intentionally validates the
configuration text conservatively instead of implementing a full YAML parser.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any


ECOSYSTEM_MARKERS = {
    "npm": ("package.json", "package-lock.json", "yarn.lock", "pnpm-lock.yaml"),
    "pip": ("requirements.txt", "requirements-dev.txt", "pyproject.toml", "poetry.lock", "Pipfile.lock"),
    "github-actions": (".github/workflows/*.yml", ".github/workflows/*.yaml"),
    "gomod": ("go.mod", "go.sum"),
    "maven": ("pom.xml",),
    "gradle": ("build.gradle", "build.gradle.kts", "gradle.lockfile"),
    "bundler": ("Gemfile", "Gemfile.lock"),
    "cargo": ("Cargo.toml", "Cargo.lock"),
    "docker": ("Dockerfile", "docker-compose.yml", "compose.yaml"),
}

RECOMMENDED_INTERVALS = {"daily", "weekly", "monthly"}


def discover_ecosystems(repo: Path) -> list[dict[str, str]]:
    findings: list[dict[str, str]] = []
    for ecosystem, markers in ECOSYSTEM_MARKERS.items():
        for marker in markers:
            matches = sorted(repo.glob(marker) if "*" in marker else repo.rglob(marker))
            for path in matches:
                if ".git" in path.parts:
                    continue
                directory = str(path.parent.relative_to(repo)).replace("\\", "/")
                if ecosystem == "github-actions":
                    directory = "."
                findings.append({"ecosystem": ecosystem, "directory": "/" if directory == "." else f"/{directory}", "marker": str(path.relative_to(repo)).replace("\\", "/")})
    return dedupe_findings(findings)


def dedupe_findings(findings: list[dict[str, str]]) -> list[dict[str, str]]:
    seen: set[tuple[str, str]] = set()
    result = []
    priority = {ecosystem: index for index, ecosystem in enumerate(ECOSYSTEM_MARKERS)}
    for item in sorted(findings, key=lambda value: (priority.get(value["ecosystem"], 999), value["directory"], value["marker"])):
        key = (item["ecosystem"], item["directory"])
        if key not in seen:
            seen.add(key)
            result.append(item)
    return result


def read_config(repo: Path, explicit_path: str | None = None) -> tuple[Path, str | None]:
    path = Path(explicit_path) if explicit_path else repo / ".github" / "dependabot.yml"
    if not path.is_absolute():
        path = repo / path
    if not path.exists():
        return path, None
    return path, path.read_text(encoding="utf-8")


def parse_updates(config_text: str) -> list[dict[str, Any]]:
    updates: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    in_groups = False
    group_indent: int | None = None
    for raw_line in config_text.splitlines():
        stripped = raw_line.split("#", 1)[0].rstrip()
        if not stripped:
            continue
        indent = len(raw_line) - len(raw_line.lstrip(" "))
        if re.match(r"\s*-\s+package-ecosystem\s*:", stripped):
            if current:
                updates.append(current)
            current = {"groups": []}
            in_groups = False
            group_indent = None
            value = stripped.split(":", 1)[1].strip().strip("'\"")
            current["package-ecosystem"] = value
            continue
        if current is None:
            continue
        match = re.match(r"\s*(package-ecosystem|directory|target-branch|open-pull-requests-limit)\s*:\s*(.+)$", stripped)
        if match:
            current[match.group(1)] = match.group(2).strip().strip("'\"")
            continue
        interval_match = re.match(r"\s*interval\s*:\s*(.+)$", stripped)
        if interval_match:
            current["interval"] = interval_match.group(1).strip().strip("'\"")
            continue
        if re.match(r"\s*groups\s*:\s*$", stripped):
            in_groups = True
            group_indent = indent
            continue
        if in_groups and group_indent is not None:
            if indent <= group_indent:
                in_groups = False
                group_indent = None
            else:
                group_match = re.match(r"\s*([A-Za-z0-9_.-]+)\s*:\s*$", stripped)
                if group_match:
                    current["groups"].append(group_match.group(1))
    if current:
        updates.append(current)
    return updates


def inspect_config(repo: Path, config_path: str | None = None) -> dict[str, Any]:
    path, text = read_config(repo, config_path)
    discovered = discover_ecosystems(repo)
    findings: list[dict[str, str]] = []
    if text is None:
        return {
            "config_path": str(path),
            "exists": False,
            "updates": [],
            "discovered_ecosystems": discovered,
            "findings": [
                {
                    "severity": "warning",
                    "code": "missing-config",
                    "message": "No .github/dependabot.yml file was found.",
                    "recommendation": "Create dependabot.yml entries for discovered package ecosystems.",
                }
            ],
        }

    updates = parse_updates(text)
    if not re.search(r"(?m)^\s*version\s*:\s*2\s*$", text):
        findings.append({"severity": "error", "code": "missing-version-2", "message": "Dependabot config should declare version: 2.", "recommendation": "Add `version: 2` at the top of the file."})
    if not updates:
        findings.append({"severity": "error", "code": "missing-updates", "message": "No updates entries were detected.", "recommendation": "Add an updates list with package-ecosystem, directory, and schedule."})

    configured_pairs = {(item.get("package-ecosystem", ""), item.get("directory", "")) for item in updates}
    for item in updates:
        ecosystem = item.get("package-ecosystem", "")
        directory = item.get("directory", "")
        interval = item.get("interval", "")
        if not ecosystem:
            findings.append({"severity": "error", "code": "missing-ecosystem", "message": "An update entry is missing package-ecosystem.", "recommendation": "Set package-ecosystem to the package manager this entry covers."})
        if not directory:
            findings.append({"severity": "error", "code": "missing-directory", "message": f"The {ecosystem or 'unknown'} update entry is missing directory.", "recommendation": "Set directory to the package manifest root, usually `/`."})
        if interval not in RECOMMENDED_INTERVALS:
            findings.append({"severity": "warning", "code": "missing-or-unusual-interval", "message": f"The {ecosystem or 'unknown'} {directory or ''} entry has no recognized schedule interval.", "recommendation": "Use daily, weekly, or monthly unless the repo has a deliberate custom policy."})
        if ecosystem in {"npm", "pip", "gomod", "maven", "gradle", "bundler", "cargo"} and not item.get("groups"):
            findings.append({"severity": "info", "code": "no-groups", "message": f"The {ecosystem} {directory or ''} entry has no groups.", "recommendation": "Consider grouping low-risk patch/minor development dependency updates while keeping major/runtime updates separate."})

    for discovered_item in discovered:
        key = (discovered_item["ecosystem"], discovered_item["directory"])
        if key not in configured_pairs:
            findings.append({
                "severity": "warning",
                "code": "ecosystem-not-configured",
                "message": f"Discovered {discovered_item['ecosystem']} at {discovered_item['directory']} from {discovered_item['marker']}, but no matching update entry was detected.",
                "recommendation": "Add an update entry if this ecosystem should receive Dependabot updates.",
            })

    return {
        "config_path": str(path),
        "exists": True,
        "updates": updates,
        "discovered_ecosystems": discovered,
        "findings": findings,
    }


def render_markdown(result: dict[str, Any]) -> str:
    lines = ["# Dependabot Config Inspection", ""]
    lines.append(f"- Config: {str(result['config_path']).replace(chr(92), '/')}")
    lines.append(f"- Exists: {'yes' if result['exists'] else 'no'}")
    lines.append(f"- Update entries: {len(result['updates'])}")
    lines.append(f"- Discovered ecosystems: {len(result['discovered_ecosystems'])}")
    lines.append("")
    if result["updates"]:
        lines.append("## Configured Updates")
        lines.append("")
        lines.append("| Ecosystem | Directory | Interval | Groups |")
        lines.append("| --- | --- | --- | --- |")
        for update in result["updates"]:
            groups = ", ".join(update.get("groups") or []) or "-"
            lines.append(f"| {update.get('package-ecosystem', '-')} | {update.get('directory', '-')} | {update.get('interval', '-')} | {groups} |")
        lines.append("")
    if result["discovered_ecosystems"]:
        lines.append("## Discovered Ecosystems")
        lines.append("")
        lines.append("| Ecosystem | Directory | Marker |")
        lines.append("| --- | --- | --- |")
        for item in result["discovered_ecosystems"]:
            lines.append(f"| {item['ecosystem']} | {item['directory']} | {item['marker']} |")
        lines.append("")
    lines.append("## Findings")
    lines.append("")
    lines.append("| Severity | Code | Finding | Recommendation |")
    lines.append("| --- | --- | --- | --- |")
    for finding in result["findings"]:
        lines.append(f"| {finding['severity']} | {finding['code']} | {finding['message']} | {finding['recommendation']} |")
    if not result["findings"]:
        lines.append("| ok | no-findings | No obvious Dependabot configuration issues detected. | Keep monitoring PR volume and CI signal. |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=".", help="Repository path.")
    parser.add_argument("--config", help="Dependabot config path. Defaults to .github/dependabot.yml.")
    parser.add_argument("--format", choices=["markdown", "json"], default="markdown")
    args = parser.parse_args(argv)

    try:
        result = inspect_config(Path(args.repo), args.config)
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if args.format == "json":
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(render_markdown(result), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
