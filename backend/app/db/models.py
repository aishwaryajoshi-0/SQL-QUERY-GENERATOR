from sqlalchemy import (
    Column, Integer, String, Text, Boolean,
    DateTime, JSON, ForeignKey
)
from sqlalchemy.orm import declarative_base, relationship
from datetime import datetime

Base = declarative_base()


class QuerySession(Base):
    """
    One record per user question.
    Stores the question, all generated alternatives, and metadata.
    """
    __tablename__ = "query_sessions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    question = Column(Text, nullable=False)
    intent = Column(String(20))           # SELECT / INSERT / UPDATE / DELETE
    is_dml = Column(Boolean, default=False)
    assumptions = Column(Text)
    recommendation = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationship to alternatives
    alternatives = relationship(
        "QueryAlternative",
        back_populates="session",
        cascade="all, delete-orphan"
    )
    # Relationship to execution result
    execution = relationship(
        "QueryExecution",
        back_populates="session",
        uselist=False,
        cascade="all, delete-orphan"
    )


class QueryAlternative(Base):
    """
    One record per generated SQL alternative within a session.
    Stores SQL, explanation, validation report.
    """
    __tablename__ = "query_alternatives"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(Integer, ForeignKey("query_sessions.id"), nullable=False)
    alternative_number = Column(Integer)       # 1, 2, or 3
    label = Column(String(200))                # e.g. "Using Subquery"
    sql = Column(Text, nullable=False)
    explanation = Column(Text)
    tables_used = Column(JSON)                 # list of table names
    estimated_impact = Column(Text)
    risk_level = Column(String(20))            # safe / caution / danger
    risk_reason = Column(Text)
    validation_result = Column(JSON)           # full validation report
    is_selected = Column(Boolean, default=False)

    session = relationship("QuerySession", back_populates="alternatives")


class QueryExecution(Base):
    """
    One record per executed query (only when user selects and runs one).
    """
    __tablename__ = "query_executions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(
        Integer,
        ForeignKey("query_sessions.id"),
        nullable=False,
        unique=True,
    )
    selected_sql = Column(Text, nullable=False)
    execution_type = Column(String(20))        # SELECT / UPDATE / DELETE / INSERT
    row_count = Column(Integer)                # rows returned or affected
    result_preview = Column(JSON)              # first 10 rows for SELECT
    success = Column(Boolean, default=True)
    error_message = Column(Text)
    executed_at = Column(DateTime, default=datetime.utcnow)

    session = relationship("QuerySession", back_populates="execution")
