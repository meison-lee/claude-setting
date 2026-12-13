#!/usr/bin/env python3
"""Poll the bridge space and emit one JSON line per new message the owner posts.

Run under Monitor: every stdout line becomes an event for the hub session.
State lives in ~/.claude/gchat-bridge/ (config.json, cursor, poll.lock).
"""
import datetime
import fcntl
import json
import os
import subprocess
import sys
import time
import urllib.parse
import urllib.request

DIR = os.path.expanduser("~/.claude/gchat-bridge")
CURSOR = os.path.join(DIR, "cursor")
INTERVAL = int(os.environ.get("GCHAT_POLL_INTERVAL", "3"))
TOKEN_TTL = 1800

with open(os.path.join(DIR, "config.json")) as f:
    cfg = json.load(f)


def emit(obj):
    print(json.dumps(obj, ensure_ascii=False), flush=True)


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


# One poller at a time, or a re-armed Monitor would emit every message twice.
lock = open(os.path.join(DIR, "poll.lock"), "w")
try:
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
except BlockingIOError:
    emit({"type": "error", "detail": "another poll.py is already running", "fatal": True})
    sys.exit(1)

# First run starts from now, so old messages in the space are never replayed.
if not os.path.exists(CURSOR):
    with open(CURSOR, "w") as f:
        f.write(utc_now())

token, token_at, fails = None, 0.0, 0


def get_token():
    global token, token_at
    if token is None or time.time() - token_at > TOKEN_TTL:
        token = subprocess.run(
            ["gcloud", "auth", "application-default", "print-access-token"],
            capture_output=True, text=True, check=True,
        ).stdout.strip()
        token_at = time.time()
    return token


emit({"type": "ready", "space": cfg["space"], "interval": INTERVAL})

while True:
    with open(CURSOR) as f:
        cursor = f.read().strip()
    query = urllib.parse.urlencode({
        "filter": f'createTime > "{cursor}"',
        "orderBy": "createTime asc",
        "pageSize": 100,
    })
    try:
        req = urllib.request.Request(
            f"https://chat.googleapis.com/v1/{cfg['space']}/messages?{query}",
            headers={"Authorization": f"Bearer {get_token()}", "x-goog-user-project": cfg["project"]},
        )
        with urllib.request.urlopen(req, timeout=20) as r:
            data = json.load(r)
        fails = 0
    except Exception as e:  # transient network/auth failures must not kill the monitor
        token, fails = None, fails + 1
        detail = getattr(e, "stderr", None) or str(e)
        if fails in (3, 20) or fails % 240 == 0:
            emit({"type": "error", "detail": str(detail)[:300], "consecutive_failures": fails})
        time.sleep(INTERVAL)
        continue

    for m in data.get("messages", []):
        with open(CURSOR, "w") as f:
            f.write(m["createTime"])
        sender = m.get("sender", {})
        if sender.get("type") != "HUMAN" or sender.get("name") != cfg["owner"]:
            continue
        emit({
            "type": "message",
            "text": (m.get("argumentText") or m.get("text") or "").strip(),
            "thread": m.get("thread", {}).get("name"),
            "time": m["createTime"],
        })
    time.sleep(INTERVAL)
