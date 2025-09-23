import pandas as pd
import re
import unicodedata

#input files
INPUT_CSV = r"./pokeinvesting_comments_2024_entire_tidy.csv"
OUTPUT_CSV = "2024_comments_cleaned.csv"

def clean_text(text):
    if pd.isna(text):
        return text
    
    # Normalize accents (é -> e, etc.)
    text = unicodedata.normalize("NFKD", text)
    text = text.encode("ascii", "ignore").decode("utf-8", "ignore")
    
    # Remove control characters and extra symbols
    text = re.sub(r"[^A-Za-z0-9\s.,!?;:'\"()\[\]{}\-_/]", " ", text)
    
    # Collapse multiple spaces
    text = re.sub(r"\s+", " ", text).strip()
    
    return text

def main():
    # Load
    df = pd.read_csv(INPUT_CSV)

    # Clean only the 'body' column if it exists
    if "body" in df.columns:
        df["body"] = df["body"].astype(str).apply(clean_text)
    else:
        print("Warning: no 'body' column found in the CSV.")

    # Save cleaned CSV
    df.to_csv(OUTPUT_CSV, index=False)
    print(f"Cleaned CSV saved to {OUTPUT_CSV}")

if __name__ == "__main__":
    main()
