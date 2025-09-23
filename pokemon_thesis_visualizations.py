import os  
import ast  
from collections import Counter  # to count entity occurrences
from typing import List  

import numpy as np  # numeric ops 
import pandas as pd  # dataframes and CSV handling
import matplotlib.pyplot as plt  # plotting

# -------------------- Paths --------------------
PATHS = {
    "df22": "sentiment_test_comments_2022_with_sentiment.csv",  # input CSV for 2022
    "df24": "sentiment_comments_2024_pokemon_with_sentiment.csv",  # input CSV for 2024
    "out_dir": "."  
}

# -------------------- Helpers --------------------
def ensure_datetime(df: pd.DataFrame, col: str = "created_date") -> pd.DataFrame:
    # if the date column exists, try to convert it to datetime 
    if col in df.columns:
        df[col] = pd.to_datetime(df[col], errors="coerce")
    return df  # return the same df for chaining


def clean_price(val):
    """Convert mixed-format price cell (dict/list/number) to a single float (mean), or NaN."""
    # handle missing values
    if pd.isna(val):
        return np.nan
    # if already a number, just cast to float
    if isinstance(val, (int, float)):
        return float(val)
    # handle string cases 
    if isinstance(val, str):
        try:
            # try to parse string safely into a literal
            parsed = ast.literal_eval(val)
            if isinstance(parsed, dict):
                # collect numbers from dict values 
                nums = []
                for v in parsed.values():
                    if isinstance(v, (list, tuple)):
                        # extend with numeric items only
                        nums.extend([float(x) for x in v if isinstance(x, (int, float))])
                    elif isinstance(v, (int, float)):
                        nums.append(float(v))
                # return mean if we found any numbers
                return float(np.mean(nums)) if nums else np.nan
            elif isinstance(parsed, (list, tuple)):
                # list of mixed things; keep numbers
                nums = [float(x) for x in parsed if isinstance(x, (int, float))]
                return float(np.mean(nums)) if nums else np.nan
            elif isinstance(parsed, (int, float)):
                # parsed into a single number
                return float(parsed)
        except Exception:
            # if parsing as literal fails, try direct float conversion
            try:
                return float(val)
            except Exception:
                return np.nan
    # if none of the above matched, return none
    return np.nan


def extract_pokemon_entities(entity_cell: str) -> List[str]:
    """Extract Pokémon names from entries marked with <POKEMON> in a semicolon-delimited 'entities' string."""
    out = []  # list to store extracted names
    if not isinstance(entity_cell, str):
        return out  # non-strings can't be parsed here
    # split on semicolons and trim whitespace, drop empties
    parts = [p.strip() for p in entity_cell.split(";") if p.strip()]
    for p in parts:
        # look for tags like <POKEMON> (case-insensitive)
        if "<POKEMON" in p.upper():
            # name is assumed to be before the '<' tag
            out.append(p.split("<")[0].strip())
    return out


def extract_set_entities(entity_cell: str) -> List[str]:
    """Extract card set names from entries marked with <POKE_SET> (if present)."""
    out = []  # list of set names
    if not isinstance(entity_cell, str):
        return out
    parts = [p.strip() for p in entity_cell.split(";") if p.strip()]
    for p in parts:
        # check for <POKE_SET...> markers
        if "<POKE_SET" in p.upper():
            out.append(p.split("<")[0].strip())
    return out


def monthly_meta_for_visuals(df: pd.DataFrame) -> pd.DataFrame:
    #Build a month-level table per (month, pokemon) with mentions and pos/neg shares 
    records = []  # will hold tuples of (month, pokemon, sentiment)
    for _, row in df.iterrows():
        ents = row.get("entities")
        dt = row.get("created_date")
        # need valid entities string and a valid date
        if not isinstance(ents, str) or pd.isna(dt):
            continue
        # normalize to the first day of the month (timestamp)
        month = pd.to_datetime(dt).to_period("M").to_timestamp()
        # sentiment label could be in two possible columns
        sent = row.get("sentiment_label") or row.get("sentiment")
        # extract Pokémon names for this row
        pnames = extract_pokemon_entities(ents)
        # use set() to avoid double-counting same pokemon within a single row
        for n in set(pnames):
            records.append((month, n, sent))
    # if no records, return an empty df with expected columns
    if not records:
        return pd.DataFrame(columns=["month", "pokemon", "mentions", "pos_share", "neg_share"])

    # build a small dataframe to count sentiments per (month, pokemon)
    tmp = pd.DataFrame(records, columns=["month", "pokemon", "sentiment"])
    counts = tmp.groupby(["month", "pokemon"])["sentiment"].value_counts().unstack(fill_value=0).reset_index()
    # make sure all sentiment columns exist
    for col in ["positive", "negative", "neutral"]:
        if col not in counts.columns:
            counts[col] = 0
    # total mentions is sum across sentiments
    counts["mentions"] = counts[["positive", "negative", "neutral"]].sum(axis=1)
    # shares 
    counts["pos_share"] = counts["positive"] / counts["mentions"].replace(0, np.nan)
    counts["neg_share"] = counts["negative"] / counts["mentions"].replace(0, np.nan)
    # return table for plotting
    return counts[["month", "pokemon", "mentions", "pos_share", "neg_share"]]


def main():
    out = PATHS["out_dir"]  # output directory 
    os.makedirs(out, exist_ok=True)  # create it if it doesn't exist

    # Load data
    df22 = pd.read_csv(PATHS["df22"])  # 2022 dataset
    df24 = pd.read_csv(PATHS["df24"])  # 2024 dataset

    # Normalize datetime; clean price 
    df22 = ensure_datetime(df22, "created_date")
    df24 = ensure_datetime(df24, "created_date")

    # only compute price 
    if "price" in df22.columns:
        df22["price_clean"] = df22["price"].apply(clean_price)

    # Build meta tables for visuals 
    meta22 = monthly_meta_for_visuals(df22)
    meta24 = monthly_meta_for_visuals(df24)

    # Sentiment distribution (2022 vs 2024) 
    # choose which column has sentiment
    sent_col22 = "sentiment_label" if "sentiment_label" in df22.columns else "sentiment"
    sent_col24 = "sentiment_label" if "sentiment_label" in df24.columns else "sentiment"

    # count occurrences of each sentiment in both datasets
    sent22 = df22.get(sent_col22, pd.Series(dtype=str)).value_counts()
    sent24 = df24.get(sent_col24, pd.Series(dtype=str)).value_counts()

    labels = ["negative", "neutral", "positive"]  # fixed order for plotting
    # pull counts from value_counts with defaults to 0
    y22 = [sent22.get(k, 0) for k in labels]
    y24 = [sent24.get(k, 0) for k in labels]

    # side-by-side bar chart
    plt.figure(figsize=(7,5), dpi=150)
    x = np.arange(len(labels))
    width = 0.35  # width of each bar
    plt.bar(x - width/2, y22, width, label="2022")
    plt.bar(x + width/2, y24, width, label="2024")
    plt.xticks(x, labels)
    plt.ylabel("Count")
    plt.title("Sentiment label counts by year")
    plt.legend()
    plt.tight_layout()
    plt.savefig(os.path.join(out, "sentiment_distribution.png"))
    plt.close()

    # ---------------- Monthly sentiment trendlines ----------------
    def monthly_sentiment(df: pd.DataFrame) -> pd.Series:
        # pick sentiment column available
        col = "sentiment_label" if "sentiment_label" in df.columns else "sentiment"
        # if missing required cols, return empty series
        if col not in df.columns or "created_date" not in df.columns:
            return pd.Series(dtype=float)
        # map labels to numeric scores for averaging
        mapping = {"positive": 1, "neutral": 0, "negative": -1}
        tmp = df[["created_date", col]].dropna().copy()
        tmp["score"] = tmp[col].map(mapping)
        # resample monthly on the date column and average scores
        return tmp.resample("M", on="created_date")["score"].mean()

    # compute monthly series for each year
    m22 = monthly_sentiment(df22)
    m24 = monthly_sentiment(df24)

    # line plot of monthly average sentiment
    plt.figure(figsize=(9,4), dpi=150)
    if len(m22):
        plt.plot(m22.index, m22.values, label="2022")
    if len(m24):
        plt.plot(m24.index, m24.values, label="2024")
    plt.axhline(0, linestyle="--", linewidth=1)  # reference line at neutral
    plt.title("Average sentiment over time (monthly)")
    plt.ylabel("Mean sentiment (-1..1)")
    plt.legend()
    plt.tight_layout()
    plt.savefig(os.path.join(out, "montly_sentiment.png"))  # note: filename has a typo kept as-is
    plt.close()

    # Entity bars (Top 10 Pokémon: 2022, 2024, and merged) 
    def count_pokemon(df: pd.DataFrame) -> Counter:
        names = []  # list of all extracted pokémon names across rows
        if "entities" in df.columns:
            for s in df["entities"].dropna():
                names.extend(extract_pokemon_entities(s))
        return Counter(names)  # counts per name

    # count entities for both datasets
    cnt22 = count_pokemon(df22)
    cnt24 = count_pokemon(df24)

    def barh_top(counter: Counter, title: str, path: str, k: int = 10):
        # take top-k, make a small df, reverse for nicer barh order
        dfc = pd.DataFrame(counter.most_common(k), columns=["pokemon", "mentions"]).set_index("pokemon").iloc[::-1]
        plt.figure(figsize=(7,6), dpi=150)
        dfc["mentions"].plot(kind="barh")
        plt.title(title)
        plt.xlabel("Mentions")
        plt.tight_layout()
        plt.savefig(path)
        plt.close()

    # create bar charts for each year and combined
    barh_top(cnt22, "Top 10 Pokémon Entities (2022)", os.path.join(out, "top10_2022.png"))
    barh_top(cnt24, "Top 10 Pokémon Entities (2024)", os.path.join(out, "top10_2024.png"))

    combined = cnt22 + cnt24  # merges counters by adding counts
    barh_top(combined, "Top 10 Pokémon Entities (Combined 2022+2024)", os.path.join(out, "entities.png"))

    #  Card set mentions  
    def count_sets(df: pd.DataFrame) -> Counter:
        names = []  # card set names
        if "entities" in df.columns:
            for s in df["entities"].dropna():
                names.extend(extract_set_entities(s))
        return Counter(names)

    # count set mentions across both datasets
    set22 = count_sets(df22)
    set24 = count_sets(df24)
    set_all = set22 + set24
    if set_all:
        # plot combined top sets 
        barh_top(set_all, "Top 10 Pokémon Card Sets (Combined)", os.path.join(out, "sets.png"))
    else:
        # write a small note incase none are found
        with open(os.path.join(out, "sets_README.txt"), "w") as f:
            f.write("No <POKE_SET> tags found; 'sets.png' not generated.\n")

    #  Export meta table 
    meta22_vis_path = os.path.join(out, "meta_information_table_2022_visuals_only.csv")
    meta22.sort_values(["pokemon", "month"]).to_csv(meta22_vis_path, index=False)

    # simple completion message with absolute path
    print("Visualizations complete. Outputs written to:", os.path.abspath(out))


if __name__ == "__main__":
    main()  # run the script when executed directly
