# Document RAG Chat — Project Documentation

A small Retrieval-Augmented Generation (RAG) application over uploaded PDF/DOCX documents. A FastAPI backend ingests documents into a local ChromaDB store, answers questions through a LangGraph workflow using Groq, and a Streamlit frontend provides upload + chat.

This document describes the project **as it exists on 2026-11-27**, based on a direct inspection of every source file in the repository.

---

## Table of contents

1. [What the project does](#1-what-the-project-does)
2. [Tech stack](#2-tech-stack)
3. [Project structure](#3-project-structure)
4. [Configuration (.env)](#4-configuration-env)
5. [Architecture and data flow](#5-architecture-and-data-flow)
6. [Component details](#6-component-details)
7. [API reference](#7-api-reference)
8. [Stored data and tuning values](#8-stored-data-and-tuning-values)
9. [Setup and run](#9-setup-and-run)
10. [Dependencies: what is used vs. what is listed](#10-dependencies-what-is-used-vs-what-is-listed)
11. [Design decisions and constraints honoured](#11-design-decisions-and-constraints-honoured)
12. [Known limitations and risks](#12-known-limitations-and-risks)
13. [Verification status](#13-verification-status)
14. [Suggested next steps](#14-suggested-next-steps)

---

## 1. What the project does

Two user journeys:

| Journey | Endpoint | What happens |
| --- | --- | --- |
| Upload a document | `POST /documents/upload` | File is saved to `uploads/`, loaded (PDF page-by-page / DOCX as text), split into overlapping chunks, embedded locally, and written to the persistent `documents` collection in ChromaDB. |
| Ask a question | `POST /chat/ask` | The question is embedded, the top 4 matching chunks are retrieved, and a Groq chat model answers **only** from those chunks. |

The Streamlit app in `frontend/streamlit_app.py` wraps both endpoints: sidebar upload with status, a chat window with history, and error banners when the API fails.

There is **no authentication**, no user accounts, and no separation between documents and users: every question searches every chunk in the single collection.

---

## 2. Tech stack

| Layer | Library / service | Version in `venv` | Role |
| --- | --- | --- | --- |
| API | FastAPI | 0.162.5 | Routes, request validation, OpenAPI docs |
| ASGI server | uvicorn | 0.54.0 | Runs the backend |
| Validation / settings | Pydantic | 2.14.4 | Response model, request body |
| Settings | pydantic-settings | 2.15.0 | Loads `APP_NAME`, `GROQ_API_KEY`, `GROQ_MODEL` from `.env` |
| Env loading | python-dotenv | 1.2.4 | `load_dotenv()` in `app/llm/llm.py` |
| Orchestration | LangGraph | 1.2.24 | Two-node linear workflow |
| LLM SDK | langchain-groq | 1.1.3 | `ChatGroq` client |
| LLM provider | Groq | free tier API | Answer generation (`temperature=0`) |
| Vector DB | chromadb | 1.5.9 | Persistent local store in `chroma_db/` |
| Vector DB integration | langchain-chroma | 1.1.0 | `Chroma` wrapper |
| Embeddings | sentence-transformers | 6.3.0 | Local model `all-MiniLM-L6-v2`, CPU |
| Embeddings integration | langchain-huggingface | 1.2.3 | `HuggingFaceEmbeddings` |
| Loading / splitting | langchain-community 0.4.2, pypdf 7.2.0, langchain-text-splitters 1.1.3 | — | `PyPDFLoader`, `Docx2txtLoader`, `RecursiveCharacterTextSplitter` |
| Frontend | Streamlit | 1.65.0 | UI |
| HTTP client | requests | 2.34.2 | Streamlit → FastAPI calls |
| Multipart parsing | python-multipart | 0.0.32 | Required by FastAPI for `UploadFile` |

No SQL database or ORM is used. ChromaDB embeds its own SQLite file (`chroma_db/chroma.sqlite3`) internally; that is not application-level SQL.

---

## 3. Project structure

```text
project/
├── app/
│   ├── main.py                     # FastAPI app, mounts the three routers
│   ├── core/
│   │   ├── config.py               # Pydantic settings (APP_NAME + Groq keys)
│   │   └── __init__.py             # exports `settings`
│   ├── graph/
│   │   ├── state.py                # GraphState TypedDict
│   │   ├── nodes.py                # retrieve_documents, generate_answer
│   │   ├── graph.py                # get_graph() -> compiled StateGraph
│   │   └── __init__.py
│   ├── llm/
│   │   └── llm.py                  # get_llm() -> ChatGroq
│   ├── rag/
│   │   ├── loader.py               # load_document()
│   │   ├── chunking.py             # split_documents()
│   │   ├── vector_store.py         # get_vector_store(), retrieve_documents(), add_documents()
│   │   └── __init__.py
│   ├── routes/
│   │   ├── health_route.py         # GET /health/
│   │   ├── documents_route.py      # POST /documents/upload
│   │   ├── chat_route.py           # POST /chat/ask
│   │   └── __init__.py             # exports health_router, documents_router, chat_router
│   ├── schemas/
│   │   └── document.py             # DocumentUploadResponse
│   └── services/
│       └── ingestion_service.py    # ingest_document(): load -> split -> store
├── chroma_db/                      # persistent vector store (created at runtime)
├── uploads/                        # saved uploads, uuid-named
├── frontend/
│   └── streamlit_app.py            # Streamlit UI
├── venv/
├── .env                            # APP_NAME, GROQ_API_KEY, GROQ_MODEL (not committed)
└── requirements.txt
```

Notes:

- `app/llm/`, `app/schemas/`, and `app/services/` have **no `__init__.py`** — they work as implicit namespace packages, consistent with the existing layout.
- `app/graph/edges.py` no longer exists; edges are declared inline in `graph.py` because the workflow is linear.

---

## 4. Configuration (.env)

`app/core/config.py` defines `Settings(BaseSettings)` with three **required** fields and reads them from `.env`:

| Variable | Required | Used by | Purpose |
| --- | --- | --- | --- |
| `APP_NAME` | yes | `app/main.py` | FastAPI title |
| `GROQ_API_KEY` | yes | `app/llm/llm.py` | Groq API authentication |
| `GROQ_MODEL` | yes | `app/llm/llm.py` | Groq model ID (for example a current Llama/Mixtral family ID supported by Groq) |

Example shape (placeholders only — never commit real keys):

```dotenv
APP_NAME="Document RAG API"
GROQ_API_KEY="<your-groq-api-key>"
GROQ_MODEL="<groq-model-id>"
```

Because `settings = Settings()` runs at import time (`app/core/config.py:13`), a missing variable makes the whole app fail to start with a Pydantic `ValidationError` naming the field.

`app/llm/llm.py` also calls `load_dotenv()` (`llm.py:7`) so the variables are present in `os.environ`, but the values actually used come from `settings` (`llm.py:11-12`).

> Secret handling: the `.env` file is deliberately not documented or copied here. If a key is ever exposed in logs, chat, or git history, rotate it in the Groq console.

---

## 5. Architecture and data flow

```text
                    ┌──────────────────────────┐
                    │   Streamlit frontend     │
                    │ frontend/streamlit_app.py│
                    └───────┬─────────┬────────┘
             multipart file │         │ JSON {"question": ...}
                            ▼         ▼
                 POST /documents/upload   POST /chat/ask
                            │         │
                    ┌───────▼───┐  ┌──▼──────────────┐
                    │documents_ │  │ chat_route.py   │
                    │ route.py  │  │ get_graph()     │
                    └─────┬─────┘  └──┬──────────────┘
                          │           │
                 ingestion_service   LangGraph (compiled)
                          │           │
              ┌───────────┼───────┐   ├─ retrieve_documents ──► Chroma similarity_search(k=4)
              ▼           ▼       ▼   │
          loader.py  chunking.py  add_documents
              │           │       │   └─ generate_answer ──► ChatGroq (temperature=0)
      PyPDFLoader  Recursive...   │
      Docx2txtLoader  splitter    ▼
                              ChromaDB  ◄── chroma_db/ (persistent)
```

### Upload lifecycle

1. `POST /documents/upload` validates the extension (`.pdf`, `.docx`, case-insensitive) → `400` otherwise.
2. The file is streamed to `uploads/<uuid4hex><ext>`; the original filename is only echoed back in the response.
3. `ingest_document(saved_path)` (`app/services/ingestion_service.py:6`):
   - `load_document()` → list of `Document` (one per PDF page, one per DOCX).
   - `split_documents()` → chunks of 1000 chars with 200 overlap, metadata preserved.
   - If there are no chunks, returns `0` without touching the vector store.
   - `add_documents()` → embed + write to Chroma.
4. The response is `DocumentUploadResponse(filename, chunks_stored, message)`.

### Question lifecycle

1. `POST /chat/ask` validates `{"question": "..."}` with `QuestionRequest`.
2. `get_graph()` compiles the workflow: `START → retrieve_documents → generate_answer → END`.
3. `retrieve_documents` embeds the question and takes the top 4 chunks; joins their text with blank lines into `state["context"]`.
4. `generate_answer` short-circuits with a fixed "could not find" message when context is empty; otherwise it sends a system instruction (answer only from context, do not invent) plus the context and question to `ChatGroq`.
5. The endpoint returns `{"answer": "..."}`. Any failure becomes HTTP 500 with the exception text in `detail`.

---

## 6. Component details

### 6.1 `app/core/config.py`

```python
class Settings(BaseSettings):
    APP_NAME: str
    GROQ_API_KEY: str
    GROQ_MODEL: str
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

settings = Settings()
```

`app/core/__init__.py` re-exports `settings`. This is the single source of configuration; nothing else reads raw environment variables.

### 6.2 `app/llm/llm.py`

`get_llm() -> ChatGroq` returns a client built from `settings.GROQ_API_KEY` and `settings.GROQ_MODEL` with `temperature=0`. It raises a clear `ValueError` naming the missing variable if either value is falsy. No key or model name is hardcoded, and no other provider (e.g. OpenRouter) is implemented.

### 6.3 `app/graph/state.py`

```python
class GraphState(TypedDict):
    question: str
    context: str
    answer: str
```

`question` starts the run, `context` links retrieval to generation, `answer` is the final output. Nodes return partial dicts, which LangGraph merges into this state.

### 6.4 `app/graph/nodes.py`

| Function | Behaviour | Returns |
| --- | --- | --- |
| `retrieve_documents(state)` (`nodes.py:19`) | `get_vector_store().similarity_search(state["question"], k=4)`, joined with `"\n\n"` | `{"context": str}` |
| `generate_answer(state)` (`nodes.py:25`) | Empty-context guard; otherwise system+human messages → `get_llm().invoke()` | `{"answer": str}` |

Prompt rules: answer only from the supplied context; say it could not be found rather than guessing. Retrieval and generation stay in separate nodes; neither contains graph wiring.

Note: the graph calls `similarity_search` directly. The wrapper `retrieve_documents()` in `vector_store.py:32` exists but is currently unused by the graph (it is an equivalent helper for other callers).

### 6.5 `app/graph/graph.py`

```python
def get_graph():
    workflow = StateGraph(GraphState)
    workflow.add_node("retrieve_documents", retrieve_documents)
    workflow.add_node("generate_answer", generate_answer)
    workflow.add_edge(START, "retrieve_documents")
    workflow.add_edge("retrieve_documents", "generate_answer")
    workflow.add_edge("generate_answer", END)
    return workflow.compile()
```

Linear, no conditional routing, no checkpointer/persistence, no extra `edges.py`. `get_graph()` is called per request by the chat route.

### 6.6 `app/rag/loader.py`

`load_document(file_path) -> list[Document]`:

- raises `FileNotFoundError` if the path is not an existing file;
- `.pdf` → `PyPDFLoader`, `.docx` → `Docx2txtLoader` (extension lowercased, so `.PDF` works);
- anything else → `ValueError` listing the rejected extension.

### 6.7 `app/rag/chunking.py`

`split_documents(documents) -> list[Document]` uses `RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)`; returns `[]` for empty input. Chunk metadata (including `source`) is carried over by the splitter.

### 6.8 `app/rag/vector_store.py`

| Name | Purpose |
| --- | --- |
| `CHROMA_DIR` | `<project>/chroma_db`, resolved from the file location so it does not depend on the working directory |
| `COLLECTION_NAME = "documents"` | Single shared collection |
| `EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"` | Local, free embeddings, CPU, normalized vectors |
| `_get_embeddings()` | `@lru_cache(maxsize=1)` so the model loads once |
| `get_vector_store()` | `@lru_cache(maxsize=1)`; creates the directory, opens/creates the persistent Chroma collection |
| `retrieve_documents(question, k=4)` | `similarity_search` helper (unused by the graph) |
| `add_documents(documents)` | Delegates to `Chroma.add_documents`; used by ingestion |

`langchain-chroma` writes to disk directly, so there is no explicit `persist()` call.

### 6.9 `app/services/ingestion_service.py`

`ingest_document(file_path) -> int` is the only place the three RAG steps are chained: `load_document` → `split_documents` → `add_documents`, returning the chunk count (`0` when nothing was produced). No FastAPI or LangGraph code here.

### 6.10 `app/schemas/document.py`

`DocumentUploadResponse` with `filename: str`, `chunks_stored: int`, `message: str`. Used as the upload route's `response_model`.

The chat route defines `QuestionRequest(question: str)` inline in `chat_route.py` and returns a plain `{"answer": ...}` dict; there is no dedicated chat schema module.

### 6.11 Routes

| File | Router prefix | Endpoint | Notes |
| --- | --- | --- | --- |
| `health_route.py` | `/health` | `GET /health/` | Returns `{"Status": "Healthy"}` |
| `documents_route.py` | `/documents` | `POST /documents/upload` | `file: UploadFile = File(...)` |
| `chat_route.py` | `/chat` | `POST /chat/ask` | Body: `{"question": str}` |

`app/routes/__init__.py` exports all three routers as `health_router`, `documents_router`, `chat_router`; `app/main.py` imports and mounts all three.

Upload route details (`documents_route.py`):

- accepted extensions: `.pdf`, `.docx`;
- filename on disk: `uuid4().hex + original extension` — no overwrites, no path traversal from the client name;
- saves with `shutil.copyfileobj`, closes the upload in `finally`;
- `400` unsupported type, `500` save failure, `500` ingestion failure (exception text included);
- success message: `"Document uploaded and stored successfully."`.

Chat route details (`chat_route.py`):

- invokes the graph with `{"question": ..., "context": "", "answer": ""}`;
- any exception → `500` with `"Failed to generate an answer: ..."`;
- returns the `answer` from the final state.

### 6.12 `app/main.py`

```python
app = FastAPI(title=settings.APP_NAME)
app.include_router(health_router)
app.include_router(documents_router)
app.include_router(chat_router)
```

OpenAPI paths currently exposed: `/health/`, `/documents/upload`, `/chat/ask` (verified with FastAPI 0.162.5, where routers appear as `_IncludedRouter` objects but are listed in `app.openapi()`).

### 6.13 `frontend/streamlit_app.py`

- `API_URL = "http://127.0.0.1:8000"`, `UPLOAD_URL = .../documents/upload`, `ASK_URL = .../chat/ask`, `TIMEOUT = 120`.
- Sidebar: `st.file_uploader` restricted to `pdf`/`docx`, then a multipart `requests.post` with field `file`. On success it stores `filename` and `chunks_stored` in `session_state` and shows them as the active document.
- Main area: renders `st.session_state.messages`, then `st.chat_input`; each question is posted as JSON, the answer appended, and both turns re-rendered so history survives Streamlit reruns.
- Error handling: connection errors and non-200 responses are displayed as text using the backend `detail`, raw body, or a connection message; the app does not crash.
- The frontend does not filter questions by the "active document" — the backend always searches the single shared collection.

---

## 7. API reference

Base URL: `http://127.0.0.1:8000` — interactive docs at `/docs`.

### `GET /health/`

Response `200`:

```json
{ "Status": "Healthy" }
```

### `POST /documents/upload`

`multipart/form-data`, field name `file`.

```bash
curl.exe -X POST "http://127.0.0.1:8000/documents/upload" -F "file=@C:\docs\report.pdf"
```

`200` response (`DocumentUploadResponse`):

```json
{
  "filename": "report.pdf",
  "chunks_stored": 24,
  "message": "Document uploaded and stored successfully."
}
```

| Status | When | `detail` example |
| --- | --- | --- |
| 400 | extension not `.pdf`/`.docx` | `Only PDF and DOCX files are allowed.` |
| 422 | `file` field missing (FastAPI validation) | — |
| 500 | file could not be written | `Could not save the uploaded file: ...` |
| 500 | load/split/embed/store failed | `Failed to process the document: ...` |

### `POST /chat/ask`

Body: `application/json`

```bash
curl.exe -X POST "http://127.0.0.1:8000/chat/ask" -H "Content-Type: application/json" -d "{\"question\": \"What is the document about?\"}"
```

`200` response:

```json
{ "answer": "..." }
```

| Status | When | `detail` example |
| --- | --- | --- |
| 422 | body missing/invalid `question` | — |
| 500 | retrieval or LLM failure | `Failed to generate an answer: ...` |

With an empty collection, the request still returns `200` and the answer is the fixed text: `I could not find any relevant information in the uploaded documents.`

---

## 8. Stored data and tuning values

| Item | Value | Where |
| --- | --- | --- |
| Upload directory | `uploads/` (created if missing) | `documents_route.py` |
| Upload filename | `uuid4` hex + extension | `documents_route.py` |
| Chunk size | 1000 characters | `chunking.py` |
| Chunk overlap | 200 characters | `chunking.py` |
| Retrieval depth | top 4 chunks | `nodes.py` |
| Embedding model | `sentence-transformers/all-MiniLM-L6-v2` (local, CPU, normalized) | `vector_store.py` |
| Vector store | Chroma, persistent at `chroma_db/` | `vector_store.py` |
| Collection | `documents` (single, shared) | `vector_store.py` |
| LLM temperature | 0 | `llm.py` |

Current on-disk state at the time of writing: `chroma_db/chroma.sqlite3` plus one segment folder, and two PDFs in `uploads/`. That indicates the upload path has been exercised at least twice (my inference from the files present; I did not re-run ingestion).

---

## 9. Setup and run

### Prerequisites

- Python 3.10.9 (the `venv` in this project)
- A free Groq API key
- Windows PowerShell examples below; the same commands work with `source venv/bin/activate` on Unix

### Install

```powershell
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

`requirements.txt` is **incomplete** — see the next section for packages the code imports that it does not list.

### Configure

Create `.env` in the project root with `APP_NAME`, `GROQ_API_KEY`, `GROQ_MODEL` (see section 4). The first request also downloads the embedding model into the HuggingFace cache, so the first upload is slower.

### Run the backend

```powershell
.\venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Serves on `http://127.0.0.1:8000` (docs at `/docs`).

### Run the frontend (second terminal)

```powershell
.\venv\Scripts\python.exe -m streamlit run frontend/streamlit_app.py
```

Streamlit opens a browser tab (default `http://localhost:8501`) and talks to the backend over `127.0.0.1:8000`; the backend must be running first.

### Recommended smoke test

1. `GET http://127.0.0.1:8000/health/` → `{"Status": "Healthy"}`.
2. Upload a small PDF in the sidebar → expect the success message and a chunk count.
3. Ask a question whose answer is in the PDF → expect an answer; ask something unrelated → expect the "could not find" style answer.

---

## 10. Dependencies: what is used vs. what is listed

`requirements.txt` currently contains:

```text
fastapi
langchain
langgraph
pydantic
langchain-groq
chromadb
langchain-chroma
langchain-huggingface
sentence-transformers
```

Packages the code imports (or FastAPI requires) that are **not listed**:

| Package | Needed by |
| --- | --- |
| `python-dotenv` | `app/llm/llm.py` |
| `pydantic-settings` | `app/core/config.py` |
| `python-multipart` | `FastAPI` + `UploadFile/File` in `documents_route.py` |
| `langchain-community` | `loader.py` (`PyPDFLoader`, `Docx2txtLoader`) |
| `pypdf` | `PyPDFLoader` runtime |
| `docx2txt` | `Docx2txtLoader` runtime — **currently not installed** |
| `langchain-text-splitters` | `chunking.py` |
| `uvicorn` | running the API |
| `requests` | Streamlit frontend |
| `streamlit` | frontend |

`langchain-core` comes in transitively. No versions are pinned, so a fresh install can pick up breaking changes.

---

## 11. Design decisions and constraints honoured

- **RAG separate from orchestration:** loading, splitting, embedding, storing, and retrieval live in `app/rag/`; LangGraph only wires retrieval and generation in `app/graph/`.
- **Free tier / local:** embeddings run locally with Sentence Transformers on CPU; only answer generation calls a hosted API (Groq free tier).
- **No SQL database or ORM.**
- **No hardcoded credentials or model names:** all three values come from `.env` via `Settings`.
- **Single provider:** only Groq is implemented; no OpenRouter or fallback chain.
- **Minimal abstractions:** plain functions, one TypedDict state, one linear graph, one ingestion service, no repository/service layers beyond that.
- **Per-node partial state:** nodes return only the keys they update.
- **Paths independent of working directory:** `chroma_db/` and `uploads/` are resolved from `__file__`.
- **Overwrite safety:** uploads are uuid-named on disk.

---

## 12. Known limitations and risks

1. **DOCX ingestion is broken in this environment:** `docx2txt` is not installed, so `Docx2txtLoader` raises at load time and the route returns `500 Failed to process the document: ...`. PDFs work.
2. **`requirements.txt` is incomplete** (section 10); a clean machine following it will fail at startup (`pydantic_settings`, `python-dotenv`, `python-multipart`) or on first upload (`pypdf`, `langchain-community`, `langchain-text-splitters`).
3. **One global collection:** all uploads from all users land in `documents`. There is no per-document, per-session, or per-user filtering, and re-uploading the same file duplicates its chunks, which can crowd out other documents in the top-4 results.
4. **No delete or reset:** there is no endpoint or script to remove a document, drop the collection, or list stored documents.
5. **Orphan files:** a failed ingestion leaves the saved file in `uploads/`; nothing cleans up `uploads/` or reports disk growth.
6. **Error text is exposed:** `500` responses include the raw exception string (may leak internal paths/stack-derived messages).
7. **No authentication or size limits:** anyone who can reach the API can upload and query; there is no max file size, page limit, or rate limit.
8. **Synchronous work on request threads:** ingestion and LLM calls are blocking `def` endpoints (FastAPI runs them in a threadpool). Fine for local use; a busy deployment would need a queue/background task.
9. **No conversation memory in the backend:** `/chat/ask` is stateless — each question is answered independently; chat history exists only in Streamlit's session state and is lost on restart.
10. **First-run latency:** the embedding model is downloaded/loaded on first use, and `lru_cache` means a given process keeps one model and one Chroma client for its lifetime.
11. **CORS is not configured.** Not needed for this Streamlit design (requests are server-side), but a browser-side JS client would be blocked.
12. **No tests, no linting/formatting config, not a git repository, and no `.gitignore`.** `.env`, `venv/`, `chroma_db/`, and `uploads/` should be ignored before committing anywhere.
13. **Coupling between settings and startup:** because `Settings()` runs at import, a missing `.env` value prevents even `/health/` from starting.

---

## 13. Verification status

What was actually checked during development (2026-11-27):

| Area | Check | Result |
| --- | --- | --- |
| Syntax | `py_compile` on every produced Python file | passed |
| Routes | FastAPI app import + `app.openapi()['paths']` | `/chat/ask`, `/documents/upload`, `/health/` |
| Nodes | stubbed vector store + LLM | `{"context": ...}` and `{"answer": ...}` only; empty-context guard returns fixed message |
| Graph | stubbed deps, real LangGraph | edges `__start__ → retrieve_documents → generate_answer → __end__`; full invoke returned context and answer |
| Upload route | stubbed ingestion, direct call | 400 on `.txt`, success shape correct, unique uuid filenames, 500 on ingestion failure |
| Chat route | stubbed graph | `{'answer': ...}`, state passed with all three fields, 500 on failure |
| Ingestion service | stubbed RAG functions | `2` chunks stored path and `0` empty path |
| Frontend | `py_compile`, endpoint paths compared to backend OpenAPI | syntax ok, paths match |
| Real end-to-end | not run by me (no live Groq request) | unverified |

The presence of `chroma_db/chroma.sqlite3` (with a segment folder) and two PDFs in `uploads/` suggests manual uploads have been performed and persisted (my inference).

---

## 14. Suggested next steps

Ordered by impact and keeping the project simple:

1. **Fix DOCX support:** install `docx2txt` and add it (plus every missing package from section 10) to `requirements.txt` under `app/rag/`.
2. **Pin versions** in `requirements.txt` (or generate one with `pip freeze`) so the project is reproducible.
3. **Add per-document isolation:** store a document id in chunk metadata and accept it (or a session id) in `/chat/ask` so answers come from the intended document. This is the main correctness limit today.
4. **Add `DELETE /documents/{id}`** (and/or a reset) plus cleanup of `uploads/` on failure.
5. **Return structured errors:** log the exception server-side and return a short message, instead of putting raw exception text in `detail`.
6. **Limit upload size/type server-side** and reject empty documents with a `400` rather than a silent `chunks_stored: 0`.
7. **Add a few pytest tests** for `loader`, `chunking`, `ingestion_service`, and the two routes (stub the LLM/Chroma as done above).
8. **Add `.gitignore`** with `.env`, `venv/`, `chroma_db/`, `uploads/`, `__pycache__/` before version-controlling the project.
9. **Optional UI touches:** show/clear chat history, display the active document name in the chat header, disable the chat input until a document is ingested.

---

*Documentation generated from a full read of the repository on 2026-11-27. Configuration values inside `.env` are intentionally not reproduced here.*
