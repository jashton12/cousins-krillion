#!/usr/bin/env python3
"""Add (or replace) a day's dive, then publish.

    ./add-dive.py            paste the text, then Ctrl-D
    ./add-dive.py < msg.txt

Takes either of:
  * the WhatsApp chat itself: everyone's "Krillion #142 🦐 / 495 / 🦑🏮🦑..." messages (other chatter is ignored)
  * the ready-made "KRILLION LEADERBOARD" summary message
Season standings are worked out by the page.
"""
import datetime, json, pathlib, re, subprocess, sys

here = pathlib.Path(__file__).resolve().parent
data_file = here / "data.json"
text = sys.stdin.read()
today = datetime.date.today()
GRID_AWARDS = [("🌟", "KRILLION!"), ("🏮", "Lantern spotted"), ("⬛", "Blanks")]  # awards read straight off the emoji grids

scores, grids, awards = {}, {}, []
shares = list(re.finditer(
    r"\[(\d\d)/(\d\d)/(\d{4}),[^\]]*\]\s*~?\s*([^:\n]+?):\s*Krillion #(\d+)[^\n]*\n\s*(-?\d+)[ \t]*(?:\n\s*\n?[ \t]*([^\s\[\w][^\n]*))?", text))
if shares:  # WhatsApp chat
    numbers = {int(m.group(5)) for m in shares}
    if len(numbers) > 1:
        sys.exit(f"That chat has more than one dive in it ({sorted(numbers)}). Paste one day at a time.")
    number = numbers.pop()
    date = datetime.date(int(shares[0].group(3)), int(shares[0].group(2)), int(shares[0].group(1)))
    existing = next((d for d in json.loads(data_file.read_text())["dives"] if d["dive"] == number), None)
    if existing:  # already logged: this paste adds to / corrects that day
        scores.update(existing["scores"]); grids.update(existing.get("grids", {}))
    for m in shares:  # a re-post replaces that person's earlier one
        name = m.group(4).split()[0]
        scores[name] = int(m.group(6))
        if m.group(7):
            grids[name] = m.group(7).strip()
    for icon, label in GRID_AWARDS:
        who = sorted(n for n, g in grids.items() if icon in g)
        if who:
            awards.append({"icon": icon, "label": label, "who": ", ".join(who)})
else:  # leaderboard summary
    head = re.search(r"Dive #(\d+)\s*·\s*\w+ (\d{1,2}) (\w{3})", text)
    if not head:
        sys.exit("Couldn't find any 'Krillion #142' score messages or a 'Dive #141 · Thu 3 Dec' line.")
    number = int(head.group(1))
    date = datetime.datetime.strptime(f"{head.group(2)} {head.group(3)} {today.year}", "%d %b %Y").date()
    if date > today + datetime.timedelta(days=31):  # a December message pasted in January
        date = date.replace(year=today.year - 1)
    for line in text.split("SEASON STANDINGS")[0].splitlines():
        line = line.strip()
        if m := re.match(r"\S+\s+(.+?)\s+—\s+(-?\d+)$", line):
            scores[m.group(1)] = int(m.group(2))
        elif (m := re.match(r"(\S+)\s+(.+?):\s+(.+)$", line)) and "average" not in line.lower():
            awards.append({"icon": m.group(1), "label": m.group(2), "who": m.group(3)})
    if not scores:
        sys.exit("Couldn't find any 'Name — score' lines.")

data = json.loads(data_file.read_text())
points = data.get("points", {})
for name, g in grids.items():  # check each emoji row adds up to the score; flags new emoji
    odd = sorted({c for c in re.findall(r"[^\u200d\ufe0f]", g) if c not in points})
    if odd:
        print(f"  {name}: unknown emoji {' '.join(odd)}. Add it to \"points\" in data.json.")
    elif sum(points[c] for c in re.findall(r"[^\u200d\ufe0f]", g)) != scores[name]:
        print(f"  {name}: emoji row doesn't add up to {scores[name]}.")
known = {n for d in data["dives"] if d["dive"] != number for n in d["scores"]}
dive = {"dive": number, "date": date.isoformat(), "scores": scores, "awards": awards}
if grids:
    dive["grids"] = grids
data["dives"] = [d for d in data["dives"] if d["dive"] != number] + [dive]
data["dives"].sort(key=lambda d: d["dive"])
data_file.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
print(f"Dive #{number} ({date:%a %-d %b}): " + ", ".join(f"{n} {s}" for n, s in sorted(scores.items(), key=lambda x: -x[1])))
if known:
    if new := set(scores) - known:
        print("  New names (check spelling):", ", ".join(sorted(new)))
    if missing := known - set(scores):
        print("  No score yet from:", ", ".join(sorted(missing)))

if (here / ".git").exists():
    if subprocess.run(["git", "-C", str(here), "status", "--porcelain", "data.json"], capture_output=True, text=True).stdout.strip():
        subprocess.run(["git", "-C", str(here), "commit", "-qm", f"Dive #{number}", "data.json"], check=True)
    if subprocess.run(["git", "-C", str(here), "remote"], capture_output=True, text=True).stdout.strip():
        subprocess.run(["git", "-C", str(here), "push", "-q"], check=True)
        print("Published.")
