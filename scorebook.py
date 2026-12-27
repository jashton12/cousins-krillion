"""Reads Krillion score posts and keeps data.json up to date. Used by add-dive.py (pasting) and by the WhatsApp bot.

A post looks like this, possibly with chat after it:
    Krillion #165 🦐
    380

    🏮🦑🦑🏮🐟🐟🐟
The page works everything else out (places, wins, bragging rights) from the scores.
"""
import contextlib, datetime, fcntl, json, os, pathlib, re, subprocess

HERE = pathlib.Path(__file__).resolve().parent
DATA = HERE / "data.json"
POST = re.compile(r"Krillion #(\d+)[^\n]*\n\s*(-?\d+)[ \t]*(?=\n|$)(?:\s*\n[ \t]*([^\s\w\[<][^\n]*))?")


class Problem(Exception):
    """Something about a post that a person should look at."""


@contextlib.contextmanager
def locked():
    """One writer at a time, so a paste and the bot can't overwrite each other."""
    with open(HERE / ".git" / "scorebook.lock", "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def load():
    return json.loads(DATA.read_text())


def save(data):
    data["dives"].sort(key=lambda d: d["dive"])
    tmp = DATA.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    os.replace(tmp, DATA)


def read_post(text, points):
    """(dive number, score, emoji row or None), or None if this isn't a score post."""
    m = POST.search(text.replace("\r", ""))
    if not m:
        return None
    row = re.sub(r"[\ufe0f\u200d\s]", "", m.group(3) or "")
    lead = re.match("[" + "".join(points) + "]*", row).group()  # ignore anything typed after the row
    return int(m.group(1)), int(m.group(2)), lead or None


def dive_date(data, dive):
    s = data["season"]
    start = datetime.date.fromisoformat(s["start"])
    date = start + datetime.timedelta(days=dive - s["firstDive"])
    if not start <= date <= datetime.date.fromisoformat(s["end"]):
        raise Problem(f"#{dive} isn't in the {s['name']} season")
    return date


def record(data, name, dive, score, row):
    """Put one score in. A later post from the same person replaces their earlier one. Returns what changed, or None."""
    if name not in {p["name"] for p in data["players"]}:
        raise Problem(f"{name} isn't one of the players")
    date, points = dive_date(data, dive), data["points"]
    if row and (len(row) != 7 or sum(points[c] for c in row) != score):
        raise Problem(f"{name} #{dive}: {row} doesn't add up to {score}")
    if not 0 <= score <= 700:
        raise Problem(f"{name} #{dive}: {score} isn't a possible score")
    day = next((d for d in data["dives"] if d["dive"] == dive), None)
    if day is None:
        day = {"dive": dive, "date": date.isoformat(), "scores": {}, "grids": {}}
        data["dives"].append(day)
    before = day["scores"].get(name)
    if before == score and (not row or day["grids"].get(name) == row):
        return None
    day["scores"][name] = score
    if row:
        day["grids"][name] = row
    else:
        day["grids"].pop(name, None)
    return f"{name} #{dive}: {score}" + (f" (was {before})" if before not in (None, score) else "")


def publish(message):
    """Commit and push data.json. Also sends anything an earlier failed push left behind. Returns True if it pushed."""
    git = lambda *a: subprocess.run(["git", "-C", str(HERE), *a], check=True, capture_output=True, text=True, timeout=60).stdout.strip()
    if git("status", "--porcelain", "data.json"):
        git("commit", "-qm", message, "--", "data.json")
    if git("rev-list", "--count", "@{u}..HEAD") == "0":
        return False
    git("push", "-q")
    return True
