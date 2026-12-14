"""Shareable links to search results.

The search itself travels in the link, so no database is needed: the DOIs are compressed
into the `q` parameter, and the search re-runs (from cache, if recent) when the link opens.
Each search also gets a short ID (`id`), the same for the same DOIs and settings, so people
can tell which search they're looking at and refer to it.

    ?q=<compressed DOIs>&id=<search id>          (add &x=1 if author profile pages were excluded)
"""
import base64
import hashlib
import zlib

import streamlit as st

MAX_DECODED = 200_000          # bytes; far more than 500 DOIs, guards against bad links
APP_URL = "https://geographic-bias-tool.streamlit.app"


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


def link_params(dois, exclude):
    params = {"q": encode_dois(dois), "id": search_id(dois, exclude)}
    if exclude:
        params["x"] = "1"
    return params


def read_shared_search():
    """(dois, exclude, id) from the current page's link, or None if there isn't a valid one."""
    qp = st.query_params
    if "q" not in qp:
        return None
    dois = decode_dois(qp["q"])
    if not dois:
        return None
    exclude = qp.get("x") == "1"
    return dois, exclude, search_id(dois, exclude)


def load_shared_search(text_key, exclude_key, extra_state=None):
    """On the first run of a session opened from a shared link, pre-fill the inputs
    and start the search. Shows a notice if the link was damaged."""
    if st.session_state.get(f"_shared_link_loaded_{text_key}"):
        return
    st.session_state[f"_shared_link_loaded_{text_key}"] = True
    if "q" not in st.query_params:
        return
    shared = read_shared_search()
    if shared is None:
        st.warning("This shared link looks incomplete or damaged, so the search couldn't be "
                   "loaded. Ask for the link again, or enter the DOIs below.")
        return
    dois, exclude, _ = shared
    st.session_state[text_key] = "\n".join(dois)
    st.session_state[exclude_key] = exclude
    st.session_state["status_expanded"] = True       # run the search straight away
    for key, value in (extra_state or {}).items():
        st.session_state[key] = value


def share_box(dois, exclude, page_path):
    """Put the search in the address bar and show the link with a copy button."""
    params = link_params(dois, exclude)
    st.query_params.from_dict(params)
    try:
        base = st.context.url.split("?")[0]
    except Exception:
        base = None
    base = base or f"{APP_URL}/{page_path}"
    query = "&".join(f"{k}={v}" for k, v in params.items())
    st.markdown(f"##### Share these results",
                help="Anyone with this link sees this search, re-run with the latest OpenAlex "
                     "data, so figures can change slightly if OpenAlex updates its records.")
    st.caption(f"Search ID: **{params['id']}** · {len(dois)} DOI{'s' if len(dois) != 1 else ''}"
               + (" · author profile pages excluded" if exclude else ""))
    st.code(f"{base}?{query}", language=None, wrap_lines=True)
