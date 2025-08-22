#!/usr/bin/env python3
import json, csv
from datetime import datetime, timezone
from pathlib import Path

# Hard-code inputs/outputs
IN_PATH = Path("pokeinvesting_comments_2023-06.jsonl")
OUT_PATH = Path("pokeinvesting_comments_2023-06_tidy.csv")

FIELDNAMES = [
    "comment_id","submission_id","parent_kind","parent_id",
    "created_utc","created_iso","created_date",
    "author","body","score","ups","downs","controversiality",
    "is_submitter","stickied","locked","archived","collapsed",
    "collapsed_because_crowd_control","score_hidden","distinguished","gilded",
    "total_awards_received","permalink","subreddit","subreddit_id",
]

def to_iso(ts):
    try:
        return datetime.fromtimestamp(float(ts), tz=timezone.utc).isoformat()
    except Exception:
        return None

def to_date(ts):
    try:
        return datetime.fromtimestamp(float(ts), tz=timezone.utc).date().isoformat()
    except Exception:
        return None

def strip_fullname(fullname):
    # "t1_abcd" → ("t1","abcd")
    if not isinstance(fullname, str) or "_" not in fullname:
        return (None, None)
    kind, short = fullname.split("_", 1)
    return (kind, short)

def strip_link_id(link_id):
    # "t3_abcdef" → "abcdef"
    if not isinstance(link_id, str) or "_" not in link_id:
        return None
    return link_id.split("_", 1)[1]

def main():
    read = written = 0
    with IN_PATH.open("r", encoding="utf-8") as fin, OUT_PATH.open("w", encoding="utf-8", newline="") as fout:
        w = csv.DictWriter(fout, fieldnames=FIELDNAMES)
        w.writeheader()
        for line in fin:
            read += 1
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue

            parent_kind, parent_short = strip_fullname(obj.get("parent_id"))
            submission_id = strip_link_id(obj.get("link_id"))
            created_utc = obj.get("created_utc")

            row = {
                "comment_id": obj.get("id"),
                "submission_id": submission_id,
                "parent_kind": parent_kind,
                "parent_id": parent_short,
                "created_utc": created_utc,
                "created_iso": to_iso(created_utc),
                "created_date": to_date(created_utc),
                "author": obj.get("author"),
                "body": obj.get("body"),
                "score": obj.get("score"),
                "ups": obj.get("ups"),
                "downs": obj.get("downs"),
                "controversiality": obj.get("controversiality"),
                "is_submitter": obj.get("is_submitter"),
                "stickied": obj.get("stickied"),
                "locked": obj.get("locked"),
                "archived": obj.get("archived"),
                "collapsed": obj.get("collapsed"),
                "collapsed_because_crowd_control": obj.get("collapsed_because_crowd_control"),
                "score_hidden": obj.get("score_hidden"),
                "distinguished": obj.get("distinguished"),
                "gilded": obj.get("gilded"),
                "total_awards_received": obj.get("total_awards_received"),
                "permalink": obj.get("permalink"),
                "subreddit": obj.get("subreddit"),
                "subreddit_id": obj.get("subreddit_id"),
            }
            w.writerow(row)
            written += 1

    print(f"Done. Read {read:,}, wrote {written:,} → {OUT_PATH}")

if __name__ == "__main__":
    main()
