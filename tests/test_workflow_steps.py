"""Run the shell inside the workflows, with the network stubbed out.

These steps decide whether a failure is ever seen, and every fault fixed here
was a green run that hid something: a server that never answered, an alert
Telegram refused, a first learned profile that was thrown away. The shell is
taken from the workflow file itself, so the test cannot drift from what runs.
"""

import os
import subprocess
import textwrap
from pathlib import Path

import pytest

WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"


def step(workflow: str, name: str) -> str:
    """The `run: |` body of one named step."""
    lines = (WORKFLOWS / workflow).read_text(encoding="utf-8").splitlines()
    start = next(i for i, line in enumerate(lines) if line.strip().startswith(f"- name: {name}"))
    run = next(i for i in range(start, len(lines)) if lines[i].strip() == "run: |")
    indent = len(lines[run]) - len(lines[run].lstrip())
    body = []
    for line in lines[run + 1:]:
        if line.strip() and len(line) - len(line.lstrip()) <= indent:
            break
        body.append(line)
    return textwrap.dedent("\n".join(body))


def stub(folder: Path, name: str, body: str) -> None:
    folder.mkdir(exist_ok=True)
    path = folder / name
    path.write_text(f"#!/bin/bash\n{body}\n")
    path.chmod(0o755)


def run(script: str, cwd: Path, **env: str) -> subprocess.CompletedProcess:
    full = {
        **os.environ, "HOME": str(cwd), "PATH": f"{cwd / 'bin'}:{os.environ['PATH']}",
        "GITHUB_OUTPUT": str(cwd / "out.txt"), "GITHUB_STEP_SUMMARY": str(cwd / "summary.md"),
        **env,
    }
    # The flags GitHub uses for a step that names no shell.
    return subprocess.run(["bash", "-e", "-c", script], cwd=cwd, env=full,
                          capture_output=True, text=True, timeout=60)


# -- the watchdog ---------------------------------------------------------

@pytest.mark.parametrize("clock, day", [("1550", "today"), ("2322", "today"),
                                        ("0029", "yesterday"), ("0900", "yesterday")])
def test_a_run_after_midnight_checks_yesterday_instead_of_nothing(tmp_path, clock, day):
    stub(tmp_path / "bin", "date", f'[ "$1" = +%H%M ] && echo {clock} || echo 2026-12-21')
    assert run(step("vps-watchdog.yml", "London date"), tmp_path).returncode == 0
    assert f"day={day}" in (tmp_path / "out.txt").read_text().splitlines()


def test_no_watchdog_step_is_skipped_for_being_early():
    text = (WORKFLOWS / "vps-watchdog.yml").read_text(encoding="utf-8")
    assert "outputs.due" not in text


ASK = {"SSH_KEY": "k", "KNOWN_HOSTS": "h", "VPS_HOST": "server.invalid"}


@pytest.mark.parametrize("status, day, expected", [
    ('{"delivered_today": true, "gateway_active": true}', "today", "true"),
    ('{"delivered_today": false, "gateway_active": true}', "today", "false"),
    ('{"delivered_today": false, "delivered_yesterday": true, "gateway_active": true}', "yesterday", "true"),
    ('{"delivered_today": false, "delivered_yesterday": false, "gateway_active": true}', "yesterday", "false"),
    # The copy installed on the server before this change.
    ('{"delivered_today": false, "gateway_active": true}', "yesterday", "unknown"),
])
def test_the_answer_is_read_for_the_day_being_checked(tmp_path, status, day, expected):
    stub(tmp_path / "bin", "ssh", f"echo '{status}'")
    assert run(step("vps-watchdog.yml", "Ask the VPS"), tmp_path, DAY=day, **ASK).returncode == 0
    out = (tmp_path / "out.txt").read_text().splitlines()
    assert "reachable=yes" in out and f"delivered={expected}" in out


def verdict(tmp_path, **env):
    return run(step("vps-watchdog.yml", "Verdict"), tmp_path,
               **{"DAY": "today", "REACHABLE": "yes", "GATEWAY": "true", "DELIVERED": "true", **env})


def test_a_server_that_does_not_answer_fails_the_run(tmp_path):
    """The five weeks of green ticks from 14 November 2026."""
    stub(tmp_path / "bin", "ssh", "echo 'Connection timed out' >&2; exit 255")
    run(step("vps-watchdog.yml", "Ask the VPS"), tmp_path, DAY="today", **ASK)
    assert "reachable=no" in (tmp_path / "out.txt").read_text().splitlines()
    assert verdict(tmp_path, REACHABLE="no", GATEWAY="", DELIVERED="").returncode == 1


def test_the_verdict_passes_only_when_everything_was_checked_and_well(tmp_path):
    assert verdict(tmp_path).returncode == 0
    assert verdict(tmp_path, DELIVERED="false").returncode == 1
    assert verdict(tmp_path, GATEWAY="false").returncode == 1
    assert verdict(tmp_path, REACHABLE="").returncode == 1
    unknown = verdict(tmp_path, DELIVERED="unknown", DAY="yesterday")
    assert unknown.returncode == 0 and "::warning" in unknown.stdout


def test_an_alert_telegram_refuses_is_not_remembered_as_sent(tmp_path):
    script = step("vps-watchdog.yml", "Alert Krish")
    env = {"BOT": "b", "CHAT": "c", "REACHABLE": "no"}
    # Real curl exits 0 on an HTTP error unless a --fail flag is given.
    stub(tmp_path / "bin", "curl", 'case " $* " in *" --fail"*) exit 22 ;; esac; exit 0')
    assert run(script, tmp_path, **env).returncode != 0
    assert not (tmp_path / "alerted.txt").exists()
    stub(tmp_path / "bin", "curl", "exit 0")
    assert run(script, tmp_path, **env).returncode == 0
    assert (tmp_path / "alerted.txt").exists()


# -- the learning job -----------------------------------------------------

def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout


@pytest.fixture
def checkout(tmp_path):
    git(tmp_path, "init", "-q", "--bare", "-b", "main", "origin.git")
    git(tmp_path, "clone", "-q", "origin.git", "work")
    work = tmp_path / "work"
    git(work, "checkout", "-q", "-B", "main")
    git(work, "config", "user.name", "t")
    git(work, "config", "user.email", "t@example.invalid")
    (work / "state").mkdir()
    (work / "state" / "delivered.json").write_text("{}")
    git(work, "add", ".")
    git(work, "commit", "-qm", "start")
    git(work, "push", "-q", "origin", "main")
    return work


def commit_step(work):
    # HOME stays inside the test, so nobody's own git settings are read.
    return run(step("learn.yml", "Commit the profile"), work, GITHUB_REF_NAME="main",
               GITHUB_OUTPUT="/dev/null", GITHUB_STEP_SUMMARY="/dev/null")


def test_the_first_learned_profile_is_committed_and_pushed(checkout):
    (checkout / "state" / "profile.json").write_text('{"weights": {"mann": 1}}')
    result = commit_step(checkout)
    assert result.returncode == 0, result.stderr
    assert "state/profile.json" in git(checkout, "ls-tree", "-r", "--name-only", "origin/main")


def test_a_later_change_is_pushed_and_no_change_makes_no_commit(checkout):
    profile = checkout / "state" / "profile.json"
    profile.write_text('{"weights": {"mann": 1}}')
    commit_step(checkout)
    first = git(checkout, "rev-parse", "origin/main")
    assert commit_step(checkout).returncode == 0
    assert git(checkout, "rev-parse", "origin/main") == first
    profile.write_text('{"weights": {"mann": 2}}')
    assert commit_step(checkout).returncode == 0
    assert git(checkout, "rev-parse", "origin/main") != first


def test_a_quiet_week_with_no_profile_yet_is_not_an_error(checkout):
    assert commit_step(checkout).returncode == 0
