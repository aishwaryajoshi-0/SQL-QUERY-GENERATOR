from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.db.connection import get_db
from app.db.introspection import get_schema_metadata, format_schema_for_llm
from app.api.query import router as query_router

app = FastAPI(title="QueryMind API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_origin_regex=r"^http://(localhost|127\.0\.0\.1|192\.168\.\d+\.\d+|10\.\d+\.\d+\.\d+|172\.(1[6-9]|2\d|3[0-1])\.\d+\.\d+):5173$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(query_router)

@app.get("/health")
def health_check(db: Session = Depends(get_db)):
    result = db.execute(text("SELECT 1")).scalar()
    return {"status": "ok", "db_connected": result == 1}

@app.get("/schema/raw")
def schema_raw(db: Session = Depends(get_db)):
    """Returns full structured schema as JSON."""
    return get_schema_metadata(db)

@app.get("/schema/formatted")
def schema_formatted(db: Session = Depends(get_db)):
    """Returns schema as a formatted string (what the LLM will see)."""
    schema_info = get_schema_metadata(db)
    formatted = format_schema_for_llm(schema_info)
    return {"schema": formatted}
