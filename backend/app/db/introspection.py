from sqlalchemy import inspect, text
from sqlalchemy.orm import Session


def get_schema_metadata(db: Session) -> dict:
    """
    Introspects the connected database and returns structured metadata
    about all tables, columns, primary keys, and foreign keys.
    """
    inspector = inspect(db.bind)
    schema_info = {}

    for table_name in inspector.get_table_names():
        columns = []
        for col in inspector.get_columns(table_name):
            columns.append({
                "name": col["name"],
                "type": str(col["type"]),
                "nullable": col.get("nullable", True),
                "default": str(col["default"]) if col.get("default") else None,
            })

        primary_keys = inspector.get_pk_constraint(table_name).get("constrained_columns", [])

        foreign_keys = []
        for fk in inspector.get_foreign_keys(table_name):
            foreign_keys.append({
                "from_column": fk["constrained_columns"][0],
                "to_table": fk["referred_table"],
                "to_column": fk["referred_columns"][0],
            })

        row_count = db.execute(
            text(f'SELECT COUNT(*) FROM "{table_name}"')
        ).scalar()

        schema_info[table_name] = {
            "columns": columns,
            "primary_keys": primary_keys,
            "foreign_keys": foreign_keys,
            "row_count": row_count,
        }

    return schema_info


def format_schema_for_llm(schema_info: dict) -> str:
    """
    Converts structured schema metadata into a clean text block
    suitable for injecting into an LLM prompt.
    """
    lines = []

    for table_name, meta in schema_info.items():
        lines.append(f"Table: {table_name} ({meta['row_count']} rows)")

        for col in meta["columns"]:
            pk_marker = " [PK]" if col["name"] in meta["primary_keys"] else ""
            nullable_marker = "" if col["nullable"] else " NOT NULL"
            lines.append(f"  - {col['name']}: {col['type']}{pk_marker}{nullable_marker}")

        if meta["foreign_keys"]:
            for fk in meta["foreign_keys"]:
                lines.append(
                    f"  FK: {fk['from_column']} → {fk['to_table']}.{fk['to_column']}"
                )

        lines.append("")  # blank line between tables

    return "\n".join(lines)
