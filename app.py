"""Chat screen:  streamlit run app.py"""
import streamlit as st

from kb.answer import Assistant
from kb.ingest import load_documents

st.set_page_config(page_title="Company Memory", page_icon="📚")
st.title("📚 Company Memory")
st.caption("Answers only from our documents, with sources. If it isn't in the documents, it says so.")


@st.cache_resource
def get_assistant():
    from kb.llm import get_llm
    return Assistant(get_llm())


try:
    assistant = get_assistant()
except RuntimeError as e:
    st.error(str(e))
    st.stop()

docs = load_documents()
with st.sidebar:
    st.subheader("Filter past work")
    def options(key):
        return [""] + sorted({v for d in docs for v in d.tags.get(key, [])})
    filters = {"city": st.selectbox("City", options("city")),
               "industry": st.selectbox("Industry", options("industry")),
               "event_type": st.selectbox("Event type", options("event_type"))}
    st.caption(f"{len(docs)} documents · model: {assistant.llm.name}")

question = st.chat_input("Ask about past events, vendors, policies…")
if question:
    with st.chat_message("user"):
        st.write(question)
    with st.chat_message("assistant"):
        with st.spinner("Searching our documents…"):
            try:
                ans = assistant.ask(question, filters={k: v for k, v in filters.items() if v})
            except Exception as e:
                print(f"Error while answering: {e!r}")      # full detail in the terminal only
                st.error("Couldn't get an answer from the model right now. Please try again in a minute.")
                st.stop()
        st.markdown({"answered": "**✅ Answered from documents**", "partial": "**🟡 Partly answered**",
                     "not_found": "**⛔ Not in our documents**"}[ans.status])
        st.write(ans.text)
        for (doc_id, title), quote in zip(ans.sources, ans.quotes):
            with st.expander(f"Source · [{doc_id}] {title}", expanded=True):
                st.markdown(f"> {quote}")
