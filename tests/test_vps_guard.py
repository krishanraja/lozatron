"""The guard that runs on the server, loaded from the file install.sh copies there.

Every chat id here is invented.
"""

import datetime as dt
import importlib.machinery
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

VPS = Path(__file__).resolve().parents[1] / "ops" / "vps"
ALERT, READER = "111", "222"


@pytest.fixture
def guard(tmp_path, monkeypatch):
    loader = importlib.machinery.SourceFileLoader("openclaw_keyctl", str(VPS / "openclaw-keyctl"))
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(module)
    module.OPENCLAW = str(tmp_path)
    module.STATE_FILE = str(tmp_path / "state" / "state.json")
    module.KEYS_FILE = str(tmp_path / "keys.json")
    module.JOBS = str(tmp_path / "jobs.json")
    module.RUNS_DIR = str(tmp_path / "runs")
    module.CHATS_FILE = str(tmp_path / "chats.json")
    module.ALERT_TOKEN_FILE = str(tmp_path / "token")
    (tmp_path / "token").write_text("t")
    (tmp_path / "chats.json").write_text(json.dumps({"alert": ALERT, "reader": READER}))
    return module


def deliver(guard, tmp_path, when, chat=READER, session="s1"):
    """A brief run at `when` in which Telegram accepted a send to `chat`."""
    (tmp_path / "runs").mkdir(exist_ok=True)
    with open(tmp_path / "runs" / f"{guard.BRIEF_JOB}.jsonl", "a") as f:
        f.write(json.dumps({"runAtMs": when.timestamp() * 1000, "sessionId": session}) + "\n")
    sessions = tmp_path / "agents" / "loz" / "sessions"
    sessions.mkdir(parents=True, exist_ok=True)
    (sessions / f"{session}.jsonl").write_text(
        json.dumps({"result": {"ok": True, "messageId": "9", "chatId": chat}}) + "\n")


@pytest.mark.parametrize("status", [0, 400, 401, 429, 500])
def test_an_alert_telegram_refuses_can_be_sent_again(guard, monkeypatch, status):
    monkeypatch.setattr(guard, "http", lambda *a, **k: (status, "no"))
    assert guard.alert("text", "missed") is False
    sent = []
    monkeypatch.setattr(guard, "http", lambda m, u, h, body: sent.append(body) or (200, "ok"))
    assert guard.alert("text", "missed") is True
    assert sent[0]["chat_id"] == ALERT
    # And once it has been accepted, once a day is enough.
    assert guard.alert("text", "missed") is False
    assert len(sent) == 1


def test_status_answers_for_today_and_for_yesterday(guard, tmp_path, monkeypatch, capsys):
    now = dt.datetime(2026, 12, 21, 0, 40, tzinfo=guard.LONDON)
    monkeypatch.setattr(guard, "now_london", lambda: now)
    monkeypatch.setattr(guard, "gateway_active", lambda: True)
    deliver(guard, tmp_path, dt.datetime(2026, 12, 20, 15, 1, tzinfo=guard.LONDON))
    guard.cmd_status()
    status = json.loads(capsys.readouterr().out)
    assert status["delivered_today"] is False
    assert status["delivered_yesterday"] is True


def test_a_send_to_somebody_else_is_not_a_delivery(guard, tmp_path):
    today = guard.now_london()
    deliver(guard, tmp_path, today, chat=ALERT)
    assert guard.delivered_today() == (False, None)


def test_a_missing_reader_id_is_an_error_and_never_not_delivered(guard, tmp_path):
    """`postcheck` reruns the brief when it is told nothing was delivered."""
    (tmp_path / "chats.json").unlink()
    with pytest.raises(RuntimeError, match="reader"):
        guard.delivered_today()


# -- the ids stay out of this repository ----------------------------------

def test_no_chat_id_is_written_in_the_server_files():
    for path in VPS.iterdir():
        found = re.search(r'CHAT\w*\s*=\s*"?-?\d{6,}', path.read_text(encoding="utf-8"))
        assert not found, path.name


def install_ids(tmp_path, installed="", **env):
    copy, out = tmp_path / "old-keyctl", tmp_path / "ids.json"
    copy.write_text(installed)
    result = subprocess.run([sys.executable, str(VPS / "chat_ids.py"), str(copy), str(out)],
                            env=env, capture_output=True, text=True)
    return result, (json.loads(out.read_text()) if out.exists() else None)


def test_reinstalling_carries_the_ids_over_from_the_old_copy(tmp_path):
    old = 'ALERT_CHAT = "111"          # note\nLAUREN_CHAT = "222"\n'
    result, ids = install_ids(tmp_path, old)
    assert result.returncode == 0 and ids == {"alert": ALERT, "reader": READER}
    assert "111" not in result.stdout and "222" not in result.stdout
    # The next install finds no constants and keeps what is there.
    result, ids = install_ids(tmp_path, "CHATS_FILE = ...")
    assert result.returncode == 0 and ids == {"alert": ALERT, "reader": READER}


def test_a_new_server_takes_the_ids_from_the_environment(tmp_path):
    result, ids = install_ids(tmp_path, LOZ_ALERT_CHAT="111", LOZ_READER_CHAT="222")
    assert result.returncode == 0 and ids == {"alert": ALERT, "reader": READER}


def test_install_stops_when_an_id_is_unknown(tmp_path):
    result, ids = install_ids(tmp_path, LOZ_ALERT_CHAT="111")
    assert result.returncode == 1 and ids is None
    assert "LOZ_READER_CHAT" in result.stderr
