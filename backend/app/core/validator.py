import sqlglot
import sqlglot.expressions as exp
from typing import Optional


def validate_sql(sql: str, schema_info: Optional[dict] = None) -> dict:
    result = {
        "is_valid": True,
        "errors": [],
        "warnings": [],
        "info": [],
    }

    syntax_error = check_syntax(sql)
    if syntax_error:
        result["is_valid"] = False
        result["errors"].append(syntax_error)
        return result

    try:
        parsed = sqlglot.parse_one(sql, dialect="postgres")
    except Exception as e:
        result["is_valid"] = False
        result["errors"].append(f"Parse error: {str(e)}")
        return result

    danger_checks = check_dangerous_patterns(parsed, sql)
    result["errors"].extend(danger_checks["errors"])
    result["warnings"].extend(danger_checks["warnings"])
    result["info"].extend(check_best_practices(parsed, sql))

    if schema_info:
        schema_issues = check_schema_references(parsed, schema_info)
        result["warnings"].extend(schema_issues["warnings"])
        result["errors"].extend(schema_issues["errors"])

    if result["errors"]:
        result["is_valid"] = False

    return result


def check_syntax(sql: str) -> Optional[str]:
    try:
        sqlglot.parse(sql, dialect="postgres", error_level=sqlglot.ErrorLevel.RAISE)
        return None
    except sqlglot.errors.ParseError as e:
        return f"Syntax error: {str(e)}"


def check_dangerous_patterns(parsed, sql: str) -> dict:
    issues = {"errors": [], "warnings": []}
    sql_upper = sql.strip().upper()

    blocked_keywords = ["DROP ", "TRUNCATE ", "ALTER ", "CREATE ", "GRANT ", "REVOKE "]
    for kw in blocked_keywords:
        if kw in sql_upper:
            issues["errors"].append(
                f"DDL statement not permitted: {kw.strip()}. "
                f"Only SELECT, INSERT, UPDATE, DELETE are allowed."
            )

    if sql_upper.startswith("UPDATE") and " WHERE " not in sql_upper:
        issues["errors"].append(
            "UPDATE without WHERE clause detected. "
            "This will modify every row in the table. Add a WHERE clause."
        )

    if sql_upper.startswith("DELETE") and " WHERE " not in sql_upper:
        issues["errors"].append(
            "DELETE without WHERE clause detected. "
            "This will delete every row in the table. Add a WHERE clause."
        )

    for node in parsed.find_all(exp.Star):
        issues["warnings"].append(
            "SELECT * detected. Selecting specific columns is better for performance."
        )
        break

    from_clause = parsed.find(exp.From)
    if from_clause:
        tables_in_from = list(from_clause.find_all(exp.Table))
        joins = list(parsed.find_all(exp.Join))
        if len(tables_in_from) > 1 and not joins:
            issues["warnings"].append(
                "Possible cartesian join detected. Use explicit JOIN ... ON syntax."
            )

    return issues


def check_best_practices(parsed, sql: str) -> list:
    suggestions = []
    sql_upper = sql.strip().upper()

    if sql_upper.startswith("SELECT") and "LIMIT" not in sql_upper:
        suggestions.append(
            "No LIMIT clause on SELECT query. "
            "Consider adding LIMIT to avoid large result sets."
        )

    subqueries = list(parsed.find_all(exp.Subquery))
    if len(subqueries) > 1:
        suggestions.append(
            "Multiple subqueries detected. "
            "Consider rewriting with JOINs or CTEs for better readability."
        )

    where = parsed.find(exp.Where)
    if where and "OR" in sql_upper:
        suggestions.append(
            "OR condition in WHERE clause detected. "
            "OR can prevent index usage — consider UNION ALL as an alternative."
        )

    return suggestions


def check_schema_references(parsed, schema_info: dict) -> dict:
    issues = {"errors": [], "warnings": []}
    known_tables = {_normalize_identifier(name) for name in schema_info.keys()}

    # Collect CTE-defined names — these are not real tables
    cte_names = set()
    for cte_node in parsed.find_all(exp.CTE):
        cte_alias = cte_node.alias_or_name
        if cte_alias:
            cte_names.add(_normalize_identifier(cte_alias))

    for table_node in parsed.find_all(exp.Table):
        table_name = _normalize_identifier(table_node.name)
        if (
            table_name
            and table_name not in known_tables
            and table_name not in cte_names
        ):
            issues["errors"].append(
                f"Table '{table_node.name}' does not exist in the connected database. "
                f"Known tables: {', '.join(sorted(schema_info.keys()))}"
            )

    return issues


def _normalize_identifier(identifier: str) -> str:
    return str(identifier).strip().strip('"').lower()
