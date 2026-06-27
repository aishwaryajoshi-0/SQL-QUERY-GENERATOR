from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional
from app.db.connection import get_db
from app.db.introspection import get_schema_metadata, format_schema_for_llm
from app.core.generator import generate_sql_alternatives
from app.core.corrector import correct_sql
from app.core.validator import validate_sql
from app.core.history import (
    save_query_session,
    save_execution_result,
    query_session_exists,
    get_history,
    get_session_detail,
)

router = APIRouter(prefix="/query", tags=["query"])


class GenerateRequest(BaseModel):
    question: str


class ExecuteRequest(BaseModel):
    sql: str
    is_dml: bool = False
    confirmed: bool = False
    session_id: Optional[int] = None


class CorrectRequest(BaseModel):
    original_question: str
    failed_sql: str
    error_message: str
    session_id: Optional[int] = None


@router.post("/generate")
def generate_query(request: GenerateRequest, db: Session = Depends(get_db)):
    if not request.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty")

    try:
        schema_info = get_schema_metadata(db)
        schema_text = format_schema_for_llm(schema_info)
        result = generate_sql_alternatives(request.question, schema_text)
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"SQL generation failed: {str(exc)}",
        ) from exc

    alternatives = result.get("alternatives", [])
    for alt in alternatives:
        validation = validate_sql(alt["sql"], schema_info)
        alt["validation"] = {
            "is_valid": validation["is_valid"],
            "errors": validation["errors"],
            "warnings": validation["warnings"],
            "info": validation["info"],
        }

    # Save to history
    session = save_query_session(
        db=db,
        question=request.question,
        intent=result.get("intent"),
        is_dml=result.get("is_dml", False),
        alternatives=alternatives,
        assumptions=result.get("assumptions"),
        recommendation=result.get("recommendation"),
    )

    return {
        "session_id": session.id,
        "question": request.question,
        "intent": result.get("intent"),
        "is_dml": result.get("is_dml", False),
        "alternatives": alternatives,
        "assumptions": result.get("assumptions"),
        "recommendation": result.get("recommendation"),
    }


@router.post("/execute")
def execute_query(request: ExecuteRequest, db: Session = Depends(get_db)):
    if request.is_dml and not request.confirmed:
        raise HTTPException(
            status_code=400,
            detail="DML query requires confirmed=true."
        )

    if request.session_id and not query_session_exists(db, request.session_id):
        raise HTTPException(status_code=404, detail="Session not found")

    sql_upper = request.sql.strip().upper()
    forbidden = ["DROP ", "TRUNCATE ", "ALTER ", "CREATE ", "GRANT ", "REVOKE "]
    for keyword in forbidden:
        if sql_upper.startswith(keyword) or f" {keyword}" in sql_upper:
            raise HTTPException(
                status_code=403,
                detail=f"Statement not permitted: {keyword.strip()}"
            )

    schema_info = get_schema_metadata(db)
    validation = validate_sql(request.sql, schema_info)
    if not validation["is_valid"]:
        raise HTTPException(
            status_code=400,
            detail={
                "message": "Query failed validation.",
                "errors": validation["errors"]
            }
        )

    try:
        result = db.execute(text(request.sql))

        if result.returns_rows:
            rows = result.fetchall()
            columns = list(result.keys())
            data = [dict(zip(columns, row)) for row in rows]

            # Save execution to history
            if request.session_id:
                save_execution_result(
                    db=db,
                    session_id=request.session_id,
                    selected_sql=request.sql,
                    execution_type="SELECT",
                    row_count=len(data),
                    result_preview=data,
                    success=True,
                )

            return {
                "type": "SELECT",
                "columns": columns,
                "rows": data,
                "row_count": len(data),
            }

        else:
            db.commit()
            exec_type = request.sql.strip().split()[0].upper()

            if request.session_id:
                save_execution_result(
                    db=db,
                    session_id=request.session_id,
                    selected_sql=request.sql,
                    execution_type=exec_type,
                    row_count=result.rowcount,
                    result_preview=[],
                    success=True,
                )

            return {
                "type": exec_type,
                "rows_affected": result.rowcount,
                "message": f"Query executed. {result.rowcount} row(s) affected."
            }

    except Exception as e:
        db.rollback()

        if request.session_id:
            save_execution_result(
                db=db,
                session_id=request.session_id,
                selected_sql=request.sql,
                execution_type="UNKNOWN",
                row_count=0,
                result_preview=[],
                success=False,
                error_message=str(e),
            )

        raise HTTPException(status_code=400, detail=f"Execution error: {str(e)}")


@router.get("/history")
def query_history(limit: int = 20, db: Session = Depends(get_db)):
    """Returns recent query sessions."""
    return {"history": get_history(db, limit)}


@router.get("/history/{session_id}")
def query_history_detail(session_id: int, db: Session = Depends(get_db)):
    """Returns full detail for a single session."""
    detail = get_session_detail(db, session_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Session not found")
    return detail


@router.post("/validate")
def validate_query(request: ExecuteRequest, db: Session = Depends(get_db)):
    schema_info = get_schema_metadata(db)
    validation = validate_sql(request.sql, schema_info)
    return {"sql": request.sql, "validation": validation}


@router.post("/impact")
def estimate_impact(request: ExecuteRequest, db: Session = Depends(get_db)):
    sql = request.sql.strip()
    sql_upper = sql.upper()

    try:
        if sql_upper.startswith("SELECT") or (
            sql_upper.startswith("WITH") and not request.is_dml
        ):
            count = db.execute(
                text(f"SELECT COUNT(*) FROM ({sql}) AS sub")
            ).scalar()
            return {"estimated_rows_returned": count}

        elif sql_upper.startswith("UPDATE"):
            where_index = sql_upper.find(" WHERE ")
            if where_index == -1:
                return {"estimated_rows_affected": "ALL ROWS",
                        "warning": "No WHERE clause."}
            table_part = sql[len("UPDATE "):sql_upper.find(" SET ")].strip()
            where_clause = sql[where_index:]
            count = db.execute(
                text(f"SELECT COUNT(*) FROM {table_part} {where_clause}")
            ).scalar()
            return {"estimated_rows_affected": count}

        elif sql_upper.startswith("DELETE"):
            where_index = sql_upper.find(" WHERE ")
            if where_index == -1:
                return {"estimated_rows_affected": "ALL ROWS",
                        "warning": "No WHERE clause."}
            table_part = sql[len("DELETE FROM "):where_index].strip()
            where_clause = sql[where_index:]
            count = db.execute(
                text(f"SELECT COUNT(*) FROM {table_part} {where_clause}")
            ).scalar()
            return {"estimated_rows_affected": count}

        else:
            return {"message": "Not supported for this query type."}

    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Impact error: {str(e)}")


@router.post("/correct")
def correct_query(request: CorrectRequest, db: Session = Depends(get_db)):
    """
    Self-correction endpoint.
    Takes a failed SQL + its error message, returns a corrected version.
    """
    if not request.failed_sql.strip():
        raise HTTPException(status_code=400, detail="failed_sql cannot be empty")
    if not request.error_message.strip():
        raise HTTPException(status_code=400, detail="error_message cannot be empty")

    schema_info = get_schema_metadata(db)
    schema_text = format_schema_for_llm(schema_info)

    result = correct_sql(
        original_question=request.original_question,
        failed_sql=request.failed_sql,
        error_message=request.error_message,
        schema_text=schema_text,
    )

    validation = validate_sql(result["corrected_sql"], schema_info)

    return {
        "original_sql": request.failed_sql,
        "error_message": request.error_message,
        "corrected_sql": result.get("corrected_sql"),
        "root_cause": result.get("root_cause"),
        "what_changed": result.get("what_changed"),
        "confidence": result.get("confidence"),
        "validation": {
            "is_valid": validation["is_valid"],
            "errors": validation["errors"],
            "warnings": validation["warnings"],
        },
        "session_id": request.session_id,
    }
