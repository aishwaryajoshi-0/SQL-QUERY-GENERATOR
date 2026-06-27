# QueryMind - Natural Language to SQL Assistant

QueryMind is an AI-powered developer tool that converts plain English
questions into PostgreSQL queries with explanations, validation, impact
analysis, execution history, and automatic error correction.

## Features

- Natural language to SQL: ask questions in plain English and receive
  PostgreSQL query alternatives.
- Multiple alternatives: generates different approaches such as joins, CTEs,
  and subqueries with trade-off explanations.
- Schema-grounded generation: the backend introspects the live database schema
  before sending context to the model.
- Validation layer: every generated query is checked with sqlglot for syntax,
  dangerous patterns, and schema references before execution.
- Impact analysis: estimate returned or affected rows before running a query.
- Self-correction loop: failed queries can be sent back with the database error
  to produce a corrected SQL query and root-cause explanation.
- Query history: sessions, alternatives, validation reports, selected query,
  and execution results are stored in PostgreSQL.
- Schema browser: explore tables, columns, types, primary keys, foreign keys,
  and row counts directly in the UI.
- CSV export: download SELECT result sets from the frontend.

## Architecture

```text
React + Vite frontend
        |
FastAPI backend
        |
sqlglot validation + Claude generation/correction
        |
PostgreSQL Chinook demo database
PostgreSQL QueryMind history tables
```

## Tech Stack

| Layer | Technology |
| --- | --- |
| Frontend | React, Vite, Axios |
| Backend | Python 3.11, FastAPI |
| ORM + Migrations | SQLAlchemy 2.0, Alembic |
| SQL parsing | sqlglot |
| LLM | Anthropic Claude |
| Database | PostgreSQL via Docker |
| Demo dataset | Chinook music store |

## Getting Started

### Prerequisites

- Docker Desktop
- Python 3.11+
- Node.js 18+
- Anthropic API key, or `mock` for local demo mode

### 1. Start PostgreSQL

From the project root:

```bash
docker compose up -d
```

### 2. Backend Setup

```bash
cd backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

Create `backend/.env`:

```env
DATABASE_URL=postgresql+psycopg2://querymind:querymind_pass@localhost:5432/chinook
ANTHROPIC_API_KEY=mock
```

Run migrations and start the API:

```bash
alembic upgrade head
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### 3. Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

Open `http://127.0.0.1:5173`.

## API Endpoints

| Method | Endpoint | Description |
| --- | --- | --- |
| GET | `/health` | Backend and database health check |
| GET | `/schema/raw` | Raw schema JSON for the schema browser |
| GET | `/schema/formatted` | Schema text used as LLM context |
| POST | `/query/generate` | Generate SQL alternatives from a question |
| POST | `/query/execute` | Execute selected SQL |
| POST | `/query/validate` | Validate SQL without executing |
| POST | `/query/impact` | Estimate row impact |
| POST | `/query/correct` | Correct a failed query |
| GET | `/query/history` | List recent query sessions |
| GET | `/query/history/{id}` | Get full history detail |

## Demo Queries

```text
Show the top 5 customers by total purchase amount
Show all orders from customers in USA
Find all tracks longer than 5 minutes in the Rock genre
List employees and their managers
Show monthly revenue for 2013
Which playlist contains the most tracks?
```

The `orders` query is useful for demoing self-correction in mock mode: it first
produces a failing `orders` table query, then corrects it to Chinook's `invoice`
table.

## Project Structure

```text
querymind/
  backend/
    app/
      api/query.py
      core/
        config.py
        generator.py
        corrector.py
        validator.py
        history.py
      db/
        connection.py
        introspection.py
        models.py
    alembic/
    requirements.txt
  frontend/
    src/
      api/client.js
      components/
        QueryInput.jsx
        AlternativeCard.jsx
        CorrectionCard.jsx
        ResultTable.jsx
        HistoryList.jsx
        SchemaBrowser.jsx
      App.jsx
      App.css
  docker-compose.yml
  chinook.sql
  README.md
```

## Resume Bullets

- Built QueryMind, a full-stack natural-language-to-SQL assistant using React,
  FastAPI, PostgreSQL, SQLAlchemy, Alembic, sqlglot, and Anthropic Claude.
- Implemented schema-grounded SQL generation with 2-3 query alternatives,
  validation reports, risk badges, impact analysis, and safe DML confirmation.
- Designed a self-correction loop that captures failed SQL, database errors,
  and the original question to generate corrected SQL with root-cause analysis.
- Added persistent query history in PostgreSQL, including generated
  alternatives, selected query, validation details, execution results, and
  preview rows.
- Built developer-focused UI features including a schema browser, syntax
  highlighted SQL cards, query history sidebar, result tables, and CSV export.

## Verification

Useful local checks:

```bash
cd backend
python -m compileall app

cd ../frontend
npm run lint
npm run build
```
