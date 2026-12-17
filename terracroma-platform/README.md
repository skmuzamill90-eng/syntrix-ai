# SYNTRIX — AI-Powered Mining Intelligence

An enterprise Generative AI + Retrieval-Augmented Generation (RAG) platform built for **CMPDI / CIL** mining and geological operations.

## Architecture Overview

- **Frontend**: React.js (Vite), Tailwind CSS, Recharts, Lucide Icons, Axios, React Router (16 enterprise modules)
- **Backend**: Python FastAPI, Pydantic v2, SQLAlchemy, JWT Authentication + RBAC
- **Database**: MySQL 8+ (structured records, metadata, validation, conflicts, audit logs, chat history)
- **Generative AI & RAG**: Groq API, LangChain orchestration, Sentence Transformers (`all-MiniLM-L6-v2`), FAISS Vector Database, Hybrid Search (Semantic + BM25/Keyword + Metadata filters)
- **Document Intelligence & OCR**: PyMuPDF (`fitz`), `pdfplumber`, `python-docx`, `openpyxl`, `pandas`, `pytesseract` (Tesseract OCR)
- **Automated Reporting**: ReportLab (PDF), `python-docx` (DOCX), Matplotlib charts

### Document upload and processing

The upload API streams the file to the existing storage directory, registers its SHA-256 and metadata in the configured database, and returns before extraction and indexing finish. A single in-process worker performs extraction, optional OCR, metadata extraction, chunking, embeddings, and incremental FAISS insertion. The document list reports the current stage; `processed` means AI-ready and `failed` exposes a retry action.

The worker is intentionally single-concurrency for laptop memory and FAISS write safety. Non-terminal document statuses are stored in the database and re-queued when the API starts again. This avoids adding a broker for the local deployment, but it is not a distributed durable queue; deployments with multiple backend replicas or stronger job-delivery guarantees should use a shared worker queue.

`DATABASE_URL` now selects the actual backend connection: SQLite for local development or MySQL when configured (including Docker Compose). The current workspace has no running MySQL service, so MySQL connectivity still needs to be verified in the target deployment.

---

## Quick Start with Docker Compose

1. Copy environment template and add your Groq API key:
   ```bash
   cp .env.example .env
   # Set GROQ_API_KEY to your own key to enable Groq-powered answers
   ```
   On Windows PowerShell, use `Copy-Item .env.example .env`. The template contains placeholders only; replace the database and JWT secrets before deployment.
2. Launch MySQL 8, FastAPI Backend, and React Frontend:
   ```bash
   docker-compose up --build
   ```
3. Access the platform:
   - **Frontend UI**: http://localhost:5173
   - **Backend API Docs (Swagger)**: http://localhost:8000/docs
   - **Default Admin Login**: `admin@syntrix.ai` / `Admin@123` (seeded on startup)

---

## Local Development Setup

### 1. Prerequisites
- Python 3.11+
- Node.js 18+
- MySQL 8.0+
- Tesseract OCR (`sudo apt-get install tesseract-ocr poppler-utils`)

### 2. Backend Setup
```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# Update DATABASE_URL and GROQ_API_KEY in backend/.env
uvicorn app.main:app --reload --port 8000
```

### 3. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```

### 4. Running Tests
```bash
cd backend
pytest tests/ -v
```
