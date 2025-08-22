#!/usr/bin/env python3
"""
Reddit API harvester for r/pokeinvesting: posts + comments from 2020-01-01 to today.

Key features:
- Official Reddit API (OAuth2) with hardcoded credentials below (password grant).
- Month-by-month harvesting to avoid search truncation.
- Primary search path (cloudsearch timestamp window).
- Robust fallbacks:
  * Anchor-based /new crawl per-month to avoid the 1,000-item pagination wall.
  * Per-post comment hydration when comment search returns nothing.
Outputs:
  - pokeinvesting_posts_2020_to_today.jsonl
  - pokeinvesting_comments_2020_to_today.jsonl
"""

import os
import sys
import time
import json
import logging
import datetime as dt
from typing import Dict, List, Tuple, Optional
import requests

# ==================== YOUR CREDENTIALS (HARDCODED) ====================
CLIENT_ID = "eTC05w4k1IQPUMN_Levepg"
CLIENT_SECRET = ""
USERNAME = "TheMajesticOwly"
PASSWORD = ""   # <-- put your actual Reddit password here
USER_AGENT = "PokemonSentiment/1.0 by u/TheMajesticOwly"
# ======================================================================

# -------- Config --------
SUBREDDIT = "PokeInvesting"         # case-insensitive; use your target subreddit
START_DATE = dt.date(2025, 7, 1)    # inclusive,  
END_DATE = dt.date(2025, 8, 22)        # inclusive to end of day

REQUESTS_PER_MINUTE_BUDGET = 55     # keep < 60/min
PAGE_LIMIT = 100                    # Reddit max page size
SLEEP_BETWEEN_CALLS = 60.0 / REQUESTS_PER_MINUTE_BUDGET

POSTS_OUT = "pokeinvesting_posts_2020_to_today.jsonl"
COMMENTS_OUT = "pokeinvesting_comments_2020_to_today.jsonl"

# Fields to keep (compact and useful)
POST_FIELDS = [
    "id", "created_utc", "title", "selftext", "author", "name", "permalink",
    "url", "subreddit", "subreddit_id", "is_self", "link_flair_text",
    "ups", "downs", "score", "upvote_ratio", "num_comments", "over_18",
    "stickied", "locked", "spoiler", "removed_by_category", "distinguished"
]
COMMENT_FIELDS = [
    "id", "created_utc", "author", "name", "subreddit", "subreddit_id",
    "link_id", "parent_id", "permalink", "body", "ups", "downs", "score",
    "controversiality", "distinguished", "stickied", "locked",
    "collapsed_because_crowd_control"
]

# -------- Auth --------
def get_access_token() -> str:
    auth = requests.auth.HTTPBasicAuth(CLIENT_ID, CLIENT_SECRET)
    data = {"grant_type": "password", "username": USERNAME, "password": PASSWORD}
    headers = {"User-Agent": USER_AGENT}
    resp = requests.post(
        "https://www.reddit.com/api/v1/access_token",
        auth=auth,
        data=data,
        headers=headers,
        timeout=30,
    )
    if resp.status_code != 200:
        raise RuntimeError(f"Auth failed: {resp.status_code} {resp.text}")
    return resp.json()["access_token"]

def api_session() -> requests.Session:
    token = get_access_token()
    sess = requests.Session()
    sess.headers.update({"Authorization": f"bearer {token}", "User-Agent": USER_AGENT})
    return sess

# -------- Helpers --------
def month_range(start_date: dt.date, end_date: dt.date) -> List[Tuple[int, int]]:
    """Return list of (start_ts, end_ts) per month in UTC epoch seconds."""
    cur = start_date.replace(day=1)
    # last day of end month
    next_month = (end_date.replace(day=1) + dt.timedelta(days=32)).replace(day=1)
    last_day = next_month - dt.timedelta(days=1)

    out = []
    while cur <= last_day:
        m_start = dt.datetime(cur.year, cur.month, 1, 0, 0, 0, tzinfo=dt.timezone.utc)
        nm = (cur.replace(day=28) + dt.timedelta(days=4)).replace(day=1)  # next month (date)
        m_end = dt.datetime(nm.year, nm.month, 1, 0, 0, 0, tzinfo=dt.timezone.utc) - dt.timedelta(seconds=1)
        # clip last window to end_date 23:59:59
        if m_end.date() > end_date:
            m_end = dt.datetime(end_date.year, end_date.month, end_date.day, 23, 59, 59, tzinfo=dt.timezone.utc)
        out.append((int(m_start.timestamp()), int(m_end.timestamp())))
        cur = nm  # nm is already a date
    return out

def safe_request(sess: requests.Session, url: str, params: Dict, max_retries: int = 5) -> requests.Response:
    backoff = 2.0
    for _ in range(max_retries):
        resp = sess.get(url, params=params, timeout=60)
        if resp.status_code == 200:
            return resp
        if resp.status_code in (429, 500, 502, 503, 504):
            time.sleep(backoff)
            backoff = min(backoff * 1.8, 60)
            continue
        raise RuntimeError(f"Request failed: {resp.status_code} {resp.text}")
    raise RuntimeError(f"Request failed after retries: {resp.status_code} {resp.text}")

def prune_fields(d: Dict, keep: List[str]) -> Dict:
    return {k: d.get(k) for k in keep}

def write_jsonl(path: str, rows: List[Dict]):
    if not rows:
        return
    with open(path, "a", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

# -------- Search + Listing helpers --------
def fetch_chunk(sess: requests.Session, subreddit: str, start_ts: int, end_ts: int, kind: str) -> List[Dict]:
    """
    Try Reddit search first (cloudsearch timestamp). Caller handles pagination.
    """
    assert kind in ("link", "comment")
    url = f"https://oauth.reddit.com/r/{subreddit}/search"
    params = {
        "q": f"timestamp:{start_ts}..{end_ts}",
        "restrict_sr": "true",
        "include_over_18": "on",
        "sort": "new",
        "limit": str(PAGE_LIMIT),
        "syntax": "cloudsearch",
        "type": kind,  # 'link' or 'comment'
    }
    resp = safe_request(sess, url, params)
    children = resp.json().get("data", {}).get("children", [])
    return [c.get("data", {}) for c in children]

def list_posts_new(sess: requests.Session, subreddit: str, after_fullname: Optional[str] = None, limit: int = PAGE_LIMIT):
    """List posts from /new (most recent first). Use 'after' for pagination."""
    url = f"https://oauth.reddit.com/r/{subreddit}/new"
    params = {"limit": str(limit)}
    if after_fullname:
        params["after"] = after_fullname
    resp = safe_request(sess, url, params)
    data = resp.json().get("data", {})
    children = data.get("children", [])
    after = data.get("after")
    posts = [c.get("data", {}) for c in children]
    return posts, after

def list_posts_new_from_anchor(sess: requests.Session, subreddit: str, anchor_fullname: str, limit: int = PAGE_LIMIT):
    """
    Start /new listing AFTER a specific anchor (the newest post at/before end_ts).
    Pages older content efficiently for the target month.
    """
    url = f"https://oauth.reddit.com/r/{subreddit}/new"
    params = {"limit": str(limit), "after": anchor_fullname}
    resp = safe_request(sess, url, params)
    data = resp.json().get("data", {})
    children = data.get("children", [])
    after = data.get("after")
    posts = [c.get("data", {}) for c in children]
    return posts, after

def get_anchor_post_at_or_before(sess: requests.Session, subreddit: str, end_ts: int) -> Optional[str]:
    """
    Find the newest submission (t3 fullname) with created_utc <= end_ts.
    Returns its fullname (e.g., 't3_abcdef') or None if not found.
    """
    url = f"https://oauth.reddit.com/r/{subreddit}/search"
    params = {
        "q": f"timestamp:0..{end_ts}",
        "restrict_sr": "true",
        "include_over_18": "on",
        "sort": "new",
        "limit": "1",
        "syntax": "cloudsearch",
        "type": "link",
    }
    resp = safe_request(sess, url, params)
    children = resp.json().get("data", {}).get("children", [])
    if not children:
        return None
    last = children[0].get("data", {})
    fullname = last.get("name")
    return fullname if fullname and fullname.startswith("t3_") else None

def get_post_comments(sess: requests.Session, subreddit: str, post_id: str, depth: int = 4, limit: int = 500) -> List[Dict]:
    """
    Fetch comments for a post via /comments/{id}. Walk the returned tree.
    Note: Does not call api/morechildren; huge threads may be partial but sufficient for most research.
    """
    url = f"https://oauth.reddit.com/r/{subreddit}/comments/{post_id}"
    params = {"limit": str(limit), "depth": str(depth), "sort": "new"}
    resp = safe_request(sess, url, params)
    data = resp.json()
    if not isinstance(data, list) or len(data) < 2:
        return []
    comments_listing = data[1]
    items: List[Dict] = []

    def walk(node):
        if not node:
            return
        kind = node.get("kind")
        d = node.get("data", {})
        if kind == "t1":  # comment
            items.append(d)
            replies = d.get("replies")
            if isinstance(replies, dict):
                for child in replies.get("data", {}).get("children", []):
                    walk(child)
        elif kind == "Listing":
            for child in d.get("children", []):
                walk(child)

    walk(comments_listing)
    return items

# -------- Search-first + Anchor fallback --------
def fetch_all_for_window(sess: requests.Session, subreddit: str, start_ts: int, end_ts: int, kind: str) -> List[Dict]:
    """
    Primary: search-based pagination by shrinking 'end_ts'.
    Fallback for posts: anchor-based /new crawl (avoids 1,000-item cap).
    """
    results: List[Dict] = []
    seen = set()
    current_end = end_ts

    # --- Search pagination (works when cloudsearch cooperates) ---
    while True:
        batch = fetch_chunk(sess, subreddit, start_ts, current_end, kind)
        if not batch:
            break
        oldest = None
        new_items = []
        for item in batch:
            iid = item.get("id")
            if not iid or iid in seen:
                continue
            seen.add(iid)
            new_items.append(item)
            cu = item.get("created_utc")
            if isinstance(cu, (int, float)):
                cu = int(cu)
                if oldest is None or cu < oldest:
                    oldest = cu
        if not new_items:
            break
        results.extend(new_items)
        if oldest is None or oldest <= start_ts:
            break
        current_end = oldest - 1
        time.sleep(SLEEP_BETWEEN_CALLS)

    # --- Fallback for posts: anchor-based /new crawl ---
    if not results and kind == "link":
        anchor = get_anchor_post_at_or_before(sess, subreddit, end_ts)
        if not anchor:
            # As a last resort, global /new walk (may hit 1,000 ceiling)
            after = None
            while True:
                posts, after = list_posts_new(sess, subreddit, after_fullname=after)
                if not posts:
                    break
                keep = []
                stop = False
                for p in posts:
                    cu = int(p.get("created_utc", 0))
                    if cu > end_ts:
                        continue
                    if cu < start_ts:
                        stop = True
                        break
                    pid = p.get("id")
                    if pid and pid not in seen:
                        seen.add(pid)
                        keep.append(p)
                results.extend(keep)
                if stop or not after:
                    break
                time.sleep(SLEEP_BETWEEN_CALLS)
        else:
            # Page starting just AFTER the anchor (which is <= end_ts), moving older
            after = anchor
            while True:
                posts, after = list_posts_new_from_anchor(sess, subreddit, anchor_fullname=after)
                if not posts:
                    break
                keep = []
                stop = False
                for p in posts:
                    cu = int(p.get("created_utc", 0))
                    if cu > end_ts:
                        continue
                    if cu < start_ts:
                        stop = True
                        break
                    pid = p.get("id")
                    if pid and pid not in seen:
                        seen.add(pid)
                        keep.append(p)
                results.extend(keep)
                if stop or not after:
                    break
                time.sleep(SLEEP_BETWEEN_CALLS)

    return results

# -------- Harvester --------
def harvest_subreddit(subreddit: str, start_date: dt.date, end_date: dt.date, out_posts: str, out_comments: str):
    logging.info("Authenticating…")
    sess = api_session()

    windows = month_range(start_date, end_date)
    logging.info(f"Harvesting r/{subreddit} across {len(windows)} month windows…")

    # Clear outputs if they exist
    for p in (out_posts, out_comments):
        if os.path.exists(p):
            os.remove(p)

    total_posts = 0
    total_comments = 0

    for (start_ts, end_ts) in windows:
        rng_str = f"{dt.datetime.utcfromtimestamp(start_ts):%Y-%m-%d} -> {dt.datetime.utcfromtimestamp(end_ts):%Y-%m-%d}"

        # ---- POSTS ----
        logging.info(f"[Posts] {rng_str}")
        posts = fetch_all_for_window(sess, subreddit, start_ts, end_ts, kind="link")
        if posts:
            write_jsonl(out_posts, [prune_fields(p, POST_FIELDS) for p in posts])
            total_posts += len(posts)
            logging.info(f"  Wrote {len(posts)} (total {total_posts})")
        else:
            logging.info("  No posts found in this window.")
        time.sleep(SLEEP_BETWEEN_CALLS)

        # ---- COMMENTS ----
        logging.info(f"[Comments] {rng_str}")
        comments = fetch_all_for_window(sess, subreddit, start_ts, end_ts, kind="comment")

        # Fallback: per-post comment fetch if search returned nothing
        if not comments and posts:
            post_ids_in_window = [
                p.get("id")
                for p in posts
                if p.get("created_utc") and start_ts <= int(p["created_utc"]) <= end_ts
            ]
            collected = []
            for pid in post_ids_in_window:
                if not pid:
                    continue
                citems = get_post_comments(sess, subreddit, pid, depth=4, limit=500)
                # filter strictly to window
                for c in citems:
                    cu = int(c.get("created_utc", 0))
                    if start_ts <= cu <= end_ts:
                        collected.append(c)
                time.sleep(SLEEP_BETWEEN_CALLS)
            comments = collected

        if comments:
            write_jsonl(out_comments, [prune_fields(c, COMMENT_FIELDS) for c in comments])
            total_comments += len(comments)
            logging.info(f"  Wrote {len(comments)} (total {total_comments})")
        else:
            logging.info("  No comments found in this window.")
        time.sleep(SLEEP_BETWEEN_CALLS)

    logging.info(f"Done. Posts: {total_posts}, Comments: {total_comments}")
    logging.info(f"Saved:\n  {out_posts}\n  {out_comments}")

# -------- Main --------
if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%H:%M:%S",
    )
    try:
        harvest_subreddit(SUBREDDIT, START_DATE, END_DATE, POSTS_OUT, COMMENTS_OUT)
    except Exception as e:
        logging.exception(f"Harvest failed: {e}")
        sys.exit(1)
