#!/usr/bin/env python3
"""Create the server-side file that holds the guard's two Telegram chat ids.

Usage: chat_ids.py <installed openclaw-keyctl> <output json>

This repository is public, so the ids stay on the server. Each one comes from,
in order: the existing file, the environment (LOZ_ALERT_CHAT, LOZ_READER_CHAT),
or the constants inside a copy of openclaw-keyctl installed before the ids
moved out. If either is still missing this exits 1 and writes nothing.
"""

import json
import os
import re
import sys

WANTED = {"alert": ("LOZ_ALERT_CHAT", "ALERT_CHAT"), "reader": ("LOZ_READER_CHAT", "LAUREN_CHAT")}


def read(path):
    try:
        with open(path) as f:
            return f.read()
    except FileNotFoundError:
        return ""


def main(installed, out):
    try:
        ids = dict(json.loads(read(out) or "{}"))
    except (json.JSONDecodeError, TypeError, ValueError):
        ids = {}
    old = read(installed)
    for name, (env, constant) in WANTED.items():
        inline = re.search(rf'^{constant} = "(-?\d+)"', old, re.M)
        value = str(ids.get(name) or os.environ.get(env, "").strip() or (inline.group(1) if inline else ""))
        if not re.fullmatch(r"-?\d+", value):
            print(f"No {name} chat id found. Set {env} and run install.sh again.", file=sys.stderr)
            return 1
        ids[name] = value
    fd = os.open(out + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(ids, f)
    os.replace(out + ".tmp", out)
    print("chat ids in place:", ", ".join(sorted(ids)))
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
