#!/usr/bin/env python3
"""Post stdin as a message to the bridge space via its incoming webhook.

Usage: post.py [--thread spaces/X/threads/Y] < text
Long text is split into several messages. Prints one JSON line per posted message,
{"name": ..., "thread": ...}, never the webhook.
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request

LIMIT = 3800  # Chat caps a message at 4096 characters

parser = argparse.ArgumentParser()
parser.add_argument("--thread", help="thread name to reply into (from a poll.py event)")
args = parser.parse_args()

text = sys.stdin.read().strip()
if not text:
    sys.exit("post.py: empty message")

with open(os.path.expanduser("~/.claude/gchat-bridge/webhook_url")) as f:
    url = f.read().strip()
if args.thread:
    url += "&messageReplyOption=REPLY_MESSAGE_FALLBACK_TO_NEW_THREAD"

chunks = [text[i:i + LIMIT] for i in range(0, len(text), LIMIT)]
for n, chunk in enumerate(chunks, 1):
    if len(chunks) > 1:
        chunk = f"({n}/{len(chunks)})\n{chunk}"
    body = {"text": chunk}
    if args.thread:
        body["thread"] = {"name": args.thread}
    req = urllib.request.Request(
        url, data=json.dumps(body).encode(), method="POST",
        headers={"Content-Type": "application/json; charset=UTF-8"},
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            msg = json.load(r)
            print(json.dumps({"name": msg.get("name"), "thread": msg.get("thread", {}).get("name")}))
    except urllib.error.HTTPError as e:
        sys.exit(f"post.py: HTTP {e.code} {e.read().decode(errors='replace')[:300]}")
