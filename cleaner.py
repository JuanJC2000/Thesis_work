import pandas as pd

# Input and output file paths
INPUT_CSV = "test_merged.csv"
OUTPUT_CSV = "sentiment_test.csv"

# Columns to remove
DROP_COLS = [
    "score","ups","downs","is_submitter","stickied","locked","archived",
    "collapsed","collapsed_because_crowd_control","score_hidden","distinguished",
    "gilded","total_awards_received","permalink","subreddit","subreddit_id","__text__","controversiality"
]

def clean_csv(input_path, output_path):
    # Load CSV
    df = pd.read_csv(input_path)

    # Drop unwanted columns if they exist
    df = df.drop(columns=[c for c in DROP_COLS if c in df.columns], errors="ignore")

    # Remove rows where model or entities are blank/NaN
    df = df.dropna(subset=["model", "entities"])
    df = df[(df["model"].astype(str).str.strip() != "") & (df["entities"].astype(str).str.strip() != "")]

    # Save cleaned CSV
    df.to_csv(output_path, index=False)
    print(f"Cleaned CSV saved to {output_path} with {len(df)} rows.")

if __name__ == "__main__":
    clean_csv(INPUT_CSV, OUTPUT_CSV)
