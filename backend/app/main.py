from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from app.routes.pdf_viewer import router as pdf_router
from app.retrieval.hybrid_pipeline import HybridPipeline

app = FastAPI(
    title="RagQuest API",
    description="Hybrid RAG system for Media Wave Interactive",
    version="1.0.0"
)

app.include_router(pdf_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

pipeline = HybridPipeline()


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)


@app.get("/api/health")
def health_check():
    return {
        "status": "healthy",
        "service": "RagQuest API"
    }


@app.post("/api/chat")
def chat(request: ChatRequest):
    try:
        return pipeline.ask(request.question)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))