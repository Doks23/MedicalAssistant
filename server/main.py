from contextlib import asynccontextmanager

from fastapi import FastAPI
from pydantic import BaseModel

from server.logger import get_logger
from server.routes.ask_question import router as ask_question_router
from server.routes.upload_pdf import router as upload_pdf_router

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting Medical AI Assistant API")
    yield
    logger.info("Stopping Medical AI Assistant API")


app = FastAPI(
    title="Medical AI Assistant",
    description="A learning project for building a Retrieval-Augmented Generation app.",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(ask_question_router)
app.include_router(upload_pdf_router)


class StatusResponse(BaseModel):
    status: str
    message: str


@app.get("/", response_model=StatusResponse)
async def root():
    logger.debug("Root endpoint called")
    return {
        "status": "ok",
        "message": "Medical AI Assistant API is running.",
    }


@app.get("/health", response_model=StatusResponse)
async def health_check():
    logger.debug("Health check endpoint called")
    return {
        "status": "healthy",
        "message": "FastAPI is ready to receive requests.",
    }


@app.get("/rag/status", response_model=StatusResponse)
async def rag_status():
    logger.debug("RAG status endpoint called")
    return {
        "status": "not_started",
        "message": "RAG pipeline will be built in the next steps: load, chunk, embed, store, retrieve, generate.",
    }
