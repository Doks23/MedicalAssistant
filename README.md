## Medical AI Assistant

This is a learning project for understanding RAG: Retrieval-Augmented Generation.

The project will be built in small steps:

1. Start a FastAPI backend.
2. Upload or read medical documents.
3. Split documents into smaller chunks.
4. Convert chunks into embeddings.
5. Store embeddings in a vector database.
6. Retrieve relevant chunks for a user question.
7. Send the retrieved context to an LLM.
8. Return a grounded answer to the user.

## Run the API

```bash
uv run uvicorn server.main:app --host 127.0.0.1 --port 8001 --reload
```

Then open:

```text
http://127.0.0.1:8001/
```

Useful test endpoints:

```text
http://127.0.0.1:8001/health
http://127.0.0.1:8001/rag/status
http://127.0.0.1:8001/docs
```

## Run the Streamlit Frontend

Start the FastAPI backend first, then run:

```bash
uv run streamlit run client/streamlit_app.py --server.address 127.0.0.1 --server.port 8501
```

Then open:

```text
http://127.0.0.1:8501
```

The Streamlit app calls the FastAPI backend at:

```text
http://127.0.0.1:8001
```

If your backend is running on another port:

```bash
MEDICAL_AI_BACKEND_URL=http://127.0.0.1:8002 uv run streamlit run client/streamlit_app.py --server.address 127.0.0.1 --server.port 8501
```

Practical nugget: Streamlit is only the user interface. The RAG logic stays in
FastAPI, Pinecone, and Gemini.

## What We Built First

`server/main.py` is the first backend entrypoint.

It uses:

- `FastAPI` to create the web API.
- `Pydantic` models to define the response shape.
- Simple endpoints to confirm the backend works before adding RAG complexity.

Practical nugget: before building RAG, always confirm the API server works.
If the base API is broken, adding document loading, embeddings, and LLM calls
will make debugging much harder.

## Logging

The project uses `server/logger.py` to configure console logs.

Default log level:

```text
DEBUG
```

Log format:

```text
time | level name | logger name | message
```

Example:

```text
2026-06-06 07:35:02 | DEBUG    | server.main | Root endpoint called
```

To change the log level when running the API:

```bash
LOG_LEVEL=INFO uv run uvicorn server.main:app --host 127.0.0.1 --port 8001 --reload
```

Practical nugget: use `DEBUG` while learning or debugging. Use `INFO` when the
app becomes noisy and you only want important operational messages.

## LLM Chain

`server/modules/llm.py` contains the LangChain setup for MediBot.

The chain follows this flow:

```text
PromptTemplate -> LLM model -> String output parser
```

That means:

1. `PromptTemplate` inserts the retrieved document context and user question.
2. The LLM reads that full prompt.
3. `StrOutputParser` converts the LLM response into a plain Python string.

Environment variables:

```text
LLM_PROVIDER=gemini
GOOGLE_API_KEY=your_google_key
GOOGLE_MODEL=gemini-2.0-flash
```

Or for Groq:

```text
LLM_PROVIDER=groq
GROQ_API_KEY=your_groq_key
GROQ_MODEL=llama-3.1-8b-instant
```

Practical nugget: never hardcode API keys in Python files. Keep them in `.env`
files or your deployment environment.

## Vector Store

`server/modules/load_vectorestore.py` contains the document indexing and retrieval
helpers for Pinecone.

It follows this RAG flow:

```text
PDF -> load pages -> split into chunks -> create Google embeddings -> store vectors in Pinecone
```

Main functions:

```text
load_pdf_documents()
split_documents()
create_google_embeddings()
ensure_pinecone_index()
index_pdf_to_pinecone()
retrieve_relevant_chunks()
format_chunks_as_context()
```

Environment variables:

```text
GOOGLE_API_KEY=your_google_key
GOOGLE_EMBEDDING_MODEL=models/text-embedding-004
PINECONE_API_KEY=your_pinecone_key
PINECONE_INDEX_NAME=your_index_name
```

Example future usage:

```python
from server.modules.load_vectorestore import (
    format_chunks_as_context,
    index_pdf_to_pinecone,
    retrieve_relevant_chunks,
)

index_pdf_to_pinecone("uploads/document.pdf")

matches = retrieve_relevant_chunks("What does the document say about diabetes?")
context = format_chunks_as_context(matches)
```

Practical nugget: Pinecone stores vectors, not the original PDF. We store the
chunk text inside vector metadata so the retrieved chunks can be passed to the
LLM as `context`.

Put PDFs for local testing in:

```text
uploads/
```

Practical nugget: uploaded medical files can contain sensitive data, so the
project ignores files inside `uploads/` by default.

## PDF Handler

`server/modules/pdf_handler.py` handles uploaded PDF files before they are sent
to the vector-store pipeline.

Its job is:

```text
receive uploaded file -> validate PDF -> create safe filename -> save in uploads/
```

Main functions:

```text
save_uploaded_pdf()
list_uploaded_pdfs()
get_uploaded_pdf_path()
```

Practical nugget: this module should not create embeddings or call Pinecone.
Its responsibility is only file handling. After it saves a PDF, the saved path
can be passed to `index_pdf_to_pinecone()`.

## Upload PDF Route

`server/routes/upload_pdf.py` exposes the API endpoint that connects PDF upload
to vector-store indexing.

Endpoint:

```text
POST /pdf/upload
```

Flow:

```text
receive PDF -> save to uploads/ -> load PDF -> split chunks -> embed chunks -> upsert vectors to Pinecone
```

You can test it from:

```text
http://127.0.0.1:8001/docs
```

Practical nugget: the route is thin. It coordinates modules, while
`pdf_handler.py` handles files and `load_vectorestore.py` handles Pinecone.

## Ask Question Route

`server/routes/ask_question.py` exposes the API endpoint that answers questions
from indexed PDF chunks.

Endpoint:

```text
POST /ask
```

Request body:

```json
{
  "question": "What does the document say about diabetes?",
  "top_k": 3
}
```

Flow:

```text
question -> embed question -> retrieve chunks from Pinecone -> format context -> call MediBot LLM chain -> return answer
```

Practical nugget: `top_k` controls how many matching chunks we retrieve. A
small value like `3` keeps the answer focused. A larger value can add more
context, but it may also add noise.
