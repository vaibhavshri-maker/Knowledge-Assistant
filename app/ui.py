import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st
from app.rag_graph import ask

st.set_page_config(page_title="SRE Knowledge Assistant", page_icon="🧠", layout="wide")
st.title("🧠 SRE Knowledge Assistant")
st.caption("Agentic RAG • Evidence-backed answers from your indexed runbooks and incident notes")

if "messages" not in st.session_state:
    st.session_state.messages = []

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        if message.get("citations"):
            with st.expander("Evidence sources"):
                for citation in message["citations"]:
                    st.write(f"[{citation['id']}] {citation['source']}" + (f" — page {citation['page']}" if citation.get("page") else ""))

question = st.chat_input("Ask about a runbook, alert, incident, or operational procedure...")
if question:
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)
    with st.chat_message("assistant"):
        with st.spinner("Planning retrieval and checking evidence..."):
            try:
                result = ask(question)
                st.markdown(result["answer"])
                if result["citations"]:
                    with st.expander("Evidence sources"):
                        for citation in result["citations"]:
                            st.write(f"[{citation['id']}] {citation['source']}" + (f" — page {citation['page']}" if citation.get("page") else ""))
                with st.expander("Agent execution trace"):
                    st.code(" → ".join(result["trace"]))
                st.session_state.messages.append({
                    "role": "assistant",
                    "content": result["answer"],
                    "citations": result["citations"],
                })
            except Exception as exc:
                st.error(f"Request failed: {exc}")
