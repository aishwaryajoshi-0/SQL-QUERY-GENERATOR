from datetime import date, datetime
from decimal import Decimal
from sqlalchemy.orm import Session
from app.db.models import QuerySession, QueryAlternative, QueryExecution


def _normalize_sql(sql: str) -> str:
    return " ".join(sql.split()).strip().rstrip(";").lower()


def _json_safe(value):
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, list):
        return [_json_safe(item) for item in value]
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    return value


def save_query_session(
    db: Session,
    question: str,
    intent: str,
    is_dml: bool,
    alternatives: list,
    assumptions: str,
    recommendation: str,
) -> QuerySession:
    """Save a generation result to history."""

    session = QuerySession(
        question=question,
        intent=intent,
        is_dml=is_dml,
        assumptions=assumptions,
        recommendation=recommendation,
    )
    db.add(session)
    db.flush()  # get session.id before committing

    for alt in alternatives:
        db.add(QueryAlternative(
            session_id=session.id,
            alternative_number=alt.get("id"),
            label=alt.get("label"),
            sql=alt.get("sql"),
            explanation=alt.get("explanation"),
            tables_used=alt.get("tables_used"),
            estimated_impact=alt.get("estimated_impact"),
            risk_level=alt.get("risk_level"),
            risk_reason=alt.get("risk_reason"),
            validation_result=alt.get("validation"),
        ))

    db.commit()
    db.refresh(session)
    return session


def save_execution_result(
    db: Session,
    session_id: int,
    selected_sql: str,
    execution_type: str,
    row_count: int,
    result_preview: list,
    success: bool,
    error_message: str = None,
) -> QueryExecution:
    """Save execution result and mark the selected alternative."""

    alternatives = (
        db.query(QueryAlternative)
        .filter(QueryAlternative.session_id == session_id)
        .all()
    )
    selected_sql_normalized = _normalize_sql(selected_sql)
    for alternative in alternatives:
        alternative.is_selected = (
            _normalize_sql(alternative.sql) == selected_sql_normalized
        )

    db.query(QueryExecution).filter(
        QueryExecution.session_id == session_id
    ).delete()

    execution = QueryExecution(
        session_id=session_id,
        selected_sql=selected_sql,
        execution_type=execution_type,
        row_count=row_count,
        result_preview=_json_safe(result_preview[:10]) if result_preview else [],
        success=success,
        error_message=error_message,
    )
    db.add(execution)
    db.commit()
    db.refresh(execution)
    return execution


def query_session_exists(db: Session, session_id: int) -> bool:
    """Return whether a query session exists before execution is attempted."""
    return (
        db.query(QuerySession.id)
        .filter(QuerySession.id == session_id)
        .first()
        is not None
    )


def get_history(db: Session, limit: int = 20) -> list:
    """Return recent query sessions with their alternatives and execution."""
    sessions = (
        db.query(QuerySession)
        .order_by(QuerySession.created_at.desc())
        .limit(limit)
        .all()
    )

    result = []
    for s in sessions:
        result.append({
            "session_id": s.id,
            "question": s.question,
            "intent": s.intent,
            "is_dml": s.is_dml,
            "created_at": s.created_at.isoformat(),
            "alternatives_count": len(s.alternatives),
            "was_executed": s.execution is not None,
            "execution_success": s.execution.success if s.execution else None,
            "rows_affected": s.execution.row_count if s.execution else None,
        })

    return result


def get_session_detail(db: Session, session_id: int) -> dict:
    """Return full detail for a single session."""
    s = db.query(QuerySession).filter(QuerySession.id == session_id).first()
    if not s:
        return None

    return {
        "session_id": s.id,
        "question": s.question,
        "intent": s.intent,
        "is_dml": s.is_dml,
        "assumptions": s.assumptions,
        "recommendation": s.recommendation,
        "created_at": s.created_at.isoformat(),
        "alternatives": [
            {
                "id": a.alternative_number,
                "label": a.label,
                "sql": a.sql,
                "explanation": a.explanation,
                "tables_used": a.tables_used,
                "estimated_impact": a.estimated_impact,
                "risk_level": a.risk_level,
                "risk_reason": a.risk_reason,
                "validation": a.validation_result,
                "was_selected": a.is_selected,
            }
            for a in sorted(
                s.alternatives,
                key=lambda alt: alt.alternative_number or alt.id,
            )
        ],
        "execution": {
            "sql": s.execution.selected_sql,
            "type": s.execution.execution_type,
            "row_count": s.execution.row_count,
            "success": s.execution.success,
            "error": s.execution.error_message,
            "result_preview": s.execution.result_preview,
            "executed_at": s.execution.executed_at.isoformat(),
        } if s.execution else None,
    }
