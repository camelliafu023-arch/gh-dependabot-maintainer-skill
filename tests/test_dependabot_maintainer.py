import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def load_module(name: str, relative: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class DependabotMaintainerTests(unittest.TestCase):
    def test_pr_inspector_classifies_core_queue_states(self):
        mod = load_module("inspect_dependabot_prs", "gh-dependabot-maintainer/scripts/inspect_dependabot_prs.py")
        prs = [
            {
                "number": 1,
                "title": "Bump left-pad from 1.2.3 to 1.2.4",
                "author": {"login": "dependabot[bot]"},
                "headRefName": "dependabot/npm/left-pad-1.2.4",
                "labels": [{"name": "dependencies"}],
                "files": [{"path": "package-lock.json"}],
                "statusCheckRollup": [{"conclusion": "SUCCESS"}],
            },
            {
                "number": 2,
                "title": "Bump django from 4.2.1 to 5.0.0",
                "author": {"login": "dependabot[bot]"},
                "headRefName": "dependabot/pip/django-5.0.0",
                "files": [{"path": "requirements.txt"}],
                "statusCheckRollup": [{"conclusion": "SUCCESS"}],
            },
            {
                "number": 3,
                "title": "Bump eslint from 8.1.0 to 8.2.0",
                "author": {"login": "dependabot[bot]"},
                "headRefName": "dependabot/npm/eslint-8.2.0",
                "files": [{"path": "package-lock.json"}],
                "statusCheckRollup": [{"conclusion": "FAILURE"}],
            },
        ]
        items = [mod.classify(pr) for pr in prs]
        by_number = {item["number"]: item for item in items}
        self.assertEqual(by_number[1]["action"], "ready-to-merge-review")
        self.assertEqual(by_number[2]["action"], "human-review")
        self.assertEqual(by_number[3]["action"], "fix-ci-first")

    def test_pr_inspector_cli_reads_fixture_json(self):
        fixture = [
            {
                "number": 11,
                "title": "Bump actions/checkout from 4.1.0 to 4.1.1",
                "author": {"login": "dependabot[bot]"},
                "headRefName": "dependabot/github_actions/actions/checkout-4.1.1",
                "labels": ["dependencies"],
                "files": [{"path": ".github/workflows/test.yml"}],
                "statusCheckRollup": [{"conclusion": "SUCCESS"}],
            }
        ]
        with tempfile.TemporaryDirectory() as tmp:
            fixture_path = Path(tmp) / "prs.json"
            fixture_path.write_text(json.dumps(fixture), encoding="utf-8")
            proc = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "gh-dependabot-maintainer/scripts/inspect_dependabot_prs.py"),
                    "--fixture",
                    str(fixture_path),
                    "--format",
                    "json",
                ],
                text=True,
                capture_output=True,
                check=False,
            )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        payload = json.loads(proc.stdout)
        self.assertEqual(payload["pull_requests"][0]["ecosystem"], "github-actions")

    def test_config_inspector_reports_missing_config(self):
        mod = load_module("inspect_dependabot_config", "gh-dependabot-maintainer/scripts/inspect_dependabot_config.py")
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / "package.json").write_text("{}", encoding="utf-8")
            result = mod.inspect_config(repo)
        self.assertFalse(result["exists"])
        self.assertEqual(result["findings"][0]["code"], "missing-config")
        self.assertEqual(result["discovered_ecosystems"][0]["ecosystem"], "npm")

    def test_config_inspector_accepts_github_actions_config(self):
        mod = load_module("inspect_dependabot_config", "gh-dependabot-maintainer/scripts/inspect_dependabot_config.py")
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / ".github" / "workflows").mkdir(parents=True)
            (repo / ".github" / "workflows" / "test.yml").write_text("name: test\n", encoding="utf-8")
            (repo / ".github" / "dependabot.yml").write_text(
                "\n".join(
                    [
                        "version: 2",
                        "updates:",
                        "  - package-ecosystem: github-actions",
                        "    directory: /",
                        "    schedule:",
                        "      interval: weekly",
                    ]
                ),
                encoding="utf-8",
            )
            result = mod.inspect_config(repo)
        self.assertEqual(result["findings"], [])


if __name__ == "__main__":
    unittest.main()
