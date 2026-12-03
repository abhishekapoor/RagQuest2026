# RagQuest 🚀
### Hybrid Retrieval-Augmented Generation (RAG) System

RagQuest is an AI-powered enterprise knowledge assistant that combines **semantic search, reranking, structured SQL retrieval, and Large Language Models (LLMs)** to answer questions using information from multiple data sources.

Built with FastAPI, React, ChromaDB, SQLite, Sentence Transformers, and Google Gemini, RagQuest provides evidence-grounded answers with source citations.

---

## ✨ Features

- **Hybrid Retrieval:** Combines vector-based semantic search with structured SQL queries.
- **Semantic Search:** Retrieves relevant information using Sentence Transformer embeddings.
- **Reranking:** Improves retrieval relevance using a CrossEncoder model.
- **Query Routing:** Classifies user questions into VECTOR, SQL, or HYBRID retrieval routes.
- **Structured Data Retrieval:** Uses SQLite to retrieve exact records from relational data.
- **LLM-Powered Answers:** Uses Google Gemini to generate natural-language responses.
- **Evidence-Grounded Responses:** Uses retrieved documents and SQL records to support answers.
- **Source Citations:** Provides references to the underlying evidence.
- **REST API:** Exposes functionality through FastAPI endpoints.
- **Interactive Frontend:** React-based interface for querying the knowledge base.

---

## 🏗️ Architecture

```text
                  User
                   |
                   v
             React Frontend
                   |
                   v
              FastAPI API
                   |
                   v
              Query Router
                   |
          +--------+--------+
          |        |        |
          v        v        v
        VECTOR    SQL     HYBRID
          |        |        |
          v        v        v
       ChromaDB  SQLite   Combined
          |        |      Retrieval
          v        v        |
       Semantic  Structured|
        Search    Search   |
          |        |       |
          +--------+-------+
                   |
                   v
              Reranking
                   |
                   v
             Google Gemini
                   |
                   v
           Evidence-Based
                Answer
                   |
                   v
              User Response
```

---

## 🛠️ Tech Stack

| Component | Technology |
|---|---|
| Frontend | React, Vite |
| Backend | Python, FastAPI |
| Vector Database | ChromaDB |
| Structured Database | SQLite |
| Embeddings | Sentence Transformers |
| Embedding Model | all-MiniLM-L6-v2 |
| Reranking | CrossEncoder |
| Reranker Model | cross-encoder/ms-marco-MiniLM-L-6-v2 |
| LLM | Google Gemini |
| API Server | Uvicorn |

---

## 📁 Project Structure

```text
RagQuest2026/
│
├── backend/
│   └── app/
│       ├── ingestion/
│       │   ├── document_extractor.py
│       │   ├── email_extractor.py
│       │   ├── log_extractor.py
│       │   └── slack_extractor.py
│       │
│       ├── retrieval/
│       │   ├── hybrid_pipeline.py
│       │   ├── query_router.py
│       │   ├── semantic_search.py
│       │   ├── vector_store.py
│       │   ├── reranker.py
│       │   ├── rag_pipeline.py
│       │   └── sql_search.py
│       │
│       ├── routes/
│       └── main.py
│
├── frontend/
│
├── data/                 # Local demo dataset
├── chroma_db/            # Local vector database
├── requirements.txt
├── .env.example
└── .gitignore
```

*Generated databases and datasets are kept outside the source-code repository.*

---

## ⚙️ Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/abhishekapoor/RagQuest2026.git
cd RagQuest2026
```

### 2. Create a Python virtual environment

```bash
python -m venv backend/.venv
```

Activate it on Windows:

```powershell
backend\.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file in the project root:

```env
GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL=gemini-3.5-flash-lite
```

Never commit your `.env` file or expose API keys publicly.

### 5. Prepare the dataset

Place the demo dataset in the expected local directory:

```text
data/
└── mwi_dataset/
    └── database/
        └── mwi_enterprise.db
```

The ChromaDB collection must also be populated using the ingestion pipeline before querying the knowledge base.

**Note:** Dataset files and generated vector database files are not included in this GitHub repository.

### 6. Start the backend

From the project root:

```powershell
cd backend
python -m uvicorn app.main:app --reload
```

Backend:

```text
http://localhost:8000
```

API documentation:

```text
http://localhost:8000/docs
```

Health check:

```text
http://localhost:8000/api/health
```

---

## 🔌 API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/health` | Check API health |
| POST | `/api/chat` | Submit a question to RagQuest |

### Chat Request

```json
{
  "question": "What information is available about the requested transaction?"
}
```

### Example Response Structure

```json
{
  "route": "HYBRID",
  "reason": "Combined retrieval required",
  "answer": "Generated evidence-grounded answer...",
  "sql": null,
  "documents": []
}
```

The actual response fields depend on the retrieval route and available evidence.

---

## 🚀 Deployment

The planned public-demo deployment architecture is:

| Service | Platform |
|---|---|
| Frontend | Vercel |
| Backend API | Render |
| Persistent Vector Database | Render Persistent Disk |
| Structured Database | SQLite on persistent storage |
| LLM | Google Gemini API |

Deployment requires configuring environment variables, persistent storage, frontend API connectivity, and CORS.

---

## 🔐 Security

- API credentials are stored in environment variables.
- Database queries use read-only SQLite connections.
- SQL execution is restricted to read operations.
- Dataset and generated database files are excluded from the source repository.
- Public deployment should use synthetic or anonymized demo data.

---

## 🎯 Project Objective

The goal of RagQuest is to demonstrate how enterprise knowledge systems can combine unstructured and structured data retrieval to provide accurate, contextual, and explainable answers.

Rather than relying exclusively on vector search, RagQuest combines multiple retrieval strategies to improve answer relevance and factual grounding.

---

## 👨‍💻 Author

**Abhishek Kapoor**

GitHub: [@abhishekapoor](https://github.com/abhishekapoor)

---

*RagQuest — Making enterprise knowledge searchable, contextual, and actionable.*
