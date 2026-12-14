"""Fast, cached data retrieval shared by both tools.

Speed-ups compared with the old per-page code:
* Works are requested 50 at a time (one OpenAlex list call per 50 DOIs or references)
  instead of one call per item, and batches run in parallel.
* Missing author countries are looked up 50 authors per call instead of one per author.
* Only the fields the tool uses are downloaded (`select=`), which makes responses much smaller.
* Results are cached for a day, so reruns (ticking a box, clicking the map, downloading the CSV)
  and repeat searches don't hit the API again.
* The World Bank ranking table is built once and cached instead of on every search.

OpenAlex has required an API key since February 2026. Without one the tool still works:
batch (list) calls use up a small daily budget, and once OpenAlex says it is spent the tool
switches to single lookups, which are free but slower (about 10 a second). A free key
(openalex.org/settings/api) keeps the fast batch calls going: add it to the app's secrets as
OPENALEX_API_KEY = "..." or set it as an environment variable of the same name.
"""
import os
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd
import requests
import streamlit as st

API = "https://api.openalex.org"
BATCH_SIZE = 50          # OpenAlex allows up to 50 values in one OR filter
MAX_WORKERS = 8
WORK_FIELDS = "id,doi,title,authorships,referenced_works,referenced_works_count"
AUTHOR_FIELDS = "id,affiliations"
CACHE_TTL = 60 * 60 * 24


def _api_key():
    try:
        key = st.secrets.get("OPENALEX_API_KEY")
    except Exception:  # no secrets file
        key = None
    return key or os.environ.get("OPENALEX_API_KEY")


def _params(**extra):
    params = {k: v for k, v in extra.items() if v is not None}
    key = _api_key()
    if key:
        params["api_key"] = key
    return params


# Set when OpenAlex says today's budget is spent: until then, skip batch (list) calls,
# which cost budget, and use single lookups, which don't.
_budget_spent_until = 0.0
BUDGET_SPENT = object()
FAILED = object()


def budget_spent():
    return time.time() < _budget_spent_until


def _get_json(session, url, params, retries=4):
    """GET with retries on per-second limits, server errors and timeouts.
    Returns the JSON, None if OpenAlex doesn't have it, FAILED, or BUDGET_SPENT."""
    global _budget_spent_until
    for attempt in range(retries):
        try:
            r = session.get(url, params=params, timeout=20)
        except requests.RequestException:
            time.sleep(1.5 * (attempt + 1))
            continue
        if r.status_code == 200:
            return r.json()
        if r.status_code == 404:
            return None
        if r.status_code == 429 and "daily_budget" in r.text:
            # No point retrying: the budget resets at midnight UTC
            reset = r.headers.get("X-RateLimit-Reset", "")
            _budget_spent_until = time.time() + (float(reset) if reset.replace(".", "", 1).isdigit() else 3600)
            return BUDGET_SPENT
        if r.status_code in (429, 500, 502, 503, 504):
            wait = r.headers.get("Retry-After", "")
            time.sleep(float(wait) if wait.replace(".", "", 1).isdigit() else 1.5 * (attempt + 1))
            continue
        return FAILED
    return FAILED


def _session():
    s = requests.Session()
    s.headers.update({"User-Agent": "Geographic Bias Tool (Imperial College London)"})
    adapter = requests.adapters.HTTPAdapter(pool_connections=MAX_WORKERS, pool_maxsize=MAX_WORKERS)
    s.mount("https://", adapter)
    return s


def _chunks(items, n):
    return [items[i:i + n] for i in range(0, len(items), n)]


# ── DOIs ────────────────────────────────────────────────────────────────────────

def clean_doi(doi):
    """Lower-case bare DOI ('10.xxxx/...'), whatever prefix it was pasted with."""
    if doi is None or (isinstance(doi, float) and np.isnan(doi)):
        return ""
    d = str(doi).strip()
    for prefix in ("https://doi.org/", "http://doi.org/", "https://dx.doi.org/", "http://dx.doi.org/",
                   "doi.org/", "doi:", "DOI:"):
        if d.lower().startswith(prefix.lower()):
            d = d[len(prefix):]
    return d.strip().lower()


def _doi_of(work):
    return clean_doi(work.get("doi") or "")


def _short_id(openalex_id):
    """'https://api.openalex.org/W123' or 'https://openalex.org/W123' -> 'W123'."""
    return str(openalex_id).rstrip("/").rsplit("/", 1)[-1]


def _batched(list_url, single_url, filter_name, ids, fields, key_of):
    """Look ids up 50 per list call, in parallel. Ids whose batch fails, or all of them once
    today's budget is spent, are looked up one by one instead (single lookups are free).
    Returns ({id: record}, complete); complete is False if any lookup failed."""
    found, retry, complete = {}, [], True
    with _session() as session:
        def run_batch(batch):
            if budget_spent():
                return None, batch
            data = _get_json(session, list_url,
                             _params(filter=f"{filter_name}:" + "|".join(batch), select=fields,
                                     **{"per-page": BATCH_SIZE}))
            if not isinstance(data, dict):
                return None, batch
            return data.get("results", []), batch

        def run_single(i):
            return i, _get_json(session, single_url(i), _params(select=fields))

        with ThreadPoolExecutor(MAX_WORKERS) as pool:
            for results, batch in pool.map(run_batch, _chunks(ids, BATCH_SIZE)):
                if results is None:
                    retry.extend(batch)
                    continue
                for rec in results:
                    found[key_of(rec)] = rec
            for i, rec in pool.map(run_single, retry):
                if isinstance(rec, dict):
                    found[i] = rec
                elif rec is not None:          # failed, not merely missing from OpenAlex
                    complete = False
    return found, complete


def _cached(fn):
    """Cache fn for a day, but drop the entry again if some lookups failed,
    so the next search retries them instead of reusing a partial result."""
    cached = st.cache_data(ttl=CACHE_TTL, show_spinner=False, max_entries=200)(fn)

    def wrapper(ids):
        found, complete = cached(ids)
        if not complete:
            cached.clear(ids)
        return found
    wrapper.__doc__ = fn.__doc__
    return wrapper


@_cached
def fetch_works_by_doi(dois):
    """dois: tuple of cleaned DOIs. Returns {doi: work} for those OpenAlex knows."""
    dois = [d for d in dict.fromkeys(dois) if d]
    # A comma or pipe inside a DOI would break the OR filter, so those go one by one
    batchable = [d for d in dois if "," not in d and "|" not in d]
    odd = [d for d in dois if "," in d or "|" in d]
    found, complete = _batched(f"{API}/works", lambda d: f"{API}/works/doi:{d}", "doi",
                               batchable, WORK_FIELDS, _doi_of)
    if odd:
        with _session() as session:
            for d in odd:
                w = _get_json(session, f"{API}/works/doi:{d}", _params(select=WORK_FIELDS))
                if isinstance(w, dict):
                    found[d] = w
                elif w is not None:
                    complete = False
    return found, complete


@_cached
def _fetch_single_work(doi):
    with _session() as session:
        w = _get_json(session, f"{API}/works/doi:{doi}", _params(select=WORK_FIELDS))
    return (w if isinstance(w, dict) else None), w is None or isinstance(w, dict)


def fetch_work_by_doi(doi):
    """One work by DOI, with a single lookup (free against the OpenAlex budget)."""
    return _fetch_single_work(doi)


@_cached
def fetch_works_by_id(ids):
    """ids: tuple of OpenAlex work ids (any form). Returns {'W123': work}."""
    short = list(dict.fromkeys(_short_id(i) for i in ids if i))
    return _batched(f"{API}/works", lambda w: f"{API}/works/{w}", "openalex",
                    short, WORK_FIELDS, lambda w: _short_id(w["id"]))


def _country_of(author):
    affs = (author or {}).get("affiliations") or []
    if affs:
        return (affs[0].get("institution") or {}).get("country_code")
    return None


@_cached
def _fetch_authors(ids):
    return _batched(f"{API}/authors", lambda a: f"{API}/authors/{a}", "openalex",
                    list(ids), AUTHOR_FIELDS, lambda a: _short_id(a["id"]))


def fetch_author_countries(author_ids):
    """author_ids: tuple of OpenAlex author ids (any form).
    Returns {'A123': country code or None}, taken from the author's first listed affiliation
    (the same rule the tool has always used)."""
    short = tuple(dict.fromkeys(_short_id(a) for a in author_ids if a))
    authors = _fetch_authors(short)
    return {a: _country_of(authors.get(a)) for a in short}


def authorship_rows(work, key):
    """One row per author × country of a work, in the layout both tools use."""
    authorships = work.get("authorships") or []
    rows = []
    for author in authorships:
        codes = author.get("countries") or []
        source = "article page"
        if not codes:
            codes = [""]
            source = "author profile page"
        for code in codes:
            rows.append({
                **key,
                "title": work.get("title") or "",
                "author_position": author.get("author_position", ""),
                "author_name": (author.get("author") or {}).get("display_name", ""),
                "author_id": (author.get("author") or {}).get("id", ""),
                "Country Code 2": code,
                "source": source,
                "author_count": len(authorships),
            })
    return rows


def fill_missing_countries(df_authorships, exclude_author_profile_page):
    """Clean country codes; unless excluded, look up missing ones on author profiles (batched)."""
    df = df_authorships.copy()
    df["Country Code 2"] = df["Country Code 2"].astype("string").str.strip().replace("", pd.NA)
    df = df.drop_duplicates()
    # Kept for the CSV/notes: author ids as API links, as before
    df["author_id"] = df["author_id"].apply(lambda x: x.replace("https://", "https://api.") if x else x)

    if not exclude_author_profile_page:
        missing = df["Country Code 2"].isna() & df["author_id"].fillna("").ne("")
        ids = tuple(sorted(df.loc[missing, "author_id"].unique()))
        if ids:
            countries = fetch_author_countries(ids)
            df.loc[missing, "Country Code 2"] = df.loc[missing, "author_id"].map(
                lambda a: countries.get(_short_id(a)))

    df["Country Code 2"] = (df["Country Code 2"].fillna("No country info")
                            .replace({"TW": "CN", "RE": "FR"}).astype(object))
    return df


# ── World Bank ranks ────────────────────────────────────────────────────────────

@st.cache_data(show_spinner=False)
def load_country_ranks():
    """Countries ranked by latest GNI per capita (poorest = 1), with income levels.
    Built from the two bundled World Bank files; computed once per server process."""
    df_countries = pd.read_csv("world_bank_api_results.csv")
    df = pd.read_csv("API_NY.GNP.PCAP.CD_DS2_en_csv_v2_1519779.csv", skiprows=4, delimiter=",")
    df = df.drop(columns=["Indicator Name", "Indicator Code"])
    df_melted = df.melt(id_vars=["Country Name", "Country Code"], var_name="Year", value_name="GNI")
    df_melted = df_melted.rename(columns={"Country Code": "Country Code 3"})
    df_melted = df_melted.dropna(subset=["GNI"])
    df_melted["Year"] = df_melted["Year"].astype(int)
    df_sorted = df_melted.sort_values(by=["Country Name", "Year"], ascending=[True, False])
    df_most_recent = df_sorted.drop_duplicates(subset=["Country Name"])
    df_result = df_most_recent[["Country Name", "Country Code 3", "Year", "GNI"]].reset_index(drop=True)
    df_result = pd.merge(df_result, df_countries, on="Country Code 3", how="left")
    df_result = df_result[df_result["incomeLevel"] != "Aggregates"].reset_index(drop=True)
    df_result = df_result.sort_values(by="GNI", ascending=True).reset_index(drop=True)
    df_result.index = df_result.index + 1
    df_result = df_result.rename_axis("Rank").reset_index()
    new_row = pd.DataFrame([{
        "Rank": np.nan, "Country Name": "No country info", "Country Code 3": "No country info",
        "Year": 2023, "GNI": np.nan, "Country Code 2": "No country info",
        "name": "No country info", "incomeLevel": "No country info",
    }])
    return pd.concat([df_result, new_row], ignore_index=True)
