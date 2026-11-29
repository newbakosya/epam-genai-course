"""Streamlit UI for QA Knowledge Assistant."""
import streamlit as st

from rag import RAGPipeline, RERANK_MODEL

st.set_page_config(page_title="QA Knowledge Assistant")


@st.cache_resource
def load_pipeline() -> RAGPipeline:
    # Models take a few seconds to load, so create the pipeline once per server start.
    return RAGPipeline()


def show_sources(sources: list[dict]) -> None:
    if not sources:
        return
    with st.expander(f"Sources ({len(sources)})"):
        for chunk in sources:
            meta = chunk["meta"]
            score = f" | re-rank score: {chunk['rerank_score']}" if "rerank_score" in chunk else ""
            st.markdown(
                f"**[{chunk['id']}] {meta['title']} / {meta['section']}**  \n"
                f"category: `{meta['category']}` | file: `{meta['file']}` | distance: {chunk['distance']}{score}"
            )
            st.text(chunk["text"])


rag = load_pipeline()

with st.sidebar:
    st.header("Settings")
    rag.top_k = st.slider("Chunks to retrieve (top_k)", 1, 8, 4)
    rag.max_distance = st.slider("Max cosine distance", 0.3, 1.0, 0.75, 0.05)
    rag.use_reranker = st.toggle("Re-rank with cross-encoder", value=True)
    st.divider()
    st.caption(f"Embeddings: {rag.embedder.model_name} ({rag.embedder.dimension} dims)")
    st.caption(f"Re-ranker: {RERANK_MODEL}")
    st.caption(f"LLM: {rag.llm.model}")
    st.caption(f"Vector DB: ChromaDB, {rag.collection.count()} chunks")

st.title("QA Knowledge Assistant")
st.write("Ask a question about software testing. Answers come only from my QA notes, with sources.")

if "history" not in st.session_state:
    st.session_state.history = []

for message in st.session_state.history:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        show_sources(message.get("sources", []))

question = st.chat_input("For example: how do I test duplicate payments?")
if question:
    st.session_state.history.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):
        with st.spinner("Searching the knowledge base..."):
            result = rag.answer(question)
        st.markdown(result["answer"])
        show_sources(result["sources"])

    st.session_state.history.append(
        {"role": "assistant", "content": result["answer"], "sources": result["sources"]}
    )