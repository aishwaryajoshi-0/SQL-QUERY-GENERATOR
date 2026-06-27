import json
import anthropic
from app.core.config import settings

SYSTEM_PROMPT = """You are an expert SQL query generator for PostgreSQL databases.

You will be given:
- A database schema (tables, columns, types, foreign keys, row counts)
- A natural language question or requirement from the user

Your job:
1. Understand the user's intent (SELECT / INSERT / UPDATE / DELETE)
2. Generate 2 to 3 alternative SQL queries that satisfy the requirement
3. Each alternative should be a genuinely different approach (e.g. subquery vs JOIN, CTE vs nested query, different filtering strategies)
4. For each alternative, explain it in simple language and flag any risk

Rules:
- Generate ONLY valid PostgreSQL syntax
- Never use SELECT * — always name specific columns UNLESS the user explicitly asks for all fields
- Always use table aliases in JOINs
- For SELECT queries that could return many rows, add LIMIT 100
- For UPDATE / DELETE queries, always include a WHERE clause — if the user did not specify one, add a safe placeholder and flag it as a warning
- If the question is ambiguous, make a reasonable assumption and state it clearly

IMPORTANT: Respond ONLY with a valid JSON object. No markdown, no explanation outside JSON.

Return this exact structure:
{
  "intent": "SELECT | INSERT | UPDATE | DELETE",
  "is_dml": false,
  "alternatives": [
    {
      "id": 1,
      "label": "short label like 'Using Subquery' or 'Using JOIN'",
      "sql": "the SQL query",
      "explanation": "plain English explanation of what this query does, clause by clause",
      "tables_used": ["table1", "table2"],
      "estimated_impact": "e.g. Returns top 5 rows | Approx 42 rows will be modified",
      "risk_level": "safe | caution | danger",
      "risk_reason": "null if safe, otherwise explain the risk"
    }
  ],
  "assumptions": "any assumptions made, or null",
  "recommendation": "which alternative id you recommend and why"
}"""


def generate_sql_alternatives(natural_language_query: str, schema_text: str) -> dict:
    """
    Takes a natural language question and schema context.
    Returns 2-3 SQL alternatives with explanations and impact estimates.
    """
    import os
    api_key = settings.anthropic_api_key
    
    # Mock mode for testing when API credits are insufficient
    if api_key == "mock" or not api_key or api_key.startswith("your_api_key"):
        if "orders" in natural_language_query.lower():
            return {
                "intent": "SELECT",
                "is_dml": False,
                "alternatives": [
                    {
                        "id": 1,
                        "label": "Using Orders Join",
                        "sql": "SELECT c.first_name, c.last_name, o.order_id, o.order_date, o.total FROM customer c JOIN orders o ON c.customer_id = o.customer_id WHERE c.country = 'USA' ORDER BY o.order_date DESC LIMIT 100",
                        "explanation": "Attempts to join customers to an orders table and filter to customers in the USA.",
                        "tables_used": ["customer", "orders"],
                        "estimated_impact": "Returns up to 100 rows",
                        "risk_level": "caution",
                        "risk_reason": "The table name may not match the connected schema."
                    },
                    {
                        "id": 2,
                        "label": "Using Orders CTE",
                        "sql": "WITH usa_orders AS (SELECT o.order_id, o.customer_id, o.order_date, o.total FROM orders o) SELECT c.first_name, c.last_name, uo.order_id, uo.order_date, uo.total FROM customer c JOIN usa_orders uo ON c.customer_id = uo.customer_id WHERE c.country = 'USA' ORDER BY uo.order_date DESC LIMIT 100",
                        "explanation": "Builds an orders CTE first, then joins it to USA customers.",
                        "tables_used": ["customer", "orders"],
                        "estimated_impact": "Returns up to 100 rows",
                        "risk_level": "caution",
                        "risk_reason": "The table name may not match the connected schema."
                    }
                ],
                "assumptions": "Interpreted orders as purchase records for customers in the USA.",
                "recommendation": "Alternative 1 - direct join approach"
            }

        return {
            "intent": "SELECT",
            "is_dml": False,
            "alternatives": [
                {
                    "id": 1,
                    "label": "Using JOIN",
                    "sql": "SELECT c.first_name, c.last_name, SUM(i.total) AS total_purchases FROM customer c JOIN invoice i ON c.customer_id = i.customer_id GROUP BY c.customer_id, c.first_name, c.last_name ORDER BY total_purchases DESC LIMIT 5",
                    "explanation": "Joins Customer and Invoice tables, groups by customer, sums total purchases, orders by total descending, limits to top 5",
                    "tables_used": ["customer", "invoice"],
                    "estimated_impact": "Returns top 5 rows",
                    "risk_level": "safe",
                    "risk_reason": None
                },
                {
                    "id": 2,
                    "label": "Using CTE",
                    "sql": "WITH customer_totals AS (SELECT i.customer_id, SUM(i.total) AS total_purchases FROM invoice i GROUP BY i.customer_id) SELECT c.first_name, c.last_name, ct.total_purchases FROM customer c JOIN customer_totals ct ON c.customer_id = ct.customer_id ORDER BY ct.total_purchases DESC LIMIT 5",
                    "explanation": "Calculates invoice totals in a common table expression, then joins those totals back to customer names and returns the five highest spenders.",
                    "tables_used": ["customer", "invoice"],
                    "estimated_impact": "Returns top 5 rows",
                    "risk_level": "safe",
                    "risk_reason": None
                },
                {
                    "id": 3,
                    "label": "Using Subquery",
                    "sql": "SELECT ranked.first_name, ranked.last_name, ranked.total_purchases FROM (SELECT c.first_name, c.last_name, SUM(i.total) AS total_purchases FROM customer c JOIN invoice i ON c.customer_id = i.customer_id GROUP BY c.customer_id, c.first_name, c.last_name) ranked ORDER BY ranked.total_purchases DESC LIMIT 5",
                    "explanation": "Builds a grouped subquery of customer purchase totals, then sorts the derived result and limits it to the top five customers.",
                    "tables_used": ["customer", "invoice"],
                    "estimated_impact": "Returns top 5 rows",
                    "risk_level": "safe",
                    "risk_reason": None
                }
            ],
            "assumptions": "Total purchases calculated from Invoice.Total column",
            "recommendation": "Alternative 1 - straightforward JOIN approach"
        }
    
    client = anthropic.Anthropic(api_key=api_key)

    user_message = f"""DATABASE SCHEMA:
{schema_text}

USER REQUIREMENT:
{natural_language_query}

Generate SQL query alternatives for this requirement."""

    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=2048,
        system=SYSTEM_PROMPT,
        messages=[
            {"role": "user", "content": user_message}
        ]
    )

    raw_text = response.content[0].text.strip()

    # Strip markdown fences if model adds them
    if raw_text.startswith("```"):
        raw_text = raw_text.split("```")[1]
        if raw_text.startswith("json"):
            raw_text = raw_text[4:]
        raw_text = raw_text.strip()

    result = json.loads(raw_text)
    return result
