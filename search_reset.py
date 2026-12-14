"""Reset button shared by both tools: clears the inputs, the results and the shared link."""
import streamlit as st


def _reset(keys):
    for key in keys:
        if key in st.session_state:
            if key in ("doi_input", "ref_doi_input"):
                st.session_state[key] = ""
            else:
                del st.session_state[key]
    st.session_state["status_expanded"] = False        # stop showing results
    # A new key gives the file uploader a fresh, empty box
    st.session_state["upload_nonce"] = st.session_state.get("upload_nonce", 0) + 1
    st.query_params.clear()                            # drop ?id= / ?q= from the address bar


def reset_button(keys):
    """keys: session-state keys of this page's inputs and result widgets to clear."""
    st.button("Reset", icon=":material/restart_alt:", on_click=_reset, args=(keys,),
              help="Clear the DOIs and the results, and start a new search.")


def uploader_key(base):
    return f"{base}_{st.session_state.get('upload_nonce', 0)}"
