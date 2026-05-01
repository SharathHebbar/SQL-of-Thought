"""
sql_of_thought.py
-----------------
SQL-of-Thought (SoT) agent using Groq LLM + DuckDB.

The agent reasons step-by-step (Chain-of-Thought style) before generating SQL:
  1. THINK  — Understand the question and plan the approach
  2. SCHEMA — Identify relevant tables and columns
  3. SQL    — Write the SQL query
  4. RESULT — Execute and interpret the result

Groq model: llama-3.3-70b-versatile (fast, free tier)
"""

import os
import re
import json
import duckdb
from groq import Groq
from dotenv import load_dotenv
from typing import Optional

load_dotenv()


# ── Prompts ────────────────────────────────────────────────────────────────────

SYSTEM_PROMPT = """\
You are an expert SQL analyst using DuckDB. You answer questions about data by \
reasoning step-by-step before writing SQL — this is called SQL-of-Thought (SoT).

{schema}

STRICT OUTPUT FORMAT — always respond with this exact JSON structure:
{{
  "thought": "Step-by-step reasoning about the question and how to answer it. \
Think about which tables are relevant, what filters/aggregations are needed, \
and any edge cases.",
  "sql": "SELECT ... (valid DuckDB SQL, single query, no semicolon at end)",
  "explanation": "Plain-English explanation of what the SQL does and what the result means."
}}

Rules:
- DuckDB SQL only (no MySQL/Postgres-specific syntax)
- No CTEs with names that conflict with table names
- String comparisons: use ILIKE for case-insensitive matching
- Always alias aggregations (e.g. COUNT(*) AS total)
- Never use semicolons at end of SQL
- Respond ONLY with the JSON object, no markdown fences
"""

REFINE_PROMPT = """\
The SQL you wrote produced an error:

SQL: {sql}
Error: {error}

Please fix the SQL. Return the same JSON format with corrected "sql" field. \
Keep "thought" and "explanation" updated to reflect the fix.
"""


# ── Agent ──────────────────────────────────────────────────────────────────────

class SQLofThoughtAgent:
    def __init__(
        self,
        con: duckdb.DuckDBPyConnection,
        schema_str: str,
        model: str = "llama-3.3-70b-versatile",
        max_retries: int = 3,
    ):
        self.con = con
        self.schema_str = schema_str
        self.model = model
        self.max_retries = max_retries
        self.client = Groq(api_key=os.environ["GROQ_API_KEY"])
        self.history: list[dict] = []  # full conversation for multi-turn

    def _call_llm(self, messages: list[dict]) -> str:
        """Call Groq and return raw text content."""
        response = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=0.1,  # low for deterministic SQL
            max_tokens=2048,
        )
        return response.choices[0].message.content.strip()

    def _parse_json(self, raw: str) -> dict:
        """Extract JSON from LLM response, tolerating minor formatting issues."""
        # Strip markdown fences if present
        raw = re.sub(r"^```(?:json)?\s*", "", raw, flags=re.MULTILINE)
        raw = re.sub(r"\s*```$", "", raw, flags=re.MULTILINE)
        raw = raw.strip()
        return json.loads(raw)

    def _execute_sql(self, sql: str) -> tuple[Optional[list], Optional[list[str]], Optional[str]]:
        """
        Execute SQL against DuckDB.
        Returns (rows, columns, error_message).
        """
        try:
            result = self.con.execute(sql)
            rows = result.fetchall()
            cols = [desc[0] for desc in result.description] if result.description else []
            return rows, cols, None
        except Exception as e:
            return None, None, str(e)

    def ask(self, question: str) -> dict:
        """
        Main entry point. Takes a natural language question, returns:
        {
            "question": str,
            "thought": str,
            "sql": str,
            "explanation": str,
            "columns": list[str],
            "rows": list[tuple],
            "error": str | None,
            "attempts": int,
        }
        """
        system = SYSTEM_PROMPT.format(schema=self.schema_str)

        # Build initial message
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": question},
        ]

        parsed = {}
        rows, cols, error = None, None, None
        attempts = 0

        for attempt in range(1, self.max_retries + 1):
            attempts = attempt
            raw = self._call_llm(messages)

            try:
                parsed = self._parse_json(raw)
            except json.JSONDecodeError as e:
                error = f"JSON parse error: {e}\nRaw: {raw[:300]}"
                break

            sql = parsed.get("sql", "").strip()
            if not sql:
                error = "LLM returned empty SQL"
                break

            rows, cols, sql_error = self._execute_sql(sql)

            if sql_error is None:
                # Success!
                error = None
                break
            else:
                # SQL failed — ask LLM to fix it
                error = sql_error
                fix_msg = REFINE_PROMPT.format(sql=sql, error=sql_error)
                messages.append({"role": "assistant", "content": raw})
                messages.append({"role": "user", "content": fix_msg})

        return {
            "question": question,
            "thought": parsed.get("thought", ""),
            "sql": parsed.get("sql", ""),
            "explanation": parsed.get("explanation", ""),
            "columns": cols or [],
            "rows": rows or [],
            "error": error,
            "attempts": attempts,
        }