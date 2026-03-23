from __future__ import annotations
import json
from collections.abc import AsyncIterator
from pathlib import Path
import httpx
from backend.config import get_settings

_PROMPT_TEMPLATE: str | None = None


def _load_prompt_template() -> str:
    global _PROMPT_TEMPLATE
    if _PROMPT_TEMPLATE is None:
        path = Path(__file__).resolve().parent.parent / "prompts" / "narration.txt"
        _PROMPT_TEMPLATE = path.read_text(encoding="utf-8")
    return _PROMPT_TEMPLATE


def _build_narration_prompt(question: str, sql: str, results: list[dict]) -> str:
    """Build the full narration prompt."""
    template = _load_prompt_template()
    results_text = _format_results_table(results)
    return template.format(
        question=question,
        sql=sql,
        row_count=len(results),
        results=results_text,
    )


def _format_results_table(rows: list[dict], max_rows: int = 30) -> str:

    if not rows:
        return "(no results)"

    headers = list(rows[0].keys())
    display_rows = rows[:max_rows]

    # Calculate column widths
    widths = {h: len(str(h)) for h in headers}
    for row in display_rows:
        for h in headers:
            widths[h] = max(widths[h], len(str(row.get(h, ""))))

    # Build table
    header_line = "| " + " | ".join(str(h).ljust(widths[h]) for h in headers) + " |"
    sep_line = "|-" + "-|-".join("-" * widths[h] for h in headers) + "-|"

    data_lines = []
    for row in display_rows:
        line = (
            "| "
            + " | ".join(str(row.get(h, "")).ljust(widths[h]) for h in headers)
            + " |"
        )
        data_lines.append(line)

    table = "\n".join([header_line, sep_line] + data_lines)

    if len(rows) > max_rows:
        table += f"\n... and {len(rows) - max_rows} more rows (truncated)"

    return table


class Narrator:

    def __init__(self):
        self._settings = get_settings()
        self._client = httpx.AsyncClient(timeout=120.0)

    async def narrate(
        self,
        question: str,
        sql: str,
        results: list[dict],
    ) -> str:
        prompt = _build_narration_prompt(question, sql, results)

        payload = {
            "model": self._settings.ollama_narrator_model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "num_ctx": self._settings.ollama_num_ctx,
                "temperature": 0.3,
            },
        }

        response = await self._client.post(
            f"{self._settings.ollama_base_url}/api/generate",
            json=payload,
        )
        response.raise_for_status()
        data = response.json()

        summary = data.get("response", "").strip()
        if not summary:
            summary = self._fallback_summary(results)

        return summary

    async def narrate_stream(
        self,
        question: str,
        sql: str,
        results: list[dict],
    ) -> AsyncIterator[str]:
        prompt = _build_narration_prompt(question, sql, results)

        payload = {
            "model": self._settings.ollama_narrator_model,
            "prompt": prompt,
            "stream": True,
            "options": {
                "num_ctx": self._settings.ollama_num_ctx,
                "temperature": 0.3,
            },
        }

        async with self._client.stream(
            "POST",
            f"{self._settings.ollama_base_url}/api/generate",
            json=payload,
        ) as response:
            response.raise_for_status()
            async for line in response.aiter_lines():
                if not line:
                    continue
                try:
                    chunk = json.loads(line)
                    token = chunk.get("response", "")
                    if token:
                        yield token
                    if chunk.get("done", False):
                        return
                except json.JSONDecodeError:
                    continue

    def _fallback_summary(self, results: list[dict]) -> str:
        """Simple fallback if the LLM fails."""
        if not results:
            return "The query returned no results."
        return f"The query returned {len(results)} row(s). Please review the data table above."

    async def close(self) -> None:
        await self._client.aclose()
