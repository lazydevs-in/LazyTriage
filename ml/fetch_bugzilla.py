"""Fetch Mozilla Core bugs (+ descriptions) from the public BMO REST API.

python ml/fetch_bugzilla.py [SINCE=2025-01-01] [MAX_BUGS=60000]
Safe to re-run: pages are checkpointed in data/raw/bugzilla_parts/ and it resumes after the last saved id.
"""
import sys, time
from pathlib import Path

import httpx
import pandas as pd

API = "https://bugzilla.mozilla.org/rest/bug"
FIELDS = "id,summary,description,severity,creation_time,dupe_of,resolution,component"
PAGE = 5000  # server max is 10000; 5000 is ~16 MB / ~9 s per request
PAUSE = 1.0  # seconds between requests
OUT = Path("data/raw/bugzilla_core.parquet")
PARTS = Path("data/raw/bugzilla_parts")

client = httpx.Client(timeout=180, headers={"User-Agent": "lazytriage-dataset/0.1 (github.com/lazydevs-in/LazyTriage)"})

def get(params):
    for attempt in range(5):
        try:
            r = client.get(API, params=params)
            if r.status_code not in (429, 500, 502, 503, 504):
                r.raise_for_status()
                time.sleep(PAUSE)
                return r.json()["bugs"]
            wait = int(r.headers.get("retry-after", 0))
        except httpx.TransportError:
            wait = 0
        time.sleep(wait or 2 ** (attempt + 2))
    raise RuntimeError(f"giving up on {params}")

def to_df(bugs):
    df = pd.DataFrame(bugs, columns=FIELDS.split(","))
    df = df.rename(columns={"creation_time": "created"})
    df["created"] = pd.to_datetime(df["created"])
    df["dupe_of"] = df["dupe_of"].astype("Int64")
    return df

def main(since="2025-01-01", max_bugs=60000):
    PARTS.mkdir(parents=True, exist_ok=True)
    parts = sorted(PARTS.glob("core_*.parquet"))
    done = pd.concat(map(pd.read_parquet, parts)) if parts else to_df([])
    last_id = int(done["id"].max()) if len(done) else 0
    while len(done) < max_bugs:
        bugs = get({"product": "Core", "creation_time": since, "f1": "bug_id", "o1": "greaterthan", "v1": last_id,
                    "order": "bug_id", "limit": min(PAGE, max_bugs - len(done)), "include_fields": FIELDS})
        if not bugs:
            break
        page = to_df(bugs)
        page.to_parquet(PARTS / f"core_{last_id:08d}.parquet", index=False)
        done, last_id = pd.concat([done, page]), int(page["id"].max())
        print(f"{len(done)} bugs, last id {last_id}, last created {page['created'].max():%Y-%m-%d}", flush=True)

    # originals of duplicates (any product/date), repeated so chains of duplicates resolve too
    allbugs = done
    while missing := sorted(set(allbugs["dupe_of"].dropna().astype(int)) - set(allbugs["id"])):
        extra = [b for i in range(0, len(missing), 500)
                 for b in get({"id": ",".join(map(str, missing[i:i + 500])), "include_fields": FIELDS})]
        print(f"fetched {len(extra)}/{len(missing)} missing originals", flush=True)
        if not extra:
            break
        allbugs = pd.concat([allbugs, to_df(extra)])

    allbugs = allbugs.drop_duplicates("id").sort_values("id")
    allbugs.to_parquet(OUT, index=False)
    print(f"saved {len(allbugs)} rows to {OUT}")

if __name__ == "__main__":
    main(*(sys.argv[1:2] or ["2025-01-01"]), *map(int, sys.argv[2:3]))