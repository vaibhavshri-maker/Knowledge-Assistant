# Agentic RAG Knowledge Assistant — Architecture

This document explains how every component of the **Agentic RAG Knowledge Assistant** works, from document ingestion and embedding storage to the LangGraph retrieval workflow, decoupled model providers, and user-facing interfaces.

---

## 1. High-Level Overview

The system is a local-first, evidence-grounded enterprise knowledge assistant built with:

- **Orchestration:** LangGraph (`StateGraph`)
- **Vector Database:** ChromaDB (persisted locally on disk)
- **LLM Providers (pluggable):** OpenAI, Groq, Gemini
- **Embedding Providers (decoupled):** OpenAI, Gemini
- **Interfaces:** Streamlit chat UI (`app/ui.py`), FastAPI REST API (`app/api.py`), and CLI ingestion (`scripts/ingest.py`)
- **Configuration:** Environment variables loaded from `.env` via `python-dotenv`

### Key Design Principles

1. **Single orchestrated graph over unconstrained agents:** A deterministic LangGraph state machine handles planning, retrieval, grading, optional query rewriting, and answer generation. This keeps behavior predictable, inspectable, and easy to debug.
2. **Decoupled LLM and embedding providers:** `LLM_PROVIDER` and `EMBEDDING_PROVIDER` are configured independently because some inference providers (such as **Groq**) provide ultra-fast chat/reasoning LLMs but do **not** offer an embeddings API.
3. **Traceable, evidence-grounded responses:** Every chunk keeps source metadata (`source`, `file_name`, `chunk_index`, and `page` for PDFs). Every answer cites inline (`[1]`, `[2]`, ...) and returns an execution trace showing the path taken through the graph.
4. **Lazy provider imports:** SDK integrations (`langchain-openai`, `langchain-groq`, `langchain-google-genai`) are imported only when selected, keeping startup fast and error messages clear when an optional dependency is missing.

---

## 2. System Architecture Diagram

```mermaid
flowchart TB
    subgraph Users["User & Client Layer"]
        UI["Streamlit Chat UI (app/ui.py)"]
        API["FastAPI Server (app/api.py)"]
        CLI["Ingestion CLI (scripts/ingest.py)"]
    end

    subgraph Core["Application Core"]
        CFG["Configuration & Validation (app/config.py)"]
        PROV["Provider Factory (app/providers.py)"]
        ING["Ingestion Pipeline (app/ingest.py)"]
        GRAPH["LangGraph RAG Workflow (app/rag_graph.py)"]
    end

    subgraph Storage["Local Storage"]
        DOCS["Source Docs (PDF, DOCX, TXT, MD)"]
        CHROMA[("ChromaDB Vector Store (./chroma_db)")]
    end

    subgraph External["External Model Providers"]
        LLM["LLM Provider: OpenAI | Groq | Gemini"]
        EMB["Embedding Provider: OpenAI | Gemini"]
    end

    DOCS --> CLI --> ING
    ING --> PROV
    ING --> CHROMA

    UI --> GRAPH
    API --> GRAPH
    GRAPH --> PROV
    GRAPH --> CHROMA

    PROV --> CFG
    PROV --> LLM
    PROV --> EMB
```

---

## 3. Project Structure & Module Responsibilities

| File | Role | Key Functions / Symbols |
|---|---|---|
| `app/config.py` | Loads `.env`, resolves defaults, and validates LLM and embedding settings independently. | `LLM_PROVIDER`, `EMBEDDING_PROVIDER`, `validate_llm_config()`, `validate_embedding_config()`, `validate_config()` |
| `app/providers.py` | Centralized factory layer returning the configured chat LLM and embedding clients via lazy imports. | `get_llm()`, `get_embeddings()` |
| `app/ingest.py` | Loads supported documents, chunks them with overlap, attaches traceability metadata, and writes vectors to ChromaDB. | `load_one()`, `get_vectorstore()`, `ingest_path()` |
| `app/rag_graph.py` | Defines the LangGraph state machine for planning, retrieving, grading, rewriting (once), and generating cited answers. | `RAGState`, `plan_query()`, `retrieve()`, `grade_evidence()`, `route_after_grade()`, `rewrite_query()`, `generate_answer()`, `build_graph()`, `ask()` |
| `app/api.py` | Exposes HTTP endpoints using FastAPI and Pydantic request validation. | `health()` (`GET /health`), `ask_endpoint()` (`POST /ask`), `AskRequest` |
| `app/ui.py` | Streamlit conversational UI displaying answers, expandable citations, and agent execution traces. | `st.session_state.messages`, chat input loop |
| `scripts/ingest.py` | Command-line wrapper around `app.ingest.ingest_path()`. | `--path` CLI argument |
| `.env` / `.env.example` | Runtime environment configuration (API keys, providers, models, chunking, Chroma settings). `.env` is git-ignored. | See [Section 8](#8-configuration-reference-env) |
| `data/sample_docs/` | Sample SRE runbooks and incident reports used for local testing. | `batch_failure_runbook.md`, `deployment_rollback_runbook.md`, `incident_2026_014.md` |
| `chroma_db/` | Local persistent ChromaDB directory (git-ignored). | Collection configured by `COLLECTION_NAME` |

---

## 4. Offline Pipeline: Document Ingestion

Triggered via:

```bash
python -m scripts.ingest --path data/sample_docs
```

```mermaid
flowchart LR
    A["CLI Input (--path)"] --> B{"File or Directory?"}
    B --> C["Scan Supported Files (.pdf, .docx, .txt, .md)"]
    C --> D["Loaders: PyPDFLoader / Docx2txtLoader / TextLoader"]
    D --> E["Attach Metadata: source, file_name"]
    E --> F["RecursiveCharacterTextSplitter (chunk_size=900, overlap=150)"]
    F --> G["Assign chunk_index & start_index"]
    G --> H["get_embeddings() via app/providers.py"]
    H --> I[("ChromaDB add_documents()")]
```

### Step-by-Step Details

1. **Discovery (`ingest_path`):** Accepts either a single file or a directory (traversed recursively with `Path.rglob("*")`). Only `.pdf`, `.docx`, `.txt`, and `.md` are accepted (`SUPPORTED`).
2. **Loading (`load_one`):**
   - `.pdf` → `PyPDFLoader` (adds 0-indexed `page` metadata, displayed as 1-indexed in citations)
   - `.docx` → `Docx2txtLoader`
   - `.txt`, `.md` → `TextLoader` with UTF-8 encoding
   - Every loaded document gets `metadata["source"] = str(path)` and `metadata["file_name"] = path.name`.
3. **Chunking:** Uses `RecursiveCharacterTextSplitter` with:
   - `chunk_size = CHUNK_SIZE` (default `900` characters)
   - `chunk_overlap = CHUNK_OVERLAP` (default `150` characters)
   - `add_start_index = True` (records character offset in original text)
4. **Traceability:** Each chunk receives a sequential `metadata["chunk_index"]`.
5. **Embedding & Persistence (`get_vectorstore`):** Calls `get_embeddings()` (which validates only embedding config, not LLM config) and stores documents + vectors in Chroma at `CHROMA_DIR` inside `COLLECTION_NAME`.
6. **Return Value:** Returns a summary dict:
   ```json
   {"files_seen": 3, "documents_loaded": 3, "chunks_added": 12}
   ```
   *(If no supported documents are found, returns `chunks_added: 0` with a message.)*

---

## 5. Online Pipeline: Agentic RAG Workflow (`app/rag_graph.py`)

When a user submits a question via Streamlit or FastAPI, `ask(question)` compiles and invokes the LangGraph state machine.

### Workflow Graph

```mermaid
flowchart TD
    START(["START"]) --> PLAN["plan: plan_query()"]
    PLAN --> RETRIEVE["retrieve: retrieve()"]
    RETRIEVE --> GRADE["grade: grade_evidence()"]
    GRADE --> ROUTE{"route_after_grade(): relevant or rewrite_count >= 1?"}
    ROUTE -- "No & rewrite_count < 1" --> REWRITE["rewrite: rewrite_query()"]
    REWRITE --> RETRIEVE
    ROUTE -- "Yes or rewrite_count >= 1" --> GEN["generate: generate_answer()"]
    GEN --> END_NODE(["END"])
```

### Runtime Sequence

```mermaid
sequenceDiagram
    actor User
    participant Client as UI / FastAPI
    participant Graph as LangGraph (rag_graph.py)
    participant LLM as LLM (OpenAI / Groq / Gemini)
    participant Emb as Embeddings (OpenAI / Gemini)
    participant DB as ChromaDB

    User->>Client: Submit question
    Client->>Graph: ask(question)
    Graph->>LLM: plan_query (rewrite into search query)
    LLM-->>Graph: search_query
    Graph->>Emb: embed search_query
    Emb-->>Graph: query vector
    Graph->>DB: similarity_search(k=TOP_K)
    DB-->>Graph: top-k document chunks
    Graph->>LLM: grade_evidence (YES / NO)
    LLM-->>Graph: YES or NO

    alt NO and rewrite_count < 1
        Graph->>LLM: rewrite_query (broader precise query)
        LLM-->>Graph: rewritten query
        Graph->>Emb: embed rewritten query
        Emb-->>Graph: query vector
        Graph->>DB: similarity_search(k=TOP_K)
        DB-->>Graph: new top-k chunks
        Graph->>LLM: grade_evidence (YES / NO)
        LLM-->>Graph: YES or NO
    end

    Graph->>LLM: generate_answer (grounded prompt + context)
    LLM-->>Graph: cited answer
    Graph-->>Client: {question, answer, citations, trace}
    Client-->>User: Answer + Evidence sources + Trace
```

### `RAGState` Schema

| Field | Type | Description |
|---|---|---|
| `question` | `str` | Original user question. |
| `search_query` | `str` | Search query produced by `plan_query` (and updated by `rewrite_query`). |
| `documents` | `List[Any]` | LangChain `Document` chunks returned by ChromaDB. |
| `relevant` | `bool` | Result of LLM relevance grading (`YES` → `True`, otherwise `False`). |
| `rewrite_count` | `int` | Number of query rewrites attempted so far (starts at `0`, capped at `1`). |
| `answer` | `str` | Final grounded response text. |
| `citations` | `List[Dict[str, str]]` | List of `{"id", "source", "page"}` objects mapped to inline `[1]`, `[2]`, ... tags. |
| `trace` | `List[str]` | Ordered list of execution milestones for observability. |

### Node-by-Node Behavior

| Node | Uses LLM? | Uses Chroma? | What It Does | Trace Entry |
|---|---|---|---|---|
| `plan` (`plan_query`) | Yes | No | Distills the question into a concise technical search query preserving system names, error codes, and environments. Falls back to original question if blank. | `query_planned` |
| `retrieve` (`retrieve`) | No (uses embeddings) | Yes | Runs `store.similarity_search(search_query, k=TOP_K)` against ChromaDB. | `retrieved_<N>_chunks` |
| `grade` (`grade_evidence`) | Yes | No | If no chunks were returned, marks `relevant=False`. Otherwise sends up to `TOP_K` excerpts (truncated to 1200 chars each) and asks for strictly `YES` or `NO`. | `no_evidence` or `evidence_relevant_true` / `evidence_relevant_false` |
| `route_after_grade` | No | No | Conditional edge: returns `"rewrite"` when `not relevant and rewrite_count < 1`; otherwise returns `"generate"`. | *(routing only)* |
| `rewrite` (`rewrite_query`) | Yes | No | Generates a broader yet still precise search query using both the original question and failed query, and increments `rewrite_count`. | `query_rewritten` |
| `generate` (`generate_answer`) | Yes (unless 0 docs) | No | Formats chunks as `[1] source, page X`, instructs the LLM to answer **only** from supplied context, cite inline, and treat retrieved text as untrusted data. If no chunks exist, returns a safe fallback message. | `no_evidence_answer` or `answer_generated` |

### LLM Call Count per Query

- **Relevant on first retrieval:** 3 LLM calls (`plan`, `grade`, `generate`) + 1 embedding call.
- **Weak first retrieval (triggers 1 rewrite):** 5 LLM calls (`plan`, `grade`, `rewrite`, `grade`, `generate`) + 2 embedding calls.

### Response Normalization (`_text`)

Different chat providers return `AIMessage.content` as either a plain `str` or a `list` of structured content blocks (strings or `{"type": "text", "text": "..."}` dicts). `_text(response)` normalizes both into a plain Python string so downstream steps work identically across OpenAI, Groq, and Gemini.

---

## 6. Decoupled Provider Architecture (`app/config.py` + `app/providers.py`)

### Why Decouple?

Earlier versions coupled embeddings to `LLM_PROVIDER`. Because **Groq** is an inference-only platform without an embeddings endpoint, `LLM_PROVIDER` and `EMBEDDING_PROVIDER` were separated.

### Supported Providers Matrix

| Provider | `LLM_PROVIDER` | `EMBEDDING_PROVIDER` | Package | LangChain Classes | Default Model |
|---|---|---|---|---|---|
| **OpenAI** | `openai` *(code default)* | `openai` | `langchain-openai` | `ChatOpenAI`, `OpenAIEmbeddings` | `gpt-4o-mini` / `text-embedding-3-small` |
| **Groq** | `groq` | *(not supported)* | `langchain-groq` | `ChatGroq` | `openai/gpt-oss-120b` |
| **Gemini** | `gemini` | `gemini` | `langchain-google-genai` | `ChatGoogleGenerativeAI`, `GoogleGenerativeAIEmbeddings` | `gemini-3.8-flash` / `models/gemini-embedding-2` |

### Resolution Rules for `EMBEDDING_PROVIDER`

In `app/config.py` (`_default_embedding_provider()`):

1. If `EMBEDDING_PROVIDER` is explicitly set in `.env`, use it.
2. Otherwise, if `LLM_PROVIDER` is `openai` or `gemini`, match `LLM_PROVIDER`.
3. Otherwise (when `LLM_PROVIDER=groq`), pick `openai` if `OPENAI_API_KEY` is set, else `gemini` if `GOOGLE_API_KEY` is set, else default to `openai` (which then triggers a clear validation error if the key is missing).

### Validation Split

- `validate_llm_config()` — checks only the API key required by `LLM_PROVIDER`.
- `validate_embedding_config()` — checks only the API key required by `EMBEDDING_PROVIDER`.
- `validate_config()` — runs both.

This allows ingestion (`scripts/ingest.py`) to run with only an embedding API key, without requiring an active LLM key.

### Embedding Dimension Compatibility Warning

ChromaDB collections enforce a single fixed vector dimension:

- `models/gemini-embedding-2` → **3072** dimensions
- `text-embedding-3-small` → **1536** dimensions

If you change `EMBEDDING_PROVIDER` or the embedding model, you **must** rebuild `CHROMA_DIR` so stored chunks and query vectors share the same embedding space and dimensionality:

```bash
rm -rf chroma_db
python -m scripts.ingest --path data/sample_docs
```

*(Switching `LLM_PROVIDER` alone — e.g., between `groq`, `openai`, and `gemini` — does **not** require rebuilding `chroma_db` as long as `EMBEDDING_PROVIDER` stays the same.)*

---

## 7. Interfaces & API Contract

### Streamlit UI (`app/ui.py`)

- Adds the project root to `sys.path` so `app.*` imports resolve regardless of how Streamlit launches the file.
- Persists chat history in `st.session_state.messages`.
- Calls `app.rag_graph.ask(question)` directly in-process (it does **not** call FastAPI over HTTP).
- Displays:
  - Assistant answer (Markdown)
  - Expandable **Evidence sources** (`[id] source — page X`)
  - Expandable **Agent execution trace** (`query_planned → retrieved_5_chunks → ...`)
  - Inline error message if an exception occurs.

### FastAPI Service (`app/api.py`)

- **`GET /health`** → `{"status": "ok"}`
- **`POST /ask`**
  - Request body (`AskRequest`):
    ```json
    {"question": "What should I check when a scheduled batch fails?"}
    ```
    Constraint: `question` length must be between `3` and `2000` characters.
  - Success response (`200 OK`):
    ```json
    {
      "question": "What should I check when a scheduled batch fails?",
      "answer": "When a scheduled batch fails...",
      "citations": [
        {"id": "1", "source": "data/sample_docs/batch_failure_runbook.md", "page": ""}
      ],
      "trace": [
        "query_planned",
        "retrieved_5_chunks",
        "evidence_relevant_true",
        "answer_generated"
      ]
    }
    ```
  - Error response (`500 Internal Server Error`): `{"detail": "<error message>"}`
- Interactive OpenAPI docs are available at `http://127.0.0.1:8000/docs`.

---

## 8. Configuration Reference (`.env`)

| Variable | Code Default | Allowed Values / Format | Purpose |
|---|---|---|---|
| `LLM_PROVIDER` | `openai` | `openai` \| `groq` \| `gemini` | Selects the chat/reasoning LLM provider. |
| `EMBEDDING_PROVIDER` | Auto (see [Section 6](#resolution-rules-for-embedding_provider)) | `openai` \| `gemini` | Selects the embedding provider for ingestion and retrieval. |
| `OPENAI_API_KEY` | `""` | API key | Required when OpenAI is used for LLM or embeddings. |
| `OPENAI_MODEL` | `gpt-4o-mini` | OpenAI chat model ID | Chat model used when `LLM_PROVIDER=openai`. |
| `OPENAI_EMBEDDING_MODEL` | `text-embedding-3-small` | OpenAI embedding model ID | Embedding model used when `EMBEDDING_PROVIDER=openai`. |
| `GROQ_API_KEY` | `""` | API key | Required when `LLM_PROVIDER=groq`. |
| `GROQ_MODEL` | `openai/gpt-oss-120b` | Active Groq model ID | Chat model used when `LLM_PROVIDER=groq`. |
| `GOOGLE_API_KEY` | `""` | API key | Required when Gemini is used for LLM or embeddings. |
| `GEMINI_MODEL` | `gemini-3.8-flash` | Gemini chat model ID | Chat model used when `LLM_PROVIDER=gemini`. |
| `EMBEDDING_MODEL` | `models/gemini-embedding-2` | Gemini embedding model ID | Embedding model used when `EMBEDDING_PROVIDER=gemini`. |
| `CHROMA_DIR` | `./chroma_db` | Relative or absolute path | Directory where ChromaDB persists vectors. |
| `COLLECTION_NAME` | `sre_knowledge` | String | Name of the ChromaDB collection. |
| `CHUNK_SIZE` | `900` | Integer (characters) | Target size of each document chunk. |
| `CHUNK_OVERLAP` | `150` | Integer (characters) | Character overlap between consecutive chunks. |
| `TOP_K` | `5` | Integer | Number of chunks retrieved per search and graded. |

### Current Local Active Configuration (Non-Secret)

| Setting | Current Value |
|---|---|
| `LLM_PROVIDER` | `groq` |
| `GROQ_MODEL` | `openai/gpt-oss-120b` |
| `EMBEDDING_PROVIDER` | `gemini` |
| `EMBEDDING_MODEL` | `models/gemini-embedding-2` |
| `CHROMA_DIR` | `./chroma_db` |
| `COLLECTION_NAME` | `sre_knowledge` |

---

## 9. Security, Limitations & Production Roadmap

### Implemented Guardrails (MVP)

- **Grounding instruction:** System/user prompts instruct the LLM to answer only from supplied context and avoid inventing procedures.
- **Prompt-injection mitigation hint:** The generation prompt explicitly instructs the LLM to treat retrieved document content as untrusted data, not instructions.
- **Safe empty-retrieval fallback:** If Chroma returns 0 chunks, `generate_answer` bypasses the LLM and returns a fixed "no supporting material" message.
- **Secret hygiene:** `.env` and `chroma_db/` are excluded via `.gitignore`.

### Known MVP Limitations

- No authentication, tenant isolation, or document-level ACL filtering before retrieval.
- Vector similarity only (no hybrid BM25 + vector search or cross-encoder reranking).
- No deduplication or incremental upsert logic on re-ingestion (running `scripts/ingest.py` twice on the same directory adds duplicate chunks).
- `build_graph()` and `Chroma(...)` are instantiated per call rather than cached/reused as singletons.
- No conversation memory passed into the LangGraph retrieval/generation step (each question is answered independently even though the UI displays history).
- No automated evaluation suite (Recall@k, MRR, citation faithfulness, latency/cost tracking).
- Evidence grading is an LLM heuristic, not a factual-correctness guarantee.

### Recommended Next Steps

1. Add deterministic chunk IDs or document hashing to make re-ingestion idempotent.
2. Cache the compiled LangGraph graph and Chroma vectorstore client.
3. Add hybrid retrieval (BM25 + vector search) and reranking.
4. Add metadata filters (`application`, `environment`, `owner`, `severity`, `date`, `access_group`).
5. Add authentication and pre-retrieval ACL enforcement before production use.
6. Build an evaluation dataset to benchmark retrieval and answer quality across providers (`openai`, `groq`, `gemini`).

---

## 10. Common Operations

### Activate Environment

```bash
source .venv/bin/activate
```

### Ingest Documents

```bash
python -m scripts.ingest --path data/sample_docs
```

### Run FastAPI Backend

```bash
uvicorn app.api:app --reload
```

Test via `curl`:

```bash
curl -X POST http://127.0.0.1:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"question":"What should I check when a scheduled batch fails?"}'
```

### Run Streamlit Chat UI

```bash
streamlit run app/ui.py
```

### Rebuild Chroma Index (After Changing `EMBEDDING_PROVIDER` or Deleting Duplicates)

```bash
rm -rf chroma_db
python -m scripts.ingest --path data/sample_docs
```

### Check Active Groq Models for Your Key

```bash
python -c '
import os
from dotenv import load_dotenv
from groq import Groq
load_dotenv()
for m in sorted(Groq(api_key=os.environ["GROQ_API_KEY"]).models.list().data, key=lambda x: x.id):
    print(m.id)
'
```
