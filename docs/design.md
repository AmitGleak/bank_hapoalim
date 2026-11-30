# Deposit Operations: Design

## Components

The arrows show who talks to whom, or where information goes.

```mermaid
%%{init: {"layout": "dagre"}}%%
flowchart LR
  FRONTEND["«component»<br/><b>Frontend</b>"]
  BACKEND["«component»<br/><b>Backend</b>"]
  DB[("«database»<br/><b>Database</b>")]
  QUEUE[["«component»<br/><b>Message queue</b>"]]
  SEARCH[("«database»<br/><b>Policy search</b>")]
  POLICIES["«artifact»<br/><b>Policy documents</b>"]
  AI["«external service»<br/><b>AI assistant</b>"]

  FRONTEND --> BACKEND
  BACKEND --> DB
  BACKEND <--> QUEUE
  BACKEND --> AI
  BACKEND --> SEARCH
  POLICIES -->|"loaded into"| SEARCH
```

## Technologies

| Component | Technology | Used for |
|---|---|---|
| **Frontend** | React, TypeScript | Web screens, in Hebrew (right to left) |
| | React Router | Moving between screens |
| | TanStack Query | Fetching data and refreshing it on screen |
| | Vite | Running and building the web app |
| | Vitest, Testing Library | Automated tests |
| | oxlint | Code checks |
| **Backend** | Python, FastAPI, Uvicorn | The application server and its rules |
| | SQLAlchemy, asyncpg | Reading and writing the database |
| | aiokafka | Sending and receiving queued tasks |
| | openpyxl | Reading Excel files |
| | Elasticsearch Python client | Searching the policies |
| | sentence-transformers, PyTorch (CUDA when available) | Turning text into numbers that capture its meaning |
| | Multilingual MiniLM model | The language model behind those numbers (handles Hebrew) |
| | Anthropic Python SDK | Connecting to the AI assistant |
| | Pydantic Settings, PyYAML | Configuration and policy document details |
| | pytest | Automated tests |
| | uv | Installing and running the Python code |
| **Database** | PostgreSQL 16 | Files, deposits, users and history |
| **Message queue** | Apache Kafka 3.8 | A waiting line of tasks |
| **Policy search** | Elasticsearch 9.5 | Finding relevant policy passages |
| **Policy documents** | Markdown files | The bank's (mock) policies, in Hebrew |
| **AI assistant** | Claude Haiku 5.5 (Anthropic API) | Answering questions about deposits and policies |
| **Infrastructure** | Docker Compose | Running the database, queue and search locally |
