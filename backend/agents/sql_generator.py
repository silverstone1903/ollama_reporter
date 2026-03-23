from __future__ import annotations
import re
from pathlib import Path
import httpx
from backend.config import get_settings

_PROMPT_TEMPLATE: str | None = None


def _load_prompt_template() -> str:
    """Load the SQL generation prompt template from disk (cached)."""
    global _PROMPT_TEMPLATE
    if _PROMPT_TEMPLATE is None:
        path = Path(__file__).resolve().parent.parent / "prompts" / "sql_generation.txt"
        _PROMPT_TEMPLATE = path.read_text(encoding="utf-8")
    return _PROMPT_TEMPLATE


def _extract_sql(raw: str) -> str:
    """Extract a clean SQL statement from the LLM output.

    Handles common issues:
    - Markdown code fences (```sql ... ```)
    - Leading/trailing whitespace or commentary
    - Multiple statements (takes only the first SELECT)
    """
    # Strip markdown fences
    fence_pattern = r"```(?:sql)?\s*(.*?)```"
    match = re.search(fence_pattern, raw, re.DOTALL | re.IGNORECASE)
    if match:
        raw = match.group(1)

    # Trim whitespace
    raw = raw.strip()

    # If there are multiple statements, take only the first SELECT
    statements = [s.strip() for s in raw.split(";") if s.strip()]
    for stmt in statements:
        if stmt.upper().lstrip().startswith("SELECT"):
            return stmt.rstrip(";") + ";"
            break

    # Fallback: return as-is if nothing matched
    return raw.rstrip(";") + ";" if raw else ""


class SQLGenerator:
    """Generates SQL from natural language using Ollama."""

    def __init__(self):
        self._settings = get_settings()
        self._client = httpx.AsyncClient(timeout=120.0)

    async def generate(self, question: str, schema_text: str) -> str:
        """Call Ollama to convert a question into a SQL query.

        Args:
            question: the user's natural-language question.
            schema_text: DDL-like schema string from SchemaManager.

        Returns:
            A cleaned SQL SELECT statement.

        Raises:
            RuntimeError: if Ollama returns an error or empty response.
        """
        template = _load_prompt_template()
        prompt = template.format(schema=schema_text, question=question)

        payload = {
            "model": self._settings.ollama_sql_model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "num_ctx": self._settings.ollama_num_ctx,
                "temperature": self._settings.ollama_temperature,
            },
        }

        response = await self._client.post(
            f"{self._settings.ollama_base_url}/api/generate",
            json=payload,
        )
        response.raise_for_status()
        data = response.json()

        raw_output = data.get("response", "").strip()
        if not raw_output:
            raise RuntimeError("Ollama returned an empty response for SQL generation.")

        sql = _extract_sql(raw_output)
        if not sql:
            raise RuntimeError(
                f"Could not extract SQL from model output: {raw_output[:200]}"
            )

        return sql

    async def close(self) -> None:
        await self._client.aclose()
