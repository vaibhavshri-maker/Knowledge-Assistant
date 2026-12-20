import hashlib
import re
import time
from pathlib import Path
from langchain_community.document_loaders import PyPDFLoader, TextLoader, Docx2txtLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_chroma import Chroma
from app.config import CHROMA_DIR, COLLECTION_NAME, CHUNK_SIZE, CHUNK_OVERLAP
from app.providers import get_embeddings

SUPPORTED = {".pdf", ".docx", ".txt", ".md"}
DEFAULT_BATCH_SIZE = 25
MAX_RATE_LIMIT_RETRIES = 8

def _chunk_id(chunk) -> str:
    meta = chunk.metadata
    raw = f"{meta.get('source', '')}|{meta.get('page', '')}|{meta.get('start_index', '')}|{chunk.page_content}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]

def _is_rate_limit_error(exc: Exception) -> bool:
    text = str(exc)
    return "429" in text or "RESOURCE_EXHAUSTED" in text or "RateLimit" in type(exc).__name__

def _retry_delay_seconds(exc: Exception, attempt: int) -> float:
    text = str(exc)
    for pattern in (
        r"retry in (\d+(?:\.\d+)?)s",
        r"retryDelay['\"]?\s*[:=]\s*['\"]?(\d+(?:\.\d+)?)s",
    ):
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return float(match.group(1)) + 3.0
    return min(15.0 * (2 ** (attempt - 1)), 90.0)

def load_one(path: Path):
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        docs = PyPDFLoader(str(path)).load()
    elif suffix == ".docx":
        docs = Docx2txtLoader(str(path)).load()
    elif suffix in {".txt", ".md"}:
        docs = TextLoader(str(path), encoding="utf-8").load()
    else:
        return []
    for doc in docs:
        doc.metadata["source"] = str(path)
        doc.metadata["file_name"] = path.name
    return docs

def get_vectorstore():
    return Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=get_embeddings(),
        persist_directory=CHROMA_DIR,
    )

def ingest_path(path: str, batch_size: int = DEFAULT_BATCH_SIZE):
    source = Path(path)
    paths = [source] if source.is_file() else [
        p for p in source.rglob("*") if p.is_file() and p.suffix.lower() in SUPPORTED
    ]
    documents = []
    for file_path in paths:
        if file_path.suffix.lower() in SUPPORTED:
            documents.extend(load_one(file_path))
    if not documents:
        return {"files_seen": len(paths), "chunks_added": 0, "message": "No supported documents found."}

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        add_start_index=True,
    )
    chunks = splitter.split_documents(documents)
    # Store a stable chunk identifier for traceability and resumable ingestion.
    for index, chunk in enumerate(chunks):
        chunk.metadata["chunk_index"] = index
    ids = [_chunk_id(chunk) for chunk in chunks]

    store = get_vectorstore()
    existing_ids = set(store._collection.get(include=[])["ids"])
    seen_ids = set(existing_ids)
    pending = []
    for chunk, cid in zip(chunks, ids):
        if cid not in seen_ids:
            seen_ids.add(cid)
            pending.append((chunk, cid))
    skipped = len(chunks) - len(pending)
    if not pending:
        return {
            "files_seen": len(paths),
            "documents_loaded": len(documents),
            "chunks_added": 0,
            "chunks_skipped": skipped,
        }

    added = 0
    total_batches = (len(pending) + batch_size - 1) // batch_size
    for batch_num, start in enumerate(range(0, len(pending), batch_size), start=1):
        batch = pending[start : start + batch_size]
        batch_docs = [item[0] for item in batch]
        batch_ids = [item[1] for item in batch]

        for attempt in range(1, MAX_RATE_LIMIT_RETRIES + 1):
            try:
                store.add_documents(batch_docs, ids=batch_ids)
                added += len(batch_docs)
                print(f"[ingest] batch {batch_num}/{total_batches} added ({added}/{len(pending)} chunks)")
                break
            except Exception as exc:
                if not _is_rate_limit_error(exc) or attempt == MAX_RATE_LIMIT_RETRIES:
                    raise
                delay = _retry_delay_seconds(exc, attempt)
                print(
                    f"[ingest] rate limit on batch {batch_num}/{total_batches} "
                    f"(attempt {attempt}/{MAX_RATE_LIMIT_RETRIES}); sleeping {delay:.1f}s..."
                )
                time.sleep(delay)

    return {
        "files_seen": len(paths),
        "documents_loaded": len(documents),
        "chunks_added": added,
        "chunks_skipped": skipped,
    }
