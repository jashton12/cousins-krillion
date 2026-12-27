#!/usr/bin/env python3
"""Add scores by pasting the WhatsApp chat, then publish. The by-hand route, for when the bot is off or missed one.

    ./add-dive.py            paste the chat, then Ctrl-D
    ./add-dive.py < chat.txt

Paste as many days as you like. Other chat is ignored, and pasting the same thing twice does no harm.
"""
import re, sys
import scorebook as sb

text = sys.stdin.read().replace("\r", "")
messages = re.findall(r"^\[\d\d/\d\d/\d{4},[^\]]*\]\s*~?\s*([^:\n]+?):\s*(.*?)(?=^\[\d\d/\d\d/\d{4},|\Z)", text, re.S | re.M)
with sb.locked():
    data = sb.load()
    changes, problems, posts = [], [], 0
    for sender, body in messages:
        post = sb.read_post(body, data["points"])
        if not post:
            continue
        posts += 1
        try:
            if done := sb.record(data, sender.split()[0], *post):
                changes.append(done)
        except sb.Problem as e:
            problems.append(str(e))
    if not posts:
        sys.exit("Couldn't find any 'Krillion #165' score messages in that.")
    if changes:
        sb.save(data)
    pushed = sb.publish("Scores: " + "; ".join(changes) if changes else "Scores")
print("\n".join(changes) or "Nothing new in there.")
for p in problems:
    print("  Not added:", p)
if data["dives"]:
    last = data["dives"][-1]
    if missing := [p["name"] for p in data["players"] if p["name"] not in last["scores"]]:
        print(f"  #{last['dive']} still to come from:", ", ".join(missing))
if pushed:
    print("Sent to the leaderboard. It shows up in about a minute.")
