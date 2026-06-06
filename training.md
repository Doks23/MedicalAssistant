# Medical AI Assistant RAG Training Notes

This document summarizes the concepts and project flow we built together in the
Medical AI Assistant project. Use it as a revision guide before continuing the
YouTube tutorial or adding new features.

## 1. What RAG Means

RAG stands for:

```text
Retrieval-Augmented Generation
```

It does not stand for "Retrieval Augmented Argumentation Generation."

RAG is useful when an LLM does not already know the information needed to answer
a question. Common reasons:

- The information is private, such as company or hospital documents.
- The LLM's training data may be outdated.
- The answer must be grounded in a specific uploaded PDF or policy.
- The app should reduce hallucination by giving the LLM relevant source context.

Simple RAG flow:

```text
documents
-> split into chunks
-> create embeddings
-> store vectors
-> user asks question
-> retrieve relevant chunks
-> send chunks + question to LLM
-> generate answer
```

Key idea:

```text
Retrieval finds relevant document text.
Generation turns that text into a clear answer.
```

## 2. Current Project Goal

This project is a learning-first RAG backend for medical documents.

The app lets you:

1. Upload a PDF.
2. Save the PDF locally.
3. Load PDF text.
4. Split the text into chunks.
5. Convert chunks into Google embeddings.
6. Store the vectors in Pinecone.
7. Ask a question.
8. Retrieve matching chunks from Pinecone.
9. Send the chunks to Gemini through a MediBot prompt.
10. Return an answer and source details.

## 3. Main Project Files

```text
server/main.py
```

Creates the FastAPI app and connects route files.

```text
server/logger.py
```

Configures console logging.

```text
server/routes/upload_pdf.py
```

Defines `POST /pdf/upload`.

```text
server/routes/ask_question.py
```

Defines `POST /ask`.

```text
server/modules/pdf_handler.py
```

Validates and saves uploaded PDF files.

```text
server/modules/load_vectorestore.py
```

Loads PDFs, chunks text, creates embeddings, stores vectors in Pinecone, and
retrieves matching chunks.

Note: the filename is currently `load_vectorestore.py`. A cleaner spelling would
be `load_vectorstore.py`, but the project currently uses the existing filename.

```text
server/modules/llm.py
```

Creates the MediBot LangChain prompt and LLM chain.

```text
uploads/
```

Stores uploaded PDFs locally. Actual files in this folder are ignored by git.

```text
test_imports.py
```

Checks whether required Python packages can be imported.

## 4. FastAPI App Entry Point

The app runs from:

```text
server/main.py
```

Important lines:

```python
from server.routes.ask_question import router as ask_question_router
from server.routes.upload_pdf import router as upload_pdf_router

app.include_router(ask_question_router)
app.include_router(upload_pdf_router)
```

Why this matters:

FastAPI does not automatically discover route files. If you create a new route
file, you must import its router and call:

```python
app.include_router(router_name)
```

Without this, the file may exist, but the endpoint will not appear in:

```text
http://127.0.0.1:8001/docs
```

Current API paths:

```text
GET  /
GET  /health
GET  /rag/status
POST /pdf/upload
POST /ask
```

## 5. How To Run The App

Run from the project root:

```bash
cd /Users/SaurabhD/Desktop/06_Study/RAG/MedicalAIAssistant
uv run uvicorn server.main:app --host 127.0.0.1 --port 8001 --reload
```

Then open:

```text
http://127.0.0.1:8001/docs
```

If port `8001` is busy:

```bash
uv run uvicorn server.main:app --host 127.0.0.1 --port 8002 --reload
```

## 6. The UV Virtual Environment Warning

You saw a warning like:

```text
VIRTUAL_ENV=.../MedicalAIAssistant/.venv does not match the project environment path .../RAG/.venv
```

Meaning:

```text
Your shell has one virtual environment active,
but uv is using another project environment.
```

This usually happens because the project sits inside a parent folder that also
has a `.venv`.

Simple rule:

- If the app runs, the warning is not urgent.
- If imports become confusing, standardize on one environment.
- To force the active virtual environment:

```bash
uv run --active uvicorn server.main:app --host 127.0.0.1 --port 8001 --reload
```

## 7. Common Import Error

You saw:

```text
ModuleNotFoundError: No module named 'server'
```

Cause:

You were likely running the command from inside:

```text
MedicalAIAssistant/server
```

But this command:

```bash
uv run uvicorn server.main:app --host 127.0.0.1 --port 8001 --reload
```

must be run from one level above `server/`:

```text
MedicalAIAssistant
```

Mental model:

```text
server.main:app means "find the server folder, then find main.py, then find app"
```

## 8. Logging

The logger is configured in:

```text
server/logger.py
```

Format:

```text
time | level name | logger name | message
```

Example:

```text
2026-06-06 21:12:03 | INFO | server.modules.load_vectorestore | Upserting 12 vectors to Pinecone
```

### Why Logging Is Better Than print

`print()` only shows a message.

Logging shows:

- When something happened.
- How important it was.
- Which module produced it.
- What happened.

This matters in RAG because many steps can fail:

```text
upload
PDF validation
PDF parsing
chunking
embedding
Pinecone indexing
retrieval
LLM generation
```

### DEBUG vs INFO vs ERROR

```text
DEBUG = detailed developer information
INFO  = normal important app events
ERROR = something failed
```

Examples:

```python
logger.info("Document uploaded successfully")
logger.debug("Split document into 12 chunks")
logger.error("Failed to connect to Pinecone")
```

For cleaner logs:

```bash
LOG_LEVEL=INFO uv run uvicorn server.main:app --host 127.0.0.1 --port 8001 --reload
```

Practical nugget:

Use `DEBUG` while learning. Use `INFO` when logs become too noisy.

## 9. Upload Flow: POST /pdf/upload

Route file:

```text
server/routes/upload_pdf.py
```

Endpoint:

```text
POST /pdf/upload
```

High-level flow:

```text
user uploads PDF
-> upload_pdf route receives file
-> pdf_handler saves file
-> load_vectorestore loads PDF
-> split into chunks
-> create embeddings
-> upsert vectors to Pinecone
-> return 201 Created
```

Important route code:

```python
saved_pdf = await save_uploaded_pdf(file)
```

This calls:

```text
server/modules/pdf_handler.py
```

Then:

```python
vectors_indexed = await run_in_threadpool(
    index_pdf_to_pinecone,
    saved_pdf.saved_path,
)
```

This calls:

```text
server/modules/load_vectorestore.py
```

### Why run_in_threadpool Is Used

The FastAPI route is async:

```python
async def upload_pdf(...)
```

But indexing is a slow normal function:

```python
index_pdf_to_pinecone(...)
```

It does:

```text
PDF loading
chunking
Google embedding API calls
Pinecone upsert
```

If called directly inside an async route, it can block FastAPI.

So we use:

```python
await run_in_threadpool(index_pdf_to_pinecone, saved_pdf.saved_path)
```

Mental model:

```text
FastAPI event loop = receptionist
threadpool = back office worker
```

The receptionist should not stop serving everyone while processing a long PDF.

## 10. PDF Handler

File:

```text
server/modules/pdf_handler.py
```

Its responsibility:

```text
receive uploaded file
-> validate filename
-> validate PDF content
-> create safe filename
-> save to uploads/
```

It should not call Pinecone or create embeddings.

Best practice:

```text
Keep file handling separate from vector-store logic.
```

The handler checks:

- File has a filename.
- Filename ends with `.pdf`.
- File is not empty.
- File is not larger than 20 MB.
- File starts with the PDF header `%PDF`.

It also creates safe filenames using a random prefix:

```text
0b0137f7756140deafbd8ec80f01b26a_DIABETES.pdf
```

Why:

- Avoids overwriting files with the same name.
- Avoids trusting unsafe user filenames.

## 11. Vector Store Module

File:

```text
server/modules/load_vectorestore.py
```

Main functions:

```text
load_pdf_documents()
split_documents()
create_google_embeddings()
create_pinecone_client()
ensure_pinecone_index()
index_pdf_to_pinecone()
retrieve_relevant_chunks()
format_chunks_as_context()
```

### Load PDF

```python
loader = PyPDFLoader(pdf_file)
documents = loader.load()
```

This converts a PDF into LangChain `Document` objects, usually one per page.

### Split Documents

```python
RecursiveCharacterTextSplitter(
    chunk_size=1000,
    chunk_overlap=200,
)
```

Why split?

A full PDF is usually too large and too broad. Chunks make retrieval more
accurate because each chunk has a focused meaning.

### Chunk Overlap

`chunk_overlap=200` means nearby chunks share some text.

Why?

To avoid losing context at chunk boundaries.

Example:

```text
Chunk 1 ends with a sentence that continues in Chunk 2.
Overlap helps both chunks preserve meaning.
```

## 12. Embeddings

Your answer was correct:

```text
Embedding means converting text into a numerical vector that captures meaning.
```

Example:

```text
"high blood sugar"
"hyperglycemia"
```

These words are not identical, but embeddings can place them close in vector
space because their meanings are related.

In this project:

```python
GoogleGenerativeAIEmbeddings(
    model="models/gemini-embedding-001",
    output_dimensionality=768,
)
```

Important fix we made:

Google Gemini embeddings can return 3072 dimensions by default, but your
Pinecone index was 768 dimensions.

So we set output dimensionality to 768.

Practical nugget:

```text
Embedding vector dimension must match Pinecone index dimension.
```

If embeddings are 3072-dimensional but Pinecone expects 768, upsert/query fails.

## 13. Pinecone

Pinecone is the vector database.

It stores:

```text
vector id
vector values
metadata
```

Example:

```python
{
    "id": "uuid",
    "values": [0.12, -0.44, 0.87, ...],
    "metadata": {
        "text": "actual chunk text",
        "source": "uploads/DIABETES.pdf",
        "page": 0,
        "chunk_number": 1,
    },
}
```

### Is This Double Storage?

Yes, in a simple learning project we store both:

```text
embedding vector
chunk text in metadata
```

Why?

Pinecone searches using vectors, but the LLM needs readable text.

Vectors are useful for semantic search:

```text
[0.12, -0.44, 0.87, ...]
```

But the LLM needs context like:

```text
Diabetes is a metabolic disorder in which blood sugar levels are high.
```

For production, you might store only:

```text
document_id
chunk_id
page
```

Then fetch the actual chunk text from another database or storage system.

For learning, storing chunk text in Pinecone metadata is simpler.

## 14. LLM Chain

File:

```text
server/modules/llm.py
```

The chain:

```text
PromptTemplate -> LLM -> StrOutputParser
```

The prompt expects:

```python
input_variables=["context", "question"]
```

Meaning:

```text
context  = retrieved document chunks
question = user question
```

The LLM answer is returned as a string by:

```python
StrOutputParser()
```

### MediBot Safety Rules

The prompt tells the model:

- Answer only from provided context.
- Use a calm and factual tone.
- Say when the context does not contain the answer.
- Do not make up facts.
- Do not give medical advice or diagnoses.

This matters because medical apps have a higher hallucination risk.

## 15. Ask Flow: POST /ask

Route file:

```text
server/routes/ask_question.py
```

Endpoint:

```text
POST /ask
```

Request body:

```json
{
  "question": "What is diabetes?",
  "top_k": 3
}
```

Flow:

```text
user asks question
-> embed question using Google
-> query Pinecone
-> retrieve top 3 chunks
-> format chunks as context
-> call ask_medibot(context, question)
-> return answer + sources
```

Important code:

```python
matches = retrieve_relevant_chunks(question=question, top_k=top_k)
context = format_chunks_as_context(matches)
answer = ask_medibot(context=context, question=question)
```

If no chunks are found:

```text
I'm sorry, but I couldn't find relevant information in the provided documents.
```

## 16. What top_k Means

`top_k` controls how many matching chunks Pinecone returns.

Example:

```text
top_k=3
```

means:

```text
retrieve the 3 most similar chunks
```

Tradeoff:

```text
small top_k = focused, less noisy
large top_k = more context, but may add irrelevant content
```

## 17. End-to-End Flow From Logs

Upload logs showed:

```text
PDF upload request received: DIABETES.pdf
Saved uploaded PDF
Loaded 5 PDF pages
Created 12 text chunks
Creating embeddings for 12 chunks
Upserting 12 vectors to Pinecone
PDF indexed successfully
POST /pdf/upload HTTP/1.1" 201 Created
```

Meaning:

```text
PDF upload worked
PDF parsing worked
chunking worked
Google embeddings worked
Pinecone upsert worked
```

Ask logs showed:

```text
Question received: What is a Diabetes
Embedding user question for retrieval
Retrieving top 3 relevant chunks from Pinecone
Generating MediBot answer
POST /ask HTTP/1.1" 200 OK
```

Meaning:

```text
question embedding worked
Pinecone retrieval worked
Gemini generation worked
FastAPI returned success
```

## 18. Why /ask Can Work After Local PDF Deletion

One log showed:

```text
DIABETES.pdf deleted
```

But `/ask` still worked.

Why?

Because Pinecone already had:

```text
vectors + chunk text metadata
```

So:

```text
uploads/DIABETES.pdf = local file
Pinecone = indexed searchable knowledge
```

Deleting the local PDF does not automatically delete the indexed vectors.

If you want deletion to remove vectors too, you would need a future delete
endpoint that deletes Pinecone records by document ID or source.

## 19. External Config Needed

The app needs these environment variables:

```text
GOOGLE_API_KEY=...
GOOGLE_MODEL=gemini-2.5-flash
GEMINI_EMBEDDING_MODEL=models/gemini-embedding-001
GOOGLE_EMBEDDING_DIMENSION=768
PINECONE_API_KEY=...
PINECONE_INDEX_NAME=medical-ai-assistant
```

We also made the code accept:

```text
GOOGLE_EMBEDDING_MODEL
```

or:

```text
GEMINI_EMBEDDING_MODEL
```

## 20. Debugging Lessons From This Project

### Missing PINECONE_INDEX_NAME

Problem:

```text
PINECONE_INDEX_NAME was not loaded
```

Fix:

```text
Add PINECONE_INDEX_NAME=medical-ai-assistant to server/.env
```

### Google 429 RESOURCE_EXHAUSTED

Problem:

```text
429 RESOURCE_EXHAUSTED
Your prepayment credits are depleted.
```

Meaning:

The key was loaded and reached Google, but the Google project had no usable
credits/quota.

Fix:

```text
Add billing/credits or use another key/project.
```

### Dimension Mismatch

Problem:

```text
Google embedding output = 3072 dimensions
Pinecone index = 768 dimensions
```

Fix:

```python
output_dimensionality=768
```

### Port Already In Use

Problem:

```text
Address already in use
```

Fix:

Stop the old server with `CTRL+C`, or use another port:

```bash
uv run uvicorn server.main:app --host 127.0.0.1 --port 8002 --reload
```

## 21. LangChain/FastAPI vs LangGraph

Your current app is a direct pipeline:

```text
retrieve chunks
-> send chunks to LLM
-> return answer
```

LangGraph is useful when the app needs decisions, loops, or retries.

Example LangGraph flow:

```text
question
-> classify question
-> retrieve chunks
-> grade chunk relevance
-> if weak, rewrite question and retrieve again
-> generate answer
-> check answer grounding
-> return final answer
```

Simple difference:

```text
Current app = straight RAG pipeline
LangGraph app = stateful decision workflow
```

Your current app does not grade retrieval. If Pinecone returns weak chunks, the
app sends them directly to the LLM.

That is fine for learning. Later we can add:

```text
retrieval grading
question rewriting
answer validation
chat history
```

## 22. Practical Mental Models

### RAG

```text
Give the LLM the right page before asking it to answer.
```

### Embeddings

```text
Numbers that represent meaning.
```

### Pinecone

```text
A semantic search engine for vectors.
```

### Context

```text
The retrieved chunk text we send to the LLM.
```

### Question

```text
The user's actual query.
```

### LLM

```text
The model that turns retrieved context into a readable answer.
```

### Logger

```text
A structured way to see what the app is doing.
```

## 23. Commands To Remember

Run app:

```bash
uv run uvicorn server.main:app --host 127.0.0.1 --port 8001 --reload
```

Run on alternate port:

```bash
uv run uvicorn server.main:app --host 127.0.0.1 --port 8002 --reload
```

Run with cleaner logs:

```bash
LOG_LEVEL=INFO uv run uvicorn server.main:app --host 127.0.0.1 --port 8001 --reload
```

Check packages:

```bash
uv run python test_imports.py
```

Compile backend:

```bash
uv run python -m compileall server
```

Check routes:

```bash
uv run python -c 'from server.main import app; print(sorted(app.openapi()["paths"].keys()))'
```

Test Google embeddings:

```bash
uv run python -c 'from server.modules.load_vectorestore import create_google_embeddings; e=create_google_embeddings(); v=e.embed_query("test"); print(len(v))'
```

## 24. Revision Quiz

1. What does RAG stand for?

Answer:

```text
Retrieval-Augmented Generation
```

2. Why do we split a PDF into chunks?

Answer:

```text
To create smaller meaningful text pieces so retrieval can find the most relevant sections.
```

3. What does Pinecone store?

Answer:

```text
Vectors plus metadata. In this learning project, metadata also stores chunk text.
```

4. Why can we not send vectors directly to the LLM?

Answer:

```text
Vectors are numerical representations for search. The LLM needs readable text context.
```

5. Which endpoint indexes a PDF?

Answer:

```text
POST /pdf/upload
```

6. Which endpoint answers a question?

Answer:

```text
POST /ask
```

7. What are the two prompt variables in `llm.py`?

Answer:

```text
context and question
```

8. Why do we use `run_in_threadpool()`?

Answer:

```text
To run slow synchronous work without blocking the async FastAPI event loop.
```

9. What is the Retrieval part of RAG in this project?

Answer:

```text
Embedding the user question and retrieving top matching chunks from Pinecone.
```

10. What is the Generation part?

Answer:

```text
Sending retrieved context plus the user question to Gemini through the MediBot prompt.
```

11. Why must embedding dimension match the Pinecone index dimension?

Answer:

```text
Pinecone indexes are created for vectors of a fixed size. A 768-dimensional index cannot store 3072-dimensional vectors.
```

12. How is this different from LangGraph?

Answer:

```text
This app is a straight pipeline. LangGraph adds state, branching, retries, grading, and loops.
```

## 25. Next Good Improvements

Good next steps for learning:

1. Add a nicer frontend for upload and asking questions.
2. Show source snippets with each answer.
3. Add document IDs so duplicate uploads can be tracked.
4. Add a delete endpoint that removes local PDFs and Pinecone vectors.
5. Add retrieval grading.
6. Add question rewriting for vague follow-up questions.
7. Add chat history.
8. Convert the ask flow into a LangGraph workflow after the base RAG flow feels clear.

Best practice:

Do not jump to LangGraph too early. First be very comfortable with:

```text
load -> chunk -> embed -> store -> retrieve -> generate
```

That is the heart of RAG.
