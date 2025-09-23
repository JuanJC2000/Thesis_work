import argparse, json, sys, time
import pandas as pd
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed
from requests.adapters import HTTPAdapter
from urllib3.util import Retry

# Default system prompt – tells the model how to behave
# Includes instructions and a few example comments with expected sentiment
DEFAULT_SYSTEM = (
    "You are a precise sentiment analysis classifier. "
    "You must return a single JSON object and nothing else. "
    "The label set is: ['negative','neutral','positive']. "
    "Infer sentiment strictly from the provided text. "
    "Return calibrated probabilities that sum to 1. "
    "If the text is empty or non-linguistic, return 'neutral' with probabilities near [0.33,0.34,0.33]."
    "### Examples:"

    "Comment: ""This Charizard looks amazing, the art is beautiful and prices keep climbing!"
    "Sentiment: Positive"

    "Comment: ""The new set is overpriced and feels like a cash grab."
    "Sentiment: Negative"

    "Comment: ""Looking to trade my Pikachu V card for something else."
    "Sentiment: Neutral"

    "Comment: ""Pulled an Umbreon from Evolving Skies, so happy right now!"
    "Sentiment: Positive"

    "Comment: ""Prices are dropping fast, it’s not a good time to buy."
    "Sentiment: Negative"

    "Comment: ""The card was released in 2001 as part of the Neo Genesis set."
    "Sentiment: Neutral"
)

# Instructions for formatting the model’s JSON response
JSON_INSTRUCTIONS = (
    "Return only valid minified JSON with keys: "
    "{\"label\": <'negative'|'neutral'|'positive'>, "
    "\"probabilities\": {\"negative\": float, \"neutral\": float, \"positive\": float}, "
    "\"explanation\": string}. "
    "Do not include markdown, backticks, or extra text. "
    "Probabilities must sum to 1 within rounding error."
)

# Template that wraps the text we want the model to classify
PROMPT_TEMPLATE = """{json_instructions}

Text:
\"\"\"\n{content}\n\"\"\"
"""

# Function to build the actual prompt for a piece of text
def make_prompt(text: str) -> str:
    # Cut text at 6000 chars so it doesn’t get too long, just as a failsafe
    return PROMPT_TEMPLATE.format(json_instructions=JSON_INSTRUCTIONS, content=text[:6000])

# Creates a session with retry logic so failed requests can be re-tried
def build_session(pool_maxsize: int = 16) -> requests.Session:
    s = requests.Session()
    retry = Retry(total=3, backoff_factor=0.3, status_forcelist=(429, 500, 502, 503, 504))
    adapter = HTTPAdapter(max_retries=retry, pool_connections=pool_maxsize, pool_maxsize=pool_maxsize)
    s.mount("http://", adapter)
    s.mount("https://", adapter)
    return s

# Handles the actual API call to Ollama and parses the result
def call_ollama(session, host, model, prompt, temperature=0.0, max_tokens=200, retries=5, timeout=120):
    url = f"{host.rstrip('/')}/api/generate"
    payload = {
        "model": model,
        "system": DEFAULT_SYSTEM,
        "prompt": prompt,
        "temperature": temperature,
        "options": {"num_predict": max_tokens},
        "stream": False
    }
    backoff = 1.0
    for attempt in range(retries):
        try:
            resp = session.post(url, json=payload, timeout=timeout)
            if resp.status_code == 200:
                data = resp.json()
                text = data.get("response", "").strip()
                try:
                    # Try to load the response as JSON directly
                    return json.loads(text)
                except Exception:
                    # If the text isn’t valid JSON, try to pull just the JSON portion
                    start, end = text.find("{"), text.rfind("}")
                    if start != -1 and end != -1 and end > start:
                        return json.loads(text[start:end+1])
                    raise
            else:
                raise RuntimeError(f"Ollama HTTP {resp.status_code}: {resp.text[:200]}")
        except Exception as e:
            # Exponential backoff if request fails, failsafe
            if attempt == retries - 1:
                raise
            time.sleep(backoff)
            backoff = min(backoff * 2, 30.0)

# Makes sure probability numbers sum to 1 
def normalize_probs(p):
    neg = float(p.get("negative", 0.0) or 0.0)
    neu = float(p.get("neutral", 0.0) or 0.0)
    pos = float(p.get("positive", 0.0) or 0.0)
    s = neg + neu + pos
    if s <= 0:
        # fallback default if something goes wrong
        return {"negative": 0.33, "neutral": 0.34, "positive": 0.33}
    return {"negative": neg/s, "neutral": neu/s, "positive": pos/s}

# Joins together multiple text columns (body, title, selftext) into one string #To note, 
# wasnt fully utilized in the end since submissions werent used. Could be refactored.
def join_text(row, cols):
    parts = []
    for c in cols:
        if c in row and isinstance(row[c], str) and row[c].strip():
            parts.append(row[c].strip())
    return "\n\n".join(parts)

def main():
    # Command line arguments for flexibility when running the script
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True, help="Input CSV (kept untouched)")
    ap.add_argument("--output", required=True, help="Output CSV with sentiment results")
    ap.add_argument("--text-cols", default="body,title,selftext", help="Comma-separated text columns")
    ap.add_argument("--host", default="http://localhost:11434")
    ap.add_argument("--model", default="llama3.2")
    ap.add_argument("--temperature", type=float, default=0.0)
    ap.add_argument("--max-tokens", type=int, default=200)
    ap.add_argument("--limit", type=int, default=0, help="Limit rows (0=all)")
    ap.add_argument("--workers", type=int, default=4, help="Parallel requests")
    args = ap.parse_args()

    # Read the input CSV
    df = pd.read_csv(args.input)
    # Split and check which of the requested text columns actually exist in the file
    text_cols = [c.strip() for c in args.text_cols.split(",") if c.strip()]
    have_cols = [c for c in text_cols if c in df.columns]
    if not have_cols:
        raise SystemExit(f"No usable text columns found in: {list(df.columns)}")

    n = len(df)
    limit = args.limit if args.limit > 0 else n
    session = build_session()

    # Function that processes a single row of text
    def work(idx, row):
        text = join_text(row, have_cols)
        if not text.strip():
            # If row has no text, return default neutral sentiment
            return {
                "sentiment_label": "neutral",
                "prob_negative": 0.33,
                "prob_neutral": 0.34,
                "prob_positive": 0.33,
                "sentiment_explanation": "Empty or non-linguistic content."
            }
        try:
            # Call Ollama and normalise the probabilities
            result = call_ollama(session, args.host, args.model, make_prompt(text), args.temperature, args.max_tokens)
            label = str(result.get("label", "neutral")).lower().strip()
            probs = normalize_probs(result.get("probabilities", {}))
            # If the label isn’t one of the valid ones, use the one with the highest probability
            if label not in {"negative","neutral","positive"}:
                label = max(probs, key=probs.get)
            return {
                "sentiment_label": label,
                "prob_negative": round(probs["negative"], 6),
                "prob_neutral": round(probs["neutral"], 6),
                "prob_positive": round(probs["positive"], 6),
                "sentiment_explanation": str(result.get("explanation", "")).strip()
            }
        except Exception as e:
            # In case of error, return a neutral result with explanation
            return {
                "sentiment_label": "neutral",
                "prob_negative": 0.33,
                "prob_neutral": 0.34,
                "prob_positive": 0.33,
                "sentiment_explanation": f"Error: {e}"
            }

    results = []
    if args.workers <= 1:
        # Sequential execution
        for idx, row in df.head(limit).iterrows():
            results.append(work(idx, row))
    else:
        # Multi-threaded execution for speed
        with ThreadPoolExecutor(max_workers=args.workers) as ex:
            futures = {ex.submit(work, idx, row): idx for idx, row in df.head(limit).iterrows()}
            for fut in as_completed(futures):
                results.append(fut.result())

    # Convert the results list into a DataFrame and join with original rows
    results_df = pd.DataFrame(results)
    df_out = df.head(limit).copy()
    for col in results_df.columns:
        df_out[col] = results_df[col]

    # Save the new CSV file 
    df_out.to_csv(args.output, index=False)
    print(f"Wrote {len(df_out)} rows with sentiment to {args.output}")

if __name__ == "__main__":
    main()
