# RagQuest 🚀
### Enterprise Multi-Source Hybrid RAG System

RagQuest is an evidence-grounded enterprise knowledge assistant for **Media Wave Interactive Pvt. Ltd. (MWI)** that investigates questions across **PDFs, DOCX/Markdown/TXT documents, corporate emails, email attachments, Slack conversations, system/audit logs, and structured SQLite records**.

Built with FastAPI, React, Tailwind CSS, ChromaDB, SQLite (FTS5 + read-only operational DB + conversation memory), Sentence Transformers, `sqlglot`, and Google Gemini (`google-genai`), every factual claim in RagQuest is linked to verifiable retrieved evidence.

---

## ✨ Key Features

- **Multi-Source Hybrid Retrieval (`SQL` / `VECTOR` / `HYBRID` / `MULTI_SOURCE`):** Searches across all relevant enterprise modalities (PDF/documents, emails, email attachments, Slack, system logs, and SQLite) with per-source candidate quotas so large log volumes (~48,000 log chunks) do not crowd out emails, policies, or Slack discussions.
- **Dense + Lexical Search with Reciprocal Rank Fusion (RRF):** Combines ChromaDB cosine semantic search (`all-MiniLM-L6-v2`) with a disk-backed SQLite FTS5 BM25 lexical index (`fts_index.db`, synced via paginated ChromaDB reads) using RRF (`RRF_K = 60`).
- **Cross-Encoder Reranking & Exact-Entity Preservation:** Reranks pooled multi-source candidates with `cross-encoder/ms-marco-MiniLM-L-6-v2` and preserves exact enterprise ID matches (`CR-*`, `PAY-*`, `EMP-*`, `AG-*`, `INC-*`, `TXN-*`) alongside blended relevance scoring.
- **Multi-Entity SQL Enrichment & Read-Only Text-to-SQL:** Automatically looks up discovered entity IDs in SQLite and falls back to schema-aware Gemini Text-to-SQL validated via `sqlglot` AST parsing and enforced with SQLite `?mode=ro` + `set_authorizer`.
- **Evidence-Grounded Answer Generation:** Generates polished Markdown answers with strict grounding rules (distinguishing DB facts from emails/Slack/logs, surfacing conflicts, separating requested vs. completed events) and retry/backoff handling for Gemini API errors.
- **Conversation Memory & Ambiguity Handling:** Persists isolated conversation threads (`chat_memory.db`), resolves follow-up references, and asks clarification questions (`CLARIFICATION` route) instead of guessing ambiguous references (e.g., an unestablished "second payout").
- **Interactive Citations & Grouped Evidence Inspector:** React UI renders color-coded clickable inline citation chips, a grouped **Sources / Evidence** panel (`PDF Documents`, `Documents`, `Emails`, `Email Attachments`, `Slack Messages`, `System Logs`, `SQL Database Records`), inline PDF page links, and a live **Source Detail Modal** displaying full emails, attachments, Slack threads, surrounding log lines, and SQL records.

---

## 🏗️ Architecture

```mermaid
flowchart TD
    U[User Question + conversation_id] --> M[SQLite Conversation Memory<br/>chat_memory.db]
    M --> R1[Follow-up & Ambiguity Resolver<br/>Gemini]
    R1 -->|Ambiguous| CL[CLARIFICATION Response]
    R1 -->|Standalone Question| RT[QueryRouter<br/>SQL / VECTOR / HYBRID / MULTI_SOURCE]

    RT -->|VECTOR / HYBRID / MULTI_SOURCE| MS[Multi-Source Retrieval<br/>document, email, email_attachment, slack, log]
    MS --> VS[ChromaDB Vector Search<br/>all-MiniLM-L6-v2]
    MS --> LS[SQLite FTS5 BM25 Search<br/>fts_index.db]
    VS --> RRF[Reciprocal Rank Fusion +<br/>Log File Diversification]
    LS --> RRF
    RRF --> CE[CrossEncoder Reranker +<br/>Exact-Entity Preservation]
    CE --> DEDUP[Citation Deduplication &<br/>Evidence Aggregation]

    RT -->|SQL / HYBRID / MULTI_SOURCE| SQLP[Entity SQL Lookup &<br/>Gemini Text-to-SQL]
    DEDUP --> SQLP
    SQLP --> SG[sqlglot AST Validation +<br/>Read-Only SQLite Execution]

    DEDUP --> GEN[Grounded Gemini Answer<br/>Generation + Markdown Polish]
    SG --> GEN
    GEN --> API[FastAPI Structured Response<br/>answer + sources + sql + timings]
    API --> UI[React UI: Citation Chips +<br/>Grouped EvidencePanel + SourceDetailModal]
```

---

## 🛠️ Tech Stack

| Component | Technology |
|---|---|
| Frontend | React 19, Vite 8, Tailwind CSS v4, `react-markdown`, `remark-gfm`, `lucide-react` |
| Backend | Python, FastAPI, Uvicorn |
| Vector Database | ChromaDB (`chroma_db/`, `hnsw:space: cosine`) |
| Lexical Search | SQLite FTS5 BM25 (`fts_index.db`) |
| Operational Database | SQLite (`mwi_enterprise.db`, read-only URI + authorizer) |
| Conversation Memory | SQLite (`chat_memory.db`) |
| Embeddings | Sentence Transformers (`all-MiniLM-L6-v2`, cache-first loading) |
| Reranking | CrossEncoder (`cross-encoder/ms-marco-MiniLM-L-6-v2`, cache-first loading) |
| SQL Validation | `sqlglot` AST parser |
| LLM | Google Gemini (`google-genai`, default `gemini-3.5-flash-lite`) |

---

## 📁 Project Structure

```text
RagQuest2026/
├── backend/
│   ├── app/
│   │   ├── config.py                    # Centralized paths, quotas, logging & env settings
│   │   ├── chat_memory.py               # SQLite conversation persistence & ID validation
│   │   ├── main.py                      # FastAPI entrypoint (/api/chat, /api/health, history)
│   │   ├── ingestion/
│   │   │   ├── chunker.py               # Boundary-aware overlapping text chunker
│   │   │   ├── pdf_extractor.py         # Page-level PDF extractor
│   │   │   ├── document_extractor.py    # DOCX, Markdown, and TXT extractor
│   │   │   ├── email_extractor.py       # emails.json & attachment extractor
│   │   │   ├── slack_extractor.py       # Slack messages, channels & users extractor
│   │   │   ├── log_extractor.py         # .log, .json, and .csv log extractor
│   │   │   ├── embedding.py             # Cached SentenceTransformer wrapper
│   │   │   ├── database_inspection.py   # SQLite schema & range inspection utility
│   │   │   └── ingest_*.py              # Batch ingestion scripts for each modality
│   │   ├── retrieval/
│   │   │   ├── hybrid_pipeline.py       # End-to-end orchestration, entity lookup & grounding
│   │   │   ├── query_router.py          # 4-route Gemini classifier + heuristic fallback
│   │   │   ├── semantic_search.py       # Hybrid semantic + BM25 + RRF + CrossEncoder
│   │   │   ├── lexical_store.py         # Paginated-sync SQLite FTS5 BM25 engine
│   │   │   ├── vector_store.py          # ChromaDB client with paginated iter_batches()
│   │   │   ├── reranker.py              # Cached CrossEncoder wrapper
│   │   │   ├── gemini_sql.py            # Schema/value-aware Text-to-SQL + sqlglot guard
│   │   │   ├── sql_search.py            # Read-only SQLite execution + authorizer
│   │   │   ├── llm_client.py            # Centralized Gemini client with exponential backoff
│   │   │   └── rag_pipeline.py          # Standalone vector RAG helper
│   │   └── routes/
│   │       ├── pdf_viewer.py            # Inline PDF serving (/api/documents/{filename})
│   │       └── sources.py               # Live source detail endpoints (/api/sources/...)
│   └── tests/
│       ├── test_ragquest.py             # 12-test unit & integration suite
│       └── benchmark_eval.py            # Retrieval & citation benchmark evaluator
├── frontend/
│   └── src/
│       ├── api.js                       # Centralized backend API client
│       ├── App.jsx                      # Conversation sidebar state & backend history sync
│       └── components/
│           ├── ChatWindow.jsx           # Health status, starter prompts & chat stream
│           ├── ChatInput.jsx            # Question submission bar
│           ├── Message.jsx              # Markdown renderer + clickable citation chips
│           ├── EvidencePanel.jsx        # Grouped evidence cards & SQL results table
│           ├── SourceDetailModal.jsx    # Full source, thread, log-context & SQL inspector
│           └── Sidebar.jsx              # Multi-conversation management
└── requirements.txt
```

*Generated databases (`chroma_db/`, `fts_index.db`, `chat_memory.db`) and private datasets (`data/`) are excluded from Git via `.gitignore`.*

---

## ⚙️ Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/abhishekapoor/RagQuest2026.git
cd RagQuest2026
```

### 2. Create a Python virtual environment & install dependencies

```powershell
python -m venv backend\.venv
backend\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 3. Configure environment variables

Create a `.env` file in the project root:

```env
GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL=gemini-3.5-flash-lite
EMBEDDING_MODEL=all-MiniLM-L6-v2
```

Never commit `.env` or expose API keys.

### 4. Prepare the dataset & vector store

Place the MWI dataset under `data/mwi_dataset/` (`database/mwi_enterprise.db`, `documents/`, `emails/`, `logs/`, `slack/`). If `chroma_db/` is not yet populated, run the ingestion scripts from `backend/`:

```powershell
python -m app.ingestion.ingest_pdfs
python -m app.ingestion.ingest_documents
python -m app.ingestion.ingest_emails
python -m app.ingestion.ingest_slack
python -m app.ingestion.ingest_logs
```

`fts_index.db` automatically syncs from `chroma_db/` in paginated 500-chunk batches on first backend initialization.

### 5. Start the backend

From `backend/`:

```powershell
python -m uvicorn app.main:app --reload
```

- API: `http://127.0.0.1:8000`
- Swagger Docs: `http://127.0.0.1:8000/docs`
- Health Check: `http://127.0.0.1:8000/api/health`

### 6. Start the frontend

From `frontend/`:

```powershell
npm install
npm run dev
```

Frontend runs at `http://localhost:5173` (CORS enabled for `localhost:5173` and `127.0.0.1:5173`).

---

## 🔌 API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health` | Reports API status, ChromaDB vector count, FTS5 lexical count, DB availability, and LLM configuration |
| `POST` | `/api/chat` | Executes follow-up resolution, routing, multi-source retrieval, SQL lookup, and grounded answer generation |
| `GET` | `/api/conversations/{conversation_id}/history` | Retrieves persisted messages and evidence metadata for a conversation |
| `GET` | `/api/documents/{filename}` | Serves PDF files inline for page-level citations (`#page=N`) |
| `GET` | `/api/sources/email/{email_id}` | Returns full email body, headers, and thread messages |
| `GET` | `/api/sources/email_attachment/{record_id}` | Returns full attachment content and parent email metadata |
| `GET` | `/api/sources/slack/{message_id}` | Returns Slack message, user/channel metadata, and thread replies |
| `GET` | `/api/sources/log/{record_id}` | Returns target log line with surrounding context lines |
| `GET` | `/api/sources/document/{filename}` | Returns extracted PDF page or DOCX/MD/TXT section content |
| `GET` | `/api/sources/sql/{table}:{pk}` | Returns the verified read-only SQLite record |

### Example Chat Request & Response

**Request (`POST /api/chat`):**

```json
{
  "question": "What happened to creator CR-208's Q3 payout?",
  "conversation_id": "conv-1733210000000-a1b2c"
}
```

**Response:**

```json
{
  "conversation_id": "conv-1733210000000-a1b2c",
  "route": "MULTI_SOURCE",
  "reason": "Requires policy, email approvals, Slack discussions, logs, and SQL payout/creator records.",
  "sources_searched": ["pdf/document", "email", "email_attachment", "slack", "log", "sql"],
  "answer": "### Executive Summary\n...",
  "sources": [
    {
      "source_type": "email",
      "source_id": "EM-0014",
      "filename": "emails.json",
      "citation": "[EMAIL: EM-0014]",
      "snippet": "...",
      "relevance_score": 0.992,
      "distance": 0.448,
      "matched_via": ["semantic", "bm25"],
      "metadata": {}
    }
  ],
  "sql": {
    "query": "SELECT ...",
    "row_count": 2,
    "records": [],
    "truncated": false
  },
  "timings": {
    "retrieval_ms": 5288.3,
    "generation_ms": 1120.4,
    "total_ms": 6420.1
  }
}
```

---

## 🧪 Testing and Evaluation

Run the backend test suite (12 unit & integration tests covering all source types, SQL safety, ambiguity handling, conversation isolation, source endpoints, and API schema):

```powershell
backend\.venv\Scripts\python.exe -m unittest discover -s backend/tests -p "test_*.py" -v
```

Run the benchmark evaluation script:

```powershell
# Offline retrieval coverage, relevance, citation precision & latency
backend\.venv\Scripts\python.exe backend/tests/benchmark_eval.py

# Live end-to-end evaluation including Gemini generation latency
backend\.venv\Scripts\python.exe backend/tests/benchmark_eval.py --live-llm
```

Lint and build the frontend:

```powershell
cd frontend
npm run lint
npm run build
```

---

## 🔐 Security

- `GEMINI_API_KEY` and `.env` remain excluded from version control.
- All operational SQLite queries use `?mode=ro`, `set_authorizer` read-only restrictions, `sqlglot` single-`SELECT` AST validation, and parameterized queries for entity lookups.
- `conversation_id` and file paths are strictly validated against traversal (`Path.is_relative_to`) and pattern constraints.
- Unexpected internal exceptions log server-side without exposing tracebacks or secrets in HTTP error responses.

---

## 👨‍💻 Author

**Abhishek Kapoor**

GitHub: [@abhishekapoor](https://github.com/abhishekapoor)
