#!/usr/bin/env python3
"""Turn the judge's board CSV into the public leaderboard file.

Input, kept out of git (private/ and *.csv are ignored)
  --board   board CSV downloaded from the capture page
            header email,display_name,best_score,best_session_hours,best_session_frontier,updated_at

Output docs/board.json holds one row per participant with rank, a random name, scores and a lookup id.
Emails never reach the output. The lookup id is PBKDF2-SHA256 over the lowercased email with the
event salt, so the page can find a participant's row from the email they type, inside their browser.
Anyone who already knows a participant's email can find that participant's row the same way.
With --push the script commits docs/board.json and pushes, so GitHub Pages shows it within a minute.
"""
import argparse
import csv
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "docs" / "board.json"

# The page repeats these two values, keep them in sync with docs/index.html.
SALT = "iterate-helsinki-2026-leaderboard"
ITERATIONS = 100_000

ADJECTIVES = """
Amber Arctic Bold Brave Bright Brisk Calm Clever Cosmic Crimson Crisp Daring Deft Eager Electric Emerald
Fierce Fleet Gentle Golden Grand Happy Hidden Indigo Jolly Keen Kind Lively Lucky Lunar Merry Mighty
Misty Nimble Noble Polar Proud Quick Quiet Rapid Rustic Scarlet Silent Silver Sly Solar Spry Steady
Stellar Stormy Sunny Swift Tidy Turbo Vivid Wild Wise Witty Zesty Azure Cobalt Copper Velvet Wandering
""".split()
ANIMALS = """
Albatross Badger Beaver Bison Cheetah Condor Coyote Crane Dingo Dolphin Eagle Falcon Ferret Finch Fox Gecko
Gibbon Heron Hornet Ibex Jackal Jaguar Koala Lemur Leopard Lynx Magpie Marmot Marten Meerkat Mink Moose
Narwhal Ocelot Orca Osprey Otter Owl Panda Panther Pelican Penguin Puffin Puma Quokka Raven Robin Salmon
Seal Shark Sparrow Stoat Swan Tapir Tiger Toucan Turtle Viper Walrus Weasel Wolf Wombat Yak Zebra
""".split()
assert len(ADJECTIVES) == 64 and len(ANIMALS) == 64


def norm(email):
    return (email or "").strip().lower()


def lookup_id(email):
    digest = hashlib.pbkdf2_hmac("sha256", norm(email).encode(), SALT.encode(), ITERATIONS)
    return digest[:12].hex()


def handle(row_id):
    raw = bytes.fromhex(row_id)
    return f"{ADJECTIVES[raw[0] % 64]} {ANIMALS[raw[1] % 64]}"


def number(value, digits):
    try:
        return round(float(value), digits)
    except (TypeError, ValueError):
        return None


def read_board(path, exclude):
    rows, skipped = [], 0
    with open(path, newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            email = norm(row.get("email"))
            if not email or email in exclude:
                skipped += 1
                continue
            frontier = number(row.get("best_session_frontier"), 0)
            rows.append(
                {
                    "id": lookup_id(email),
                    "score": number(row.get("best_score"), 2) or 0.0,
                    "hours": number(row.get("best_session_hours"), 2) or 0.0,
                    "frontier": int(frontier) if frontier is not None else None,
                }
            )
    # Two participants can draw the same random name. Both then get a short tag from their id.
    counts = {}
    for row in rows:
        row["name"] = handle(row["id"])
        counts[row["name"]] = counts.get(row["name"], 0) + 1
    for row in rows:
        if counts[row["name"]] > 1:
            row["name"] += " " + row["id"][-4:]
    rows.sort(key=lambda r: (-r["score"], r["name"].lower()))
    rank, previous = 0, None
    for index, row in enumerate(rows, start=1):
        if row["score"] != previous:
            rank, previous = index, row["score"]
        row["rank"] = rank
    return rows, skipped


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--board", required=True)
    parser.add_argument("--exclude", action="append", default=[], help="email to leave off the board, repeatable")
    parser.add_argument("--final", action="store_true", help="mark the board as final")
    parser.add_argument("--push", action="store_true", help="commit docs/board.json and push")
    args = parser.parse_args()

    rows, skipped = read_board(args.board, {norm(e) for e in args.exclude})
    payload = {
        "event": "NS27 Arctic Express Hackathon",
        "updatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "final": args.final,
        "lookup": {"salt": SALT, "iterations": ITERATIONS},
        "rows": [{k: r[k] for k in ("rank", "name", "id", "score", "hours", "frontier")} for r in rows],
    }
    text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    if "@" in text:
        sys.exit("refusing to write, output contains '@'")
    OUT.write_text(text, encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}, {len(rows)} participants, {skipped} rows skipped")

    if args.push:
        subprocess.run(["git", "-C", str(ROOT), "add", "docs/board.json"], check=True)
        diff = subprocess.run(["git", "-C", str(ROOT), "diff", "--cached", "--quiet"])
        if diff.returncode == 0:
            print("no change since last push")
            return
        message = f"Leaderboard {payload['updatedAt']}" + (" final" if args.final else "")
        subprocess.run(["git", "-C", str(ROOT), "commit", "-q", "-m", message], check=True)
        subprocess.run(["git", "-C", str(ROOT), "push", "-q"], check=True)
        print("pushed, GitHub Pages updates within about a minute")


if __name__ == "__main__":
    main()
