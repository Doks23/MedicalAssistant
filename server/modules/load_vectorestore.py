import os
from pathlib import Path
from typing import Any
from uuid import uuid4

from dotenv import load_dotenv
from langchain_community.document_loaders import PyPDFLoader
from langchain_core.documents import Document
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pinecone import Pinecone, ServerlessSpec

from server.logger import get_logger


logger = get_logger(__name__)

DEFAULT_CHUNK_SIZE = 1000
DEFAULT_CHUNK_OVERLAP = 200
DEFAULT_EMBEDDING_MODEL = "models/text-embedding-004"
DEFAULT_EMBEDDING_DIMENSION = 768
DEFAULT_PINECONE_CLOUD = "aws"
DEFAULT_PINECONE_REGION = "us-east-1"
DEFAULT_PINECONE_NAMESPACE = "medical-documents"


def load_environment() -> None:
    project_root = Path(__file__).resolve().parents[2]
    load_dotenv(project_root / ".env")
    load_dotenv(project_root / "server" / ".env")


def load_pdf_documents(pdf_path: str | Path) -> list[Document]:
    pdf_file = Path(pdf_path)

    if not pdf_file.exists():
        raise FileNotFoundError(f"PDF file not found: {pdf_file}")

    logger.info("Loading PDF: %s", pdf_file)
    loader = PyPDFLoader(pdf_file)
    documents = loader.load()
    logger.info("Loaded %s PDF pages", len(documents))

    return documents


def split_documents(
    documents: list[Document],
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> list[Document]:
    logger.info("Splitting %s documents into chunks", len(documents))

    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )

    chunks = text_splitter.split_documents(documents)
    logger.info("Created %s text chunks", len(chunks))

    return chunks


def create_google_embeddings(
    model_name: str | None = None,
    output_dimensionality: int | None = None,
) -> GoogleGenerativeAIEmbeddings:
    load_environment()

    selected_model = (
        model_name
        or os.getenv("GOOGLE_EMBEDDING_MODEL")
        or os.getenv("GEMINI_EMBEDDING_MODEL")
        or DEFAULT_EMBEDDING_MODEL
    )

    selected_output_dimensionality = output_dimensionality or int(
        os.getenv("GOOGLE_EMBEDDING_DIMENSION", DEFAULT_EMBEDDING_DIMENSION)
    )

    logger.debug(
        "Creating Google embedding model: %s with %s dimensions",
        selected_model,
        selected_output_dimensionality,
    )
    return GoogleGenerativeAIEmbeddings(
        model=selected_model,
        output_dimensionality=selected_output_dimensionality,
    )


def create_pinecone_client() -> Pinecone:
    load_environment()

    api_key = os.getenv("PINECONE_API_KEY")
    if not api_key:
        raise ValueError("PINECONE_API_KEY is missing. Add it to your .env file.")

    logger.debug("Creating Pinecone client")
    return Pinecone(api_key=api_key)


def ensure_pinecone_index(
    index_name: str | None = None,
    dimension: int = DEFAULT_EMBEDDING_DIMENSION,
    metric: str = "cosine",
    cloud: str = DEFAULT_PINECONE_CLOUD,
    region: str = DEFAULT_PINECONE_REGION,
):
    pinecone_client = create_pinecone_client()
    selected_index_name = index_name or os.getenv("PINECONE_INDEX_NAME")

    if not selected_index_name:
        raise ValueError("PINECONE_INDEX_NAME is missing. Add it to your .env file.")

    existing_indexes = pinecone_client.list_indexes().names()

    if selected_index_name not in existing_indexes:
        logger.info("Creating Pinecone index: %s", selected_index_name)
        pinecone_client.create_index(
            name=selected_index_name,
            dimension=dimension,
            metric=metric,
            spec=ServerlessSpec(cloud=cloud, region=region),
        )
    else:
        logger.debug("Using existing Pinecone index: %s", selected_index_name)

    return pinecone_client.Index(selected_index_name)


def build_chunk_metadata(chunk: Document, chunk_number: int) -> dict[str, Any]:
    source = chunk.metadata.get("source", "unknown")
    page = chunk.metadata.get("page")

    metadata = {
        "text": chunk.page_content,
        "source": str(source),
        "chunk_number": chunk_number,
    }

    if page is not None:
        metadata["page"] = int(page)

    return metadata


def index_pdf_to_pinecone(
    pdf_path: str | Path,
    index_name: str | None = None,
    namespace: str = DEFAULT_PINECONE_NAMESPACE,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> int:
    documents = load_pdf_documents(pdf_path)
    chunks = split_documents(
        documents,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )

    logger.info("Creating embeddings for %s chunks", len(chunks))
    embeddings = create_google_embeddings()
    chunk_texts = [chunk.page_content for chunk in chunks]
    vectors = embeddings.embed_documents(chunk_texts)
    embedding_dimension = len(vectors[0]) if vectors else DEFAULT_EMBEDDING_DIMENSION

    index = ensure_pinecone_index(
        index_name=index_name,
        dimension=embedding_dimension,
    )

    pinecone_vectors = []
    for chunk_number, (chunk, vector) in enumerate(zip(chunks, vectors), start=1):
        pinecone_vectors.append(
            {
                "id": str(uuid4()),
                "values": vector,
                "metadata": build_chunk_metadata(chunk, chunk_number),
            }
        )

    logger.info("Upserting %s vectors to Pinecone", len(pinecone_vectors))
    index.upsert(vectors=pinecone_vectors, namespace=namespace)

    logger.info("PDF indexed successfully: %s", pdf_path)
    return len(pinecone_vectors)


def retrieve_relevant_chunks(
    question: str,
    index_name: str | None = None,
    namespace: str = DEFAULT_PINECONE_NAMESPACE,
    top_k: int = 3,
) -> list[dict[str, Any]]:
    embeddings = create_google_embeddings()
    index = ensure_pinecone_index(index_name=index_name)

    logger.info("Embedding user question for retrieval")
    question_vector = embeddings.embed_query(question)

    logger.info("Retrieving top %s relevant chunks from Pinecone", top_k)
    results = index.query(
        vector=question_vector,
        top_k=top_k,
        namespace=namespace,
        include_metadata=True,
    )

    if isinstance(results, dict):
        raw_matches = results.get("matches", [])
    else:
        raw_matches = getattr(results, "matches", [])

    matches = []
    for match in raw_matches:
        if isinstance(match, dict):
            matches.append(match)
        elif hasattr(match, "to_dict"):
            matches.append(match.to_dict())
        else:
            matches.append(
                {
                    "id": getattr(match, "id", None),
                    "score": getattr(match, "score", None),
                    "metadata": getattr(match, "metadata", {}) or {},
                }
            )

    return matches


def format_chunks_as_context(matches: list[dict[str, Any]]) -> str:
    context_parts = []

    for match_number, match in enumerate(matches, start=1):
        metadata = match.get("metadata", {})
        source = metadata.get("source", "unknown")
        page = metadata.get("page", "unknown")
        text = metadata.get("text", "")

        context_parts.append(
            f"Source {match_number}: {source}, page {page}\n{text}"
        )

    return "\n\n---\n\n".join(context_parts)
