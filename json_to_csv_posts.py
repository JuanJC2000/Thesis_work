#!/usr/bin/env python3
import json, csv
from datetime import datetime, timezone
from pathlib import Path

# Hard-coded input/output
IN_PATH = Path("pokeinvesting_submissions_2022_entire.jsonl")
OUT_PATH = Path("pokeinvesting_submissions_2022_entire_tidy.csv")

FIELDNAMES = [
    "post_id","created_utc","created_iso","created_date",
    "author","title","selftext","url","domain",
    "score","ups","downs","upvote_ratio","num_comments",
    "subreddit","subreddit_id","permalink",
    "is_self","over_18","spoiler","stickied","locked","archived","distinguished",
    "total_awards_received","removed_by_category"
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

            created_utc = obj.get("created_utc")
            row = {
                "post_id": obj.get("id"),
                "created_utc": created_utc,
                "created_iso": to_iso(created_utc),
                "created_date": to_date(created_utc),
                "author": obj.get("author"),
                "title": obj.get("title"),
                "selftext": obj.get("selftext"),
                "url": obj.get("url"),
                "domain": obj.get("domain"),
                "score": obj.get("score"),
                "ups": obj.get("ups"),
                "downs": obj.get("downs"),
                "upvote_ratio": obj.get("upvote_ratio"),
                "num_comments": obj.get("num_comments"),
                "subreddit": obj.get("subreddit"),
                "subreddit_id": obj.get("subreddit_id"),
                "permalink": obj.get("permalink"),
                "is_self": obj.get("is_self"),
                "over_18": obj.get("over_18"),
                "spoiler": obj.get("spoiler"),
                "stickied": obj.get("stickied"),
                "locked": obj.get("locked"),
                "archived": obj.get("archived"),
                "distinguished": obj.get("distinguished"),
                "total_awards_received": obj.get("total_awards_received"),
                "removed_by_category": obj.get("removed_by_category"),
            }
            w.writerow(row)
            written += 1

    print(f"Done. Read {read:,}, wrote {written:,} → {OUT_PATH}")

if __name__ == "__main__":
    main()
