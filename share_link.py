"""Shareable links to search results.

Short links (needs a database):  ?id=7a1a4224b5
    When the app has a NEON_DATABASE_URL secret, "Create share link" saves the search's
    DOIs in a small Postgres table under its ID, and opening ?id=... looks them up.
Long links (no database needed): ?q=<compressed DOIs>&id=...
    Used when no database is set up or it can't be reached. The DOIs travel in the link
    itself. Links of this kind that were already shared keep working either way.

The ID is a fingerprint of the search: the same DOIs (in any order) and setting always
give the same ID, so sharing the same search twice reuses the same link.
Opening a link re-runs the search with current OpenAlex data (from cache, if recent).
"""
import base64
import hashlib
import os
import re
import zlib

import streamlit as st

MAX_DECODED = 200_000          # bytes; far more than 500 DOIs, guards against bad links
APP_URL = "https://geographic-bias-tool.streamlit.app"
ID_PATTERN = re.compile(r"[0-9a-f]{10}")


# ── IDs and long links ──────────────────────────────────────────────────────────

def search_id(dois, exclude):
    """Short ID for a search: the same DOIs (in any order) and setting give the same ID."""
    text = "\n".join(sorted(dois)) + ("\nx" if exclude else "")
    return hashlib.sha256(text.encode()).hexdigest()[:10]


def encode_dois(dois):
    raw = "\n".join(dois).encode()
    return base64.urlsafe_b64encode(zlib.compress(raw, 9)).decode().rstrip("=")


def decode_dois(token):
    try:
        data = base64.urlsafe_b64decode(token + "=" * (-len(token) % 4))
        d = zlib.decompressobj()
        raw = d.decompress(data, MAX_DECODED)
        if d.unconsumed_tail:
            return None
        return [line for line in raw.decode().split("\n") if line.strip()]
    except Exception:
        return None


def long_link_params(dois, exclude):
    params = {"q": encode_dois(dois), "id": search_id(dois, exclude)}
    if exclude:
        params["x"] = "1"
    return params


# ── Database (Neon Postgres) ────────────────────────────────────────────────────

def _database_url():
    try:
        url = st.secrets.get("NEON_DATABASE_URL")
    except Exception:  # no secrets file
        url = None
    url = url or os.environ.get("NEON_DATABASE_URL")
    if not url:
        return None
    # Neon gives "postgresql://..."; SQLAlchemy needs to be told to use the psycopg driver
    return re.sub(r"^postgres(ql)?://", "postgresql+psycopg://", url.strip())


@st.cache_resource(show_spinner=False)
def _engine(url):
    from sqlalchemy import create_engine, text
    engine = create_engine(
        url,
        pool_size=2, max_overflow=3,
        pool_pre_ping=True,      # Neon closes idle connections when it scales to zero
        pool_recycle=240,
        connect_args={"connect_timeout": 10},
    )
    with engine.begin() as conn:
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS shared_searches (
                id               text PRIMARY KEY,
                dois             text NOT NULL,       -- one DOI per line
                n_dois           integer NOT NULL,
                exclude_profiles boolean NOT NULL DEFAULT false,
                created_at       timestamptz NOT NULL DEFAULT now(),
                last_opened      timestamptz,
                open_count       integer NOT NULL DEFAULT 0
            )"""))
    return engine


def database_available():
    return _database_url() is not None


def _get_engine():
    url = _database_url()
    if not url:
        return None
    try:
        return _engine(url)
    except Exception:
        _engine.clear()          # try again on the next call instead of caching the failure
        return None


def save_search(dois, exclude):
    """Store the search and return its ID, or None if the database can't be used."""
    from sqlalchemy import text
    engine = _get_engine()
    if engine is None:
        return None
    sid = search_id(dois, exclude)
    joined = "\n".join(sorted(dois))
    try:
        with engine.begin() as conn:
            conn.execute(text("""
                INSERT INTO shared_searches (id, dois, n_dois, exclude_profiles)
                VALUES (:id, :dois, :n, :x)
                ON CONFLICT (id) DO NOTHING"""),
                {"id": sid, "dois": joined, "n": len(dois), "x": exclude})
            stored = conn.execute(text("SELECT dois, exclude_profiles FROM shared_searches WHERE id = :id"),
                                  {"id": sid}).one_or_none()
    except Exception:
        return None
    # Two different searches with the same 10-character ID is all but impossible,
    # but if it happens, don't hand out a link to someone else's search
    if stored is None or stored[0] != joined or bool(stored[1]) != exclude:
        return None
    return sid


def load_search(sid):
    """(dois, exclude) for a stored ID; None if there's no such search;
    raises ConnectionError if the database can't be reached."""
    from sqlalchemy import text
    engine = _get_engine()
    if engine is None:
        raise ConnectionError("database unavailable")
    try:
        with engine.begin() as conn:
            row = conn.execute(text("""
                UPDATE shared_searches
                   SET last_opened = now(), open_count = open_count + 1
                 WHERE id = :id
             RETURNING dois, exclude_profiles"""), {"id": sid}).one_or_none()
    except Exception as e:
        raise ConnectionError(str(e))
    if row is None:
        return None
    return [d for d in row[0].split("\n") if d], bool(row[1])


# ── Page integration ────────────────────────────────────────────────────────────

def _saved_ids():
    return st.session_state.setdefault("_saved_share_ids", set())


def load_shared_search(text_key, exclude_key, extra_state=None):
    """On the first run of a session opened from a shared link, fill in the inputs
    and start the search. Shows a notice if the link can't be used."""
    flag = f"_shared_link_loaded_{text_key}"
    if st.session_state.get(flag):
        return
    st.session_state[flag] = True
    qp = st.query_params

    if "q" in qp:                                   # long link: DOIs are in the link
        dois = decode_dois(qp["q"])
        if not dois:
            st.warning("This shared link looks incomplete or damaged, so the search couldn't be "
                       "loaded. Ask for the link again, or enter the DOIs below.")
            return
        exclude = qp.get("x") == "1"
    elif "id" in qp:                                # short link: look the DOIs up
        sid = qp["id"].strip().lower()
        if not ID_PATTERN.fullmatch(sid):
            st.warning("This shared link isn't valid. Ask for the link again, or enter the DOIs below.")
            return
        try:
            found = load_search(sid)
        except ConnectionError:
            st.warning("Shared searches can't be loaded right now. Please try the link again "
                       "in a minute.")
            st.session_state[flag] = False          # retry on the next rerun
            return
        if found is None:
            st.warning(f"No shared search with the ID **{sid}** was found. Check the link, "
                       "or enter the DOIs below.")
            return
        dois, exclude = found
        _saved_ids().add(sid)
    else:
        return

    st.session_state[text_key] = "\n".join(dois)
    st.session_state[exclude_key] = exclude
    st.session_state["status_expanded"] = True       # run the search straight away
    for key, value in (extra_state or {}).items():
        st.session_state[key] = value


def _base_url(page_path):
    try:
        base = st.context.url.split("?")[0]
    except Exception:
        base = None
    return base or f"{APP_URL}/{page_path}"


def share_box(dois, exclude, page_path):
    """The "Share these results" block shown under the results."""
    sid = search_id(dois, exclude)
    base = _base_url(page_path)
    st.markdown("##### Share these results",
                help="Anyone with this link sees this search, re-run with the latest OpenAlex "
                     "data, so figures can change slightly if OpenAlex updates its records.")
    st.caption(f"Search ID: **{sid}** · {len(dois)} DOI{'s' if len(dois) != 1 else ''}"
               + (" · author profile pages excluded" if exclude else ""))

    if database_available():
        if sid in _saved_ids():
            st.query_params.from_dict({"id": sid})
            st.code(f"{base}?id={sid}", language=None)
            return
        # The address bar shouldn't keep pointing at a previous search
        if st.query_params.get("id") != sid:
            st.query_params.clear()
        if st.button("Create share link", icon=":material/link:", key=f"share_{sid}",
                     help="Saves this list of DOIs so the search can be opened from a short link."):
            with st.spinner("Creating link..."):
                saved = save_search(dois, exclude)
            if saved:
                _saved_ids().add(saved)
                st.query_params.from_dict({"id": saved})
                st.code(f"{base}?id={saved}", language=None)
                return
            st.caption("Short links aren't available right now, so here's a full link instead.")
        else:
            return

    # No database (or it failed): the long link carries the DOIs itself
    params = long_link_params(dois, exclude)
    st.query_params.from_dict(params)
    query = "&".join(f"{k}={v}" for k, v in params.items())
    st.code(f"{base}?{query}", language=None, wrap_lines=True)
