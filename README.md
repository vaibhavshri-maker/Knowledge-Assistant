# Agentic RAG Knowledge Assistant

A local-first enterprise knowledge assistant built with Python, LangGraph, OpenAI, Groq, Gemini, Chroma, FastAPI, and Streamlit.

## What it does

- Ingests PDF, DOCX, and TXT knowledge documents.
- Splits documents into traceable chunks and stores embeddings in Chroma.
- Uses a LangGraph workflow to plan retrieval, retrieve evidence, assess relevance, rewrite a weak query once, and generate a cited answer.
- Exposes a FastAPI endpoint and a Streamlit chat interface.

## Architecture

`Question -> Planner -> Retriever -> Evidence Grader -> (Rewrite + Retrieve if needed) -> Answer Generator -> Cited response`

The MVP uses a single orchestrated graph with specialized steps. This is a deliberate starting point: it is easier to test and operate than multiple unconstrained agents, while retaining agentic decisions and iterative retrieval.

## Requirements

- Python 3.11+
- An LLM API key: OpenAI (default), Groq (`LLM_PROVIDER=groq`), or Gemini (`LLM_PROVIDER=gemini`)
- An embedding API key: OpenAI or Gemini (`EMBEDDING_PROVIDER=openai` or `gemini`; required separately when using Groq because Groq provides LLM inference only)

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# Add OPENAI_API_KEY to .env

python -m scripts.ingest --path data/sample_docs
uvicorn app.api:app --reload
```

In another terminal:

```bash
streamlit run app/ui.py
```

Open the Streamlit URL shown in the terminal. API docs are at `http://127.0.0.1:8000/docs`.

## Ask through the API

```bash
curl -X POST http://127.0.0.1:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"question":"What should I check when a scheduled batch fails?"}'
```

## Project layout

```text
app/
  config.py       # environment and model configuration
  providers.py    # decoupled LLM (OpenAI/Groq/Gemini) and embedding factories
  ingest.py       # document loading, chunking, indexing
  rag_graph.py    # LangGraph agentic retrieval workflow
  api.py          # FastAPI endpoint
  ui.py           # Streamlit chat UI
scripts/
  ingest.py       # CLI document ingestion
data/sample_docs/ # synthetic SRE runbooks and incident notes
```

## Important implementation notes

- This is a learning MVP, not production-ready. Do not ingest secrets, customer data, credentials, or restricted company documents.
- The evidence grader is an LLM-assisted relevance check, not a security boundary or proof of factual correctness.
- Document-level authorization, tenant isolation, PII controls, prompt-injection defenses, audit logging, evaluation datasets, and operational monitoring are required before enterprise deployment.
- Chroma persists locally under `CHROMA_DIR`. Back up or rebuild the index as appropriate.
- LLM and embedding providers are configured separately via `LLM_PROVIDER` (`openai`, `groq`, or `gemini`) and `EMBEDDING_PROVIDER` (`openai` or `gemini`) in `.env`. Keep `EMBEDDING_PROVIDER` consistent with the collection in `CHROMA_DIR` (or rebuild `CHROMA_DIR` when switching embedding models).

## Next engineering increments

1. Add hybrid retrieval (BM25 + vector search) and reranking.
2. Add document metadata filters: application, environment, owner, severity, date, and access group.
3. Add evaluation with a curated question/ground-truth set (Recall@k, MRR, groundedness, citation correctness, latency, cost).
4. Add authentication and document-level ACL enforcement before retrieval.
5. Move to Google Cloud Run and a managed vector database after the local workflow is validated.
