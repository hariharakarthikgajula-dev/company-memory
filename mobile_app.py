"""Company Memory, mobile version: ask the five sample documents, or upload your own and ask about it.

Run locally:  streamlit run mobile_app.py
Needs two secrets (Streamlit Cloud: Settings -> Secrets; locally: .env or environment):
  GEMINI_API_KEY  your Gemini key
  APP_PASSCODE    the passcode the person you share it with will type
"""
import os

import streamlit as st

from kb.answer import Assistant
from kb.ingest import build_chunks
from kb.llm import get_llm
from kb.reader import markdown_to_chunks, read_pages

st.set_page_config(page_title="Company Memory", page_icon="📚", layout="centered")

STATUS = {"answered": "✅ **Answered from documents**",
          "partial": "🟡 **Partly answered**",
          "not_found": "⛔ **Not in the documents**"}
EXAMPLES = ["Which sound vendor did we use for the Jaipur event, and what did it cost?",
            "What is our policy on advance payments to new vendors?",
            "What is the current day rate for Stagecraft Lights?"]


def secret(name: str) -> str:
    try:
        return st.secrets.get(name, "") or os.environ.get(name, "")
    except Exception:                       # no secrets file when running locally
        return os.environ.get(name, "")


# ---------- passcode gate (no passcode set means nobody gets in) ----------
PASSCODE = secret("APP_PASSCODE")
if not st.session_state.get("ok"):
    st.title("📚 Company Memory")
    code = st.text_input("Passcode", type="password")
    if st.button("Enter", type="primary"):
        if PASSCODE and code == PASSCODE:
            st.session_state.ok = True
            st.rerun()
        st.error("That passcode isn't right." if PASSCODE else "The owner hasn't set a passcode yet.")
    st.stop()


@st.cache_resource
def base_chunks():
    return build_chunks()


@st.cache_resource
def llm():
    if secret("GEMINI_API_KEY"):
        os.environ["GEMINI_API_KEY"] = secret("GEMINI_API_KEY")
    return get_llm()


try:
    LLM = llm()
except RuntimeError:
    st.error("The owner hasn't added the GEMINI_API_KEY secret yet.")
    st.stop()

st.session_state.setdefault("uploads", [])     # list of (doc_id, filename, chunks, markdown)

st.title("📚 Company Memory")
st.caption("Answers only from the documents, with the source it used. "
           "If the answer isn't there, it says so instead of guessing.")

ask_tab, add_tab = st.tabs(["Ask", "Add a document"])

with add_tab:
    st.write("Upload a PDF or a photo of a page. Text PDFs are read directly; scans and photos are "
             "transcribed by Gemini (a few seconds a page). Then ask about it in **Ask**.")
    st.caption("Use sample or non-confidential files: scans and photos are sent to Google's Gemini to be read.")
    up = st.file_uploader("PDF or image", type=["pdf", "jpg", "jpeg", "png"])
    if up is not None and st.button("Read the document", type="primary"):
        doc_id = f"UPLOAD-{len(st.session_state.uploads) + 1}"
        bar = st.progress(0.0, text="Reading…")
        try:
            md, info = read_pages(LLM, up.name, up.getvalue(),
                                  on_page=lambda i, n: bar.progress((i - 1) / n, text=f"Reading page {i} of {n}…"))
        except Exception as e:
            print("reader error:", repr(e))
            bar.empty()
            st.error("Couldn't read that file. If the AI key is busy, wait a minute and try again.")
        else:
            bar.empty()
            chunks = markdown_to_chunks(md, doc_id, f"Uploaded: {up.name}")
            if not chunks:
                st.warning("No text was found in that file.")
            else:
                st.session_state.uploads.append((doc_id, up.name, chunks, md))
                st.success(f"Added **{up.name}** as **{doc_id}** ({info['pages']} page(s), {len(chunks)} passages). "
                           "Go to **Ask** and ask about it.")
                if info["total"] > info["pages"] or info["skipped_scans"]:
                    st.info("Only part of a long document was read, to stay within the free AI key's limits.")
    for doc_id, name, chunks, md in st.session_state.uploads:
        with st.expander(f"{doc_id} · {name}: what was read"):
            st.text(md[:6000])

with ask_tab:
    if st.session_state.uploads:
        st.caption("Searching the 5 sample documents plus: " +
                   ", ".join(f"{d} ({n})" for d, n, _, _ in st.session_state.uploads))
    q = st.text_area("Your question", placeholder="Ask about past events, vendors, policies, or your upload…",
                     height=80)
    if st.button("Ask", type="primary", use_container_width=True) and q.strip():
        chunks = base_chunks() + [c for _, _, ch, _ in st.session_state.uploads for c in ch]
        with st.spinner("Searching the documents…"):
            try:
                ans = Assistant(LLM, chunks=chunks).ask(q)
            except Exception as e:
                print("model error:", repr(e))
                ans = None
                st.error("The free AI key is busy (too many questions this minute). Wait a minute and try again."
                         if "429" in str(e) else "Couldn't reach the AI model just now. Please try again.")
        if ans:
            st.markdown(STATUS.get(ans.status, ans.status))
            st.write(ans.text)
            for (doc_id, title), quote in zip(ans.sources, ans.quotes):
                with st.expander(f"Source · [{doc_id}] {title}", expanded=True):
                    st.markdown("> " + quote.replace("\n", " "))
    with st.expander("Example questions"):
        for e in EXAMPLES:
            st.write("• " + e)

st.caption("Sample documents are fictional. Uploaded files are kept only while this page is open.")
