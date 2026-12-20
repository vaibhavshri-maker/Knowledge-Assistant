from app.config import (
    EMBEDDING_MODEL,
    EMBEDDING_PROVIDER,
    GEMINI_MODEL,
    GROQ_MODEL,
    LLM_PROVIDER,
    OPENAI_EMBEDDING_MODEL,
    OPENAI_MODEL,
    validate_embedding_config,
    validate_llm_config,
)


def get_llm():
    """Return the configured chat LLM client."""
    validate_llm_config()
    if LLM_PROVIDER == "groq":
        try:
            from langchain_groq import ChatGroq
        except ImportError as exc:
            raise RuntimeError(
                "langchain-groq is not installed. Run: pip install langchain-groq"
            ) from exc
        return ChatGroq(model=GROQ_MODEL)
    if LLM_PROVIDER == "gemini":
        try:
            from langchain_google_genai import ChatGoogleGenerativeAI
        except ImportError as exc:
            raise RuntimeError(
                "langchain-google-genai is not installed. Run: pip install langchain-google-genai"
            ) from exc
        return ChatGoogleGenerativeAI(model=GEMINI_MODEL)
    try:
        from langchain_openai import ChatOpenAI
    except ImportError as exc:
        raise RuntimeError(
            "langchain-openai is not installed. Run: pip install langchain-openai"
        ) from exc
    return ChatOpenAI(model=OPENAI_MODEL)


def get_embeddings():
    """Return the configured embedding client (decoupled from LLM_PROVIDER)."""
    validate_embedding_config()
    if EMBEDDING_PROVIDER == "local":
        from typing import List
        from langchain_core.embeddings import Embeddings
        from chromadb.utils.embedding_functions import DefaultEmbeddingFunction

        class _LocalChromaEmbeddings(Embeddings):
            def __init__(self):
                self._fn = DefaultEmbeddingFunction()

            def embed_documents(self, texts: List[str]) -> List[List[float]]:
                return [[float(x) for x in vec] for vec in self._fn(texts)]

            def embed_query(self, text: str) -> List[float]:
                return [float(x) for x in self._fn([text])[0]]

        return _LocalChromaEmbeddings()
    if EMBEDDING_PROVIDER == "gemini":
        try:
            from langchain_google_genai import GoogleGenerativeAIEmbeddings
        except ImportError as exc:
            raise RuntimeError(
                "langchain-google-genai is not installed. Run: pip install langchain-google-genai"
            ) from exc
        return GoogleGenerativeAIEmbeddings(model=EMBEDDING_MODEL)
    try:
        from langchain_openai import OpenAIEmbeddings
    except ImportError as exc:
        raise RuntimeError(
            "langchain-openai is not installed. Run: pip install langchain-openai"
        ) from exc
    return OpenAIEmbeddings(model=OPENAI_EMBEDDING_MODEL)
