import json
from datetime import datetime
from pathlib import Path

# === HARD CODED FILE PATHS ===
# Change these filenames if yours are named differently
SUBMISSIONS_FILE = Path("PokeInvesting_submissions")
COMMENTS_FILE = Path("PokeInvesting_comments")

OUTPUT_SUBMISSIONS = Path("pokeinvesting_submissions_2023-06.jsonl")
OUTPUT_COMMENTS = Path("pokeinvesting_comments_2023-06.jsonl")

# === DATE RANGE (inclusive) ===
START_DATE = datetime(2023, 6, 1)
END_DATE = datetime(2023, 6, 30, 23, 59, 59)

def in_range(utc_timestamp: int) -> bool:
    """Check if the UTC timestamp falls in our date range."""
    dt = datetime.utcfromtimestamp(utc_timestamp)
    return START_DATE <= dt <= END_DATE

def filter_file(input_file: Path, output_file: Path):
    """Filter a big JSONL file into a smaller one by date."""
    print(f"Processing {input_file} → {output_file}")
    count_in, count_out = 0, 0

    with input_file.open("r", encoding="utf-8") as fin, \
         output_file.open("w", encoding="utf-8") as fout:
        
        for line in fin:
            count_in += 1
            try:
                obj = json.loads(line)
                ts = obj.get("created_utc")
                if ts and in_range(int(ts)):
                    fout.write(json.dumps(obj) + "\n")
                    count_out += 1
            except Exception as e:
                # Skip corrupted line
                continue

            if count_in % 500000 == 0:
                print(f"  Processed {count_in} lines... kept {count_out}")

    print(f"Done {input_file}. Read {count_in}, wrote {count_out}.")

def main():
    if SUBMISSIONS_FILE.exists():
        filter_file(SUBMISSIONS_FILE, OUTPUT_SUBMISSIONS)
    else:
        print(f"Missing {SUBMISSIONS_FILE}")
    
    if COMMENTS_FILE.exists():
        filter_file(COMMENTS_FILE, OUTPUT_COMMENTS)
    else:
        print(f"Missing {COMMENTS_FILE}")

if __name__ == "__main__":
    main()
