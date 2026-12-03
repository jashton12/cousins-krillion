#!/usr/bin/env python3
"""Add (or replace) a day's dive from the WhatsApp leaderboard message, then publish.

    ./add-dive.py            paste the message, then Ctrl-D
    ./add-dive.py < msg.txt

Only the header, TODAY'S DIVE scores and the award lines are read; season standings are worked out by the page.
"""
import datetime, json, pathlib, re, subprocess, sys

here = pathlib.Path(__file__).resolve().parent
data_file = here / "data.json"
text = sys.stdin.read()

head = re.search(r"Dive #(\d+)\s*·\s*\w+ (\d{1,2}) (\w{3})", text)
if not head:
    sys.exit("Couldn't find the 'Dive #141 · Thu 3 Dec' line.")
number = int(head.group(1))
today = datetime.date.today()
date = datetime.datetime.strptime(f"{head.group(2)} {head.group(3)} {today.year}", "%d %b %Y").date()
if date > today + datetime.timedelta(days=31):  # a December message pasted in January
    date = date.replace(year=today.year - 1)

body = text.split("SEASON STANDINGS")[0]
scores, awards = {}, []
for line in body.splitlines():
    line = line.strip()
    if m := re.match(r"\S+\s+(.+?)\s+—\s+(-?\d+)$", line):
        scores[m.group(1)] = int(m.group(2))
    elif (m := re.match(r"(\S+)\s+(.+?):\s+(.+)$", line)) and "average" not in line.lower():
        awards.append({"icon": m.group(1), "label": m.group(2), "who": m.group(3)})
if not scores:
    sys.exit("Couldn't find any 'Name — score' lines.")

data = json.loads(data_file.read_text())
data["dives"] = [d for d in data["dives"] if d["dive"] != number]
data["dives"].append({"dive": number, "date": date.isoformat(), "scores": scores, "awards": awards})
data["dives"].sort(key=lambda d: d["dive"])
data_file.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
print(f"Dive #{number} ({date:%a %-d %b}): " + ", ".join(f"{n} {s}" for n, s in scores.items()))

if (here / ".git").exists():
    subprocess.run(["git", "-C", str(here), "commit", "-qam", f"Dive #{number}"], check=True)
    if subprocess.run(["git", "-C", str(here), "remote"], capture_output=True, text=True).stdout.strip():
        subprocess.run(["git", "-C", str(here), "push", "-q"], check=True)
        print("Published.")
