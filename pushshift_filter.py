import json
from datetime import datetime
from pathlib import Path

# script to filter huge JSONL dumps (Reddit data) down to only the lines
# that match my target year 

#Input file paths 
SUBMISSIONS_FILE = Path("PokeInvesting_submissions")
COMMENTS_FILE    = Path("PokeInvesting_comments")

#Output file paths 
OUTPUT_SUBMISSIONS = Path("pokeinvesting_submissions_2024_entire.jsonl")
OUTPUT_COMMENTS    = Path("pokeinvesting_comments_2024_entire.jsonl")

# Date range 
START_DATE = datetime(2024, 1, 1)
END_DATE   = datetime(2024, 12, 31, 23, 59, 59)

def in_range(utc_timestamp: int) -> bool:
    
   # Check if a given UNIX timestamp (UTC) falls inside the date range.
    
    dt = datetime.utcfromtimestamp(utc_timestamp)
    return START_DATE <= dt <= END_DATE

def filter_file(input_file: Path, output_file: Path):
    
    #Reads a large JSONL file and writes out only the lines whose created_utc
    #values are within the date range
    
    print(f"Processing {input_file} → {output_file}")
    count_in, count_out = 0, 0

    # Open both input and output at the same time.
    # UTF-8 is important because Reddit data sometimes has weird characters, but it didnt help mitigate. Created a preprocessor.py to
    #to deal with this instead.
    with input_file.open("r", encoding="utf-8") as fin, \
         output_file.open("w", encoding="utf-8") as fout:
        
        for line in fin:
            count_in += 1
            try:
                # Parse the line as JSON. If it fails, skip it
                obj = json.loads(line)

                # The key I care about is created_utc. Sometimes it’s a string, sometimes an int.
                ts = obj.get("created_utc")
                if ts and in_range(int(ts)):
                    # If the timestamp is good, write the object back out.
                    # use json.dumps to minify it and add a newline.
                    fout.write(json.dumps(obj) + "\n")
                    count_out += 1
            except Exception as e:

                continue

            #  print progress update every 500k lines
            if count_in % 500000 == 0:
                print(f"  Processed {count_in} lines... kept {count_out}")

    # print summary for analytics
    print(f"Done {input_file}. Read {count_in}, wrote {count_out}.")

def main():
    # run submissions and comments separately so that if one file is missing,
    # it doesn’t break the other. 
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
