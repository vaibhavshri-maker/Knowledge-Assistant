import os
from dotenv import load_dotenv

load_dotenv()

LLM_PROVIDER = os.getenv("LLM_PROVIDER", "openai").strip().lower()

# OpenAI (primary)
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
OPENAI_EMBEDDING_MODEL = os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")

# Groq (LLM only; pair with EMBEDDING_PROVIDER=openai or gemini)
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")

# Gemini (optional)
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "models/gemini-embedding-2")

def _default_embedding_provider() -> str:
    explicit = os.getenv("EMBEDDING_PROVIDER", "").strip().lower()
    if explicit:
        return explicit
    if LLM_PROVIDER in {"openai", "gemini"}:
        return LLM_PROVIDER
    # Groq does not provide embeddings; default to an available embedding provider.
    if OPENAI_API_KEY:
        return "openai"
    if GOOGLE_API_KEY:
        return "gemini"
    return "openai"

EMBEDDING_PROVIDER = _default_embedding_provider()

CHROMA_DIR = os.getenv("CHROMA_DIR", "./chroma_db")
COLLECTION_NAME = os.getenv("COLLECTION_NAME", "sre_knowledge")
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "900"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "150"))
TOP_K = int(os.getenv("TOP_K", "5"))

def validate_llm_config():
    if LLM_PROVIDER == "openai":
        if not OPENAI_API_KEY:
            raise RuntimeError("OPENAI_API_KEY is missing. Add it to your .env file.")
    elif LLM_PROVIDER == "groq":
        if not GROQ_API_KEY:
            raise RuntimeError("GROQ_API_KEY is missing. Add it to your .env file.")
    elif LLM_PROVIDER == "gemini":
        if not GOOGLE_API_KEY:
            raise RuntimeError("GOOGLE_API_KEY is missing. Add it to your .env file.")
    else:
        raise RuntimeError(f"Unsupported LLM_PROVIDER '{LLM_PROVIDER}'. Use 'openai', 'groq', or 'gemini'.")

def validate_embedding_config():
    if EMBEDDING_PROVIDER == "local":
        return
    if EMBEDDING_PROVIDER == "openai":
        if not OPENAI_API_KEY:
            raise RuntimeError(
                "OPENAI_API_KEY is missing for EMBEDDING_PROVIDER='openai'. "
                "Add it to .env or set EMBEDDING_PROVIDER=gemini or local."
            )
    elif EMBEDDING_PROVIDER == "gemini":
        if not GOOGLE_API_KEY:
            raise RuntimeError(
                "GOOGLE_API_KEY is missing for EMBEDDING_PROVIDER='gemini'. "
                "Add it to .env or set EMBEDDING_PROVIDER=openai or local."
            )
    else:
        raise RuntimeError(
            f"Unsupported EMBEDDING_PROVIDER '{EMBEDDING_PROVIDER}'. Use 'openai', 'gemini', or 'local'."
        )

def validate_config():
    validate_llm_config()
    validate_embedding_config()
