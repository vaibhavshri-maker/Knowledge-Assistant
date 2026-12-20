from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from app.rag_graph import ask

app = FastAPI(title="Agentic RAG Knowledge Assistant", version="0.1.0")

class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=2000)

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/ask")
def ask_endpoint(request: AskRequest):
    try:
        return ask(request.question)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
