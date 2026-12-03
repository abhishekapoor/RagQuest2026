from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, field_validator

from app.chat_memory import (
    get_history,
    initialize_memory,
    save_message,
    validate_conversation_id,
)
from app.config import GEMINI_API_KEY, MWI_DB_PATH, logger
from app.retrieval.hybrid_pipeline import HybridPipeline
from app.routes.pdf_viewer import router as pdf_router
from app.routes.sources import router as sources_router

pipeline = HybridPipeline()


@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_memory()
    logger.info("RagQuest API started.")
    yield


app = FastAPI(
    title="RagQuest API",
    description="Evidence-grounded Multi-Source Hybrid RAG system for Media Wave Interactive",
    version="2.0.0",
    lifespan=lifespan,
)

app.include_router(pdf_router)
app.include_router(sources_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    conversation_id: str = Field(..., min_length=1, max_length=100)

    @field_validator("question")
    @classmethod
    def check_question_not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Question must not be blank")
        return cleaned

    @field_validator("conversation_id")
    @classmethod
    def check_conversation_id(cls, value: str) -> str:
        return validate_conversation_id(value)


@app.get("/api/health")
def health_check():
    try:
        vector_count = pipeline.semantic_search.vector_store.count()
        lexical_count = pipeline.semantic_search.lexical_store.count()
    except Exception as exc:
        logger.error("Health check store error: %s", exc)
        vector_count = 0
        lexical_count = 0

    return {
        "status": "healthy",
        "service": "RagQuest API",
        "vector_count": vector_count,
        "lexical_count": lexical_count,
        "database_available": MWI_DB_PATH.exists(),
        "llm_configured": bool(GEMINI_API_KEY),
    }


@app.get("/api/conversations/{conversation_id}/history")
def conversation_history(conversation_id: str, limit: int = 50):
    try:
        cid = validate_conversation_id(conversation_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    try:
        messages = get_history(cid, limit=limit, include_metadata=True)
        return {
            "conversation_id": cid,
            "messages": messages,
        }
    except Exception as exc:
        logger.exception("Failed retrieving history for %s: %s", cid, exc)
        raise HTTPException(status_code=500, detail="Could not retrieve conversation history") from exc


@app.post("/api/chat")
def chat(request: ChatRequest):
    try:
        history = get_history(request.conversation_id, limit=10)
        save_message(request.conversation_id, "user", request.question)

        result = pipeline.ask(request.question, history=history)

        assistant_metadata = {
            "route": result.get("route"),
            "reason": result.get("reason"),
            "sources_searched": result.get("sources_searched", []),
            "sources": result.get("sources", []),
            "sql": result.get("sql"),
            "timings": result.get("timings"),
        }

        save_message(
            request.conversation_id,
            "assistant",
            result["answer"],
            metadata=assistant_metadata,
        )

        return {
            "conversation_id": request.conversation_id,
            **result,
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Unhandled error in /api/chat: %s", exc)
        raise HTTPException(
            status_code=500,
            detail="An unexpected internal error occurred while processing the request.",
        ) from exc
