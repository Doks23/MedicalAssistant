from typing import Any

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from server.logger import get_logger
from server.modules.llm import ask_medibot
from server.modules.load_vectorestore import (
    format_chunks_as_context,
    retrieve_relevant_chunks,
)


logger = get_logger(__name__)

router = APIRouter(prefix="/ask", tags=["Ask Question"])


class AskQuestionRequest(BaseModel):
    question: str = Field(..., min_length=1)
    top_k: int = Field(default=3, ge=1, le=10)


class SourceChunk(BaseModel):
    source: str
    page: int | str
    chunk_number: int | str
    score: float | None = None


class AskQuestionResponse(BaseModel):
    status: str
    question: str
    answer: str
    sources: list[SourceChunk]


def build_sources(matches: list[dict[str, Any]]) -> list[SourceChunk]:
    sources = []

    for match in matches:
        metadata = match.get("metadata", {})
        sources.append(
            SourceChunk(
                source=metadata.get("source", "unknown"),
                page=metadata.get("page", "unknown"),
                chunk_number=metadata.get("chunk_number", "unknown"),
                score=match.get("score"),
            )
        )

    return sources


def answer_question_from_vectorstore(question: str, top_k: int) -> AskQuestionResponse:
    matches = retrieve_relevant_chunks(question=question, top_k=top_k)

    if not matches:
        logger.info("No relevant chunks found for question")
        return AskQuestionResponse(
            status="no_context_found",
            question=question,
            answer="I'm sorry, but I couldn't find relevant information in the provided documents.",
            sources=[],
        )

    context = format_chunks_as_context(matches)
    answer = ask_medibot(context=context, question=question)

    return AskQuestionResponse(
        status="success",
        question=question,
        answer=answer,
        sources=build_sources(matches),
    )


@router.post(
    "",
    response_model=AskQuestionResponse,
    status_code=status.HTTP_200_OK,
)
async def ask_question(request: AskQuestionRequest):
    try:
        logger.info("Question received: %s", request.question)
        return await run_in_threadpool(
            answer_question_from_vectorstore,
            request.question,
            request.top_k,
        )

    except ValueError as exc:
        logger.warning("Ask question validation/configuration failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        logger.exception("Question answering failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to answer question from indexed documents.",
        ) from exc
