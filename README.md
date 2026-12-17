# SYNTRIX AI – Mining Document Intelligence Platform

An AI-powered platform that transforms complex geological and mining documents into searchable, structured, and actionable information using Retrieval-Augmented Generation (RAG), Optical Character Recognition (OCR), Large Language Models (LLMs), and vector search.

## Overview

Mining organizations work with large volumes of technical documents, including geological reports, production records, inspection documents, and operational data.

Finding specific information in these documents manually can be time-consuming and difficult.

**SYNTRIX AI** addresses this challenge by providing an intelligent document processing and knowledge management platform.

Users can upload mining documents, extract information, validate data, search document contents, ask questions in natural language, detect conflicting information, and generate reports.

The platform combines traditional document processing techniques with modern AI technologies to make mining information easier to access and understand.

## Key Features

### 1. Intelligent Document Management
- Upload and manage mining-related documents.
- Extract content from supported document formats.
- Organize documents for future retrieval.
- Maintain a searchable document knowledge base.

### 2. OCR and Data Extraction
- Extract text from scanned documents and images.
- Process structured and unstructured document content.
- Convert extracted information into usable data.
- Support document analysis and information extraction.

### 3. RAG-Based Question Answering
- Ask questions using natural language.
- Retrieve relevant information from uploaded documents.
- Generate context-aware responses using an LLM.
- Connect answers with retrieved document evidence.

### 4. Semantic Search
- Generate document embeddings using Sentence Transformers.
- Store and search vector representations using FAISS.
- Retrieve relevant document chunks based on semantic similarity.
- Improve information discovery beyond simple keyword matching.

### 5. Data Validation and Conflict Detection
- Validate extracted information.
- Identify conflicting information across documents.
- Support evidence-based document analysis.
- Help users review inconsistencies.

### 6. AI-Powered Reports and Summarization
- Generate document summaries.
- Produce reports from available mining information.
- Extract important insights from documents.
- Present information in a structured format.

### 7. Analytics and User Management
- Dashboard for mining information.
- Document and knowledge-base management.
- Analytics and word-cloud visualizations.
- User management and role-based access control.
- Notification and official-query modules.

## How SYNTRIX AI Works

The platform follows a document intelligence pipeline:

1. **Document Upload:** Users upload mining and geological documents.
2. **Text Extraction:** Extraction services and OCR process document contents.
3. **Data Processing:** Extracted information is cleaned, validated, and organized.
4. **Chunking:** Documents are divided into smaller text segments.
5. **Embedding Generation:** Sentence Transformers convert text segments into vector embeddings.
6. **Vector Storage:** FAISS stores the embeddings for efficient similarity search.
7. **Retrieval:** Relevant document chunks are retrieved based on the user's question.
8. **AI Generation:** The retrieved context is provided to an LLM through the RAG pipeline.
9. **Response Generation:** The platform generates an answer based on the retrieved information.

## System Architecture

```text
             USER
               |
               v
       REACT FRONTEND
               |
               v
         FASTAPI BACKEND
               |
       +-------+--------+
       |                |
       v                v
 DOCUMENT PROCESSING   DATABASE
       |                |
       v                v
   OCR / EXTRACTION   MySQL
       |
       v
  TEXT CHUNKING
       |
       v
 EMBEDDING GENERATION
       |
       v
   FAISS VECTOR DB
       |
       v
  SEMANTIC RETRIEVAL
       |
       v
     RAG PIPELINE
       |
       v
   GROQ LLM SERVICE
       |
       v
  AI-GENERATED ANSWERS
       |
       v
   REACT FRONTEND
```

## Technology Stack

| Category | Technologies |
|---|---|
| Frontend | React.js, JavaScript |
| Build Tool | Vite |
| Styling | Tailwind CSS |
| Backend | Python, FastAPI |
| Database | MySQL |
| Vector Database | FAISS |
| Embeddings | Sentence Transformers |
| Embedding Model | all-MiniLM-L6-v2 |
| LLM Integration | Groq API |
| Language Model | Llama 3.3 70B Versatile |
| Document Processing | PyMuPDF, OCR, OpenPyXL |
| AI Architecture | Retrieval-Augmented Generation |
| Deployment Support | Docker, Docker Compose |
| Authentication | JWT |

## Project Structure

```text
syntrix-ai/
│
├── README.md
│
└── terracroma-platform/
    │
    ├── backend/
    │   ├── app/
    │   │   ├── api/
    │   │   │   └── routes/
    │   │   ├── core/
    │   │   ├── models/
    │   │   ├── schemas/
    │   │   └── services/
    │   │
    │   ├── tests/
    │   ├── requirements.txt
    │   └── Dockerfile
    │
    ├── frontend/
    │   ├── public/
    │   ├── src/
    │   │   ├── api/
    │   │   ├── components/
    │   │   ├── context/
    │   │   └── pages/
    │   ├── package.json
    │   └── Dockerfile
    │
    ├── docker-compose.yml
    ├── README.md
    └── .env.example
```

## Installation and Setup

### Prerequisites

Make sure you have installed:

- Python 3.10+
- Node.js and npm
- MySQL 8+
- Git
- Docker (optional)

### 1. Clone the Repository

```bash
git clone https://github.com/skmuzamill90-eng/syntrix-ai.git
```

```bash
cd syntrix-ai/terracroma-platform
```

### 2. Backend Setup

Open a terminal:

```bash
cd backend
```

Create a virtual environment:

```bash
python -m venv venv
```

Activate it on Windows:

```powershell
venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Configure your environment variables using the provided `.env.example` as a reference. Set up your database credentials and required API keys.

Start the backend:

```bash
uvicorn app.main:app --reload
```

Backend API documentation:

```text
http://127.0.0.1:8000/docs
```

### 3. Frontend Setup

Open another terminal:

```bash
cd frontend
```

Install dependencies:

```bash
npm install
```

Start the frontend:

```bash
npm run dev
```

Open the local URL displayed by Vite in your browser.

### 4. Docker Setup (Optional)

From the `terracroma-platform` directory:

```bash
docker compose up --build
```

Make sure the required environment variables and services are configured before starting the containers.

## Important Configuration

The application requires appropriate configuration for:

- MySQL database connection.
- Groq API access.
- JWT authentication settings.
- FAISS vector index storage.
- Document upload and report storage.
- Backend and frontend API communication.

Refer to the `.env.example` files for the expected configuration variables.

**Security:** Never upload actual API keys, passwords, private documents, or production credentials to GitHub.

## Project Objectives

- Reduce manual effort in mining document analysis.
- Make geological information easier to search and retrieve.
- Enable natural-language interaction with mining documents.
- Improve information accessibility through semantic search.
- Support structured reporting and document intelligence.
- Provide an integrated platform for mining-related knowledge management.

## Future Enhancements

- Improve retrieval accuracy and response reliability.
- Add advanced document comparison capabilities.
- Optimize document processing and indexing performance.
- Expand support for additional mining document formats.
- Improve evidence traceability and source verification.
- Add more advanced analytics and visualization features.

## Project Information

**Project Name:** SYNTRIX AI

**Domain:** Artificial Intelligence | Mining Technology | Document Intelligence

**Core Concepts:** RAG, OCR, NLP, Semantic Search, Vector Databases, LLMs

**GitHub Repository:** https://github.com/skmuzamill90-eng/syntrix-ai

---

*Building intelligent solutions for mining document understanding and knowledge discovery.*
