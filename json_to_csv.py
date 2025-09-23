#!/usr/bin/env python3
import json, csv  # json for reading JSONL lines, csv for writing the output CSV
from datetime import datetime, timezone  # to convert UNIX timestamps to ISO/date
from pathlib import Path  

# Input files
IN_PATH = Path("pokeinvesting_comments_2024_entire.jsonl")  
OUT_PATH = Path("pokeinvesting_comments_2024_entire_tidy.csv")  

# Columns for the outputted csv
FIELDNAMES = [
    "comment_id","submission_id","parent_kind","parent_id",
    "created_utc","created_iso","created_date",
    "author","body","score","ups","downs","controversiality",
    "is_submitter","stickied","locked","archived","collapsed",
    "collapsed_because_crowd_control","score_hidden","distinguished","gilded",
    "total_awards_received","permalink","subreddit","subreddit_id",
]

def to_iso(ts):
    # convert UNIX timestamp to ISO 
    try:
        return datetime.fromtimestamp(float(ts), tz=timezone.utc).isoformat()
    except Exception:#fallback
        return None

def to_date(ts):
    # convert UNIX timestamp to just YYYY-MM-DD 
    try:
        return datetime.fromtimestamp(float(ts), tz=timezone.utc).date().isoformat()
    except Exception: #fallback
        return None

def strip_fullname(fullname):
    # Reddit "fullname" looks like "t1_abcd" or "t3_efgh"
    # return tuple (kind, short_id). If invalid, return (None, None)
    if not isinstance(fullname, str) or "_" not in fullname:
        return (None, None)
    kind, short = fullname.split("_", 1)
    return (kind, short)

def strip_link_id(link_id):
    # link_id looks like "t3_abcdef" for the submission
    # only want the "abcdef" part; return None if invalid
    if not isinstance(link_id, str) or "_" not in link_id:
        return None
    return link_id.split("_", 1)[1]

def main():
    read = written = 0  # simple counters for logging at the end
    # open input JSONL for reading and output CSV for writing
    with IN_PATH.open("r", encoding="utf-8") as fin, OUT_PATH.open("w", encoding="utf-8", newline="") as fout:
        w = csv.DictWriter(fout, fieldnames=FIELDNAMES)  # writes fixed columns
        w.writeheader()  # write CSV header row

        # process file 
        for line in fin:
            read += 1
            line = line.strip()
            if not line:
                continue  # skip blank lines

            try:
                obj = json.loads(line)  # parse  JSON object
            except json.JSONDecodeError:
                continue  # skip lines that aren't valid JSON

            # pullsome submission IDs
            parent_kind, parent_short = strip_fullname(obj.get("parent_id"))
            submission_id = strip_link_id(obj.get("link_id"))
            created_utc = obj.get("created_utc")  # may be int/float/str

            # build the row matching FIELDNAMES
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

            w.writerow(row)  # write to csv in rows
            written += 1

    # console message
    print(f"Done. Read {read:,}, wrote {written:,} → {OUT_PATH}")

if __name__ == "__main__":
    main()  
