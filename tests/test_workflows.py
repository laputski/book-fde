"""The site is published only from a commit on which every check has passed."""
from __future__ import annotations

import re

from conftest import ROOT

FLOWS = {name: (ROOT / ".github" / "workflows" / f"{name}.yml").read_text(encoding="utf-8")
         for name in ("ci", "deploy", "weekly")}


def job(source: str, name: str) -> str:
    """The text of one job, comments removed."""
    code = re.sub(r"^\s*#.*\n", "", source, flags=re.M)
    found = re.search(rf"^  {name}:\n((?:    .*\n|\n)+)", code.split("\njobs:\n", 1)[1] + "\n", re.M)
    return found[1] if found else ""


def problems(ci: str, deploy: str, weekly: str) -> list[str]:
    found = []
    if "continue-on-error" in ci:
        found.append("ci: a failed check is ignored")
    triggers = deploy.split("\njobs:\n", 1)[0]
    if re.search(r"^  push:", triggers, re.M):
        found.append("deploy: a push publishes before the checks")
    if not re.search(r"^  workflow_run:\n    workflows: \[ci\]", triggers, re.M):
        found.append("deploy: does not follow ci")
    gate = job(deploy, "deploy")
    for clause in ("workflow_run.conclusion == 'success'", "workflow_run.event == 'push'"):
        if clause not in gate:
            found.append(f"deploy: no condition {clause}")
    if "inputs.ref || github.event.workflow_run.head_sha" not in gate:
        found.append("deploy: publishes a commit other than the checked one")
    if "ci.yml" not in job(weekly, "check") or "needs: check\n" not in job(weekly, "deploy"):
        found.append("weekly: publishes without the checks")
    # Defect observed on 2026-12-28: without a ref the weekly run published the
    # commit it had started from, so the page showed the date of the week before.
    if any("ref: main\n" not in job(weekly, name) for name in ("check", "deploy")):
        found.append("weekly: publishes the commit before the refresh")
    return found


def test_the_site_is_published_only_after_the_checks():
    assert problems(**FLOWS) == []


def test_bait_every_way_around_the_checks_is_reported():
    def broken(name: str, old: str, new: str) -> list[str]:
        assert old in FLOWS[name]
        return problems(**{**FLOWS, name: FLOWS[name].replace(old, new)})

    assert broken("ci", "    steps:\n", "    continue-on-error: true\n    steps:\n") == ["ci: a failed check is ignored"]
    assert broken("deploy", "  workflow_run:\n", "  push:\n  workflow_run:\n") == [
        "deploy: a push publishes before the checks"]
    assert broken("deploy", "workflows: [ci]", "workflows: [weekly]") == ["deploy: does not follow ci"]
    assert broken("deploy", "conclusion == 'success'", "conclusion != ''") == [
        "deploy: no condition workflow_run.conclusion == 'success'"]
    assert broken("deploy", " && github.event.workflow_run.event == 'push'", "") == [
        "deploy: no condition workflow_run.event == 'push'"]
    assert broken("deploy", "inputs.ref || github.event.workflow_run.head_sha", "github.sha") == [
        "deploy: publishes a commit other than the checked one"]
    assert broken("weekly", "needs: check\n", "needs: refresh\n") == ["weekly: publishes without the checks"]
    assert broken("weekly", "      ref: main\n", "") == ["weekly: publishes the commit before the refresh"]
