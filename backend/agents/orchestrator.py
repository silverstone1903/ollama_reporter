from __future__ import annotations
import hashlib
import json
import time
import logging
from collections import OrderedDict
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from datetime import datetime, timezone
from backend.agents.schema_manager import SchemaManager
from backend.agents.sql_generator import SQLGenerator
from backend.agents.sql_validator import SQLValidator
from backend.agents.sql_executor import SQLExecutor
from backend.agents.narrator import Narrator

logger = logging.getLogger(__name__)

MAX_SQL_RETRIES = 2


@dataclass
class PipelineResult:
    """Complete result from a single orchestrated query."""

    question: str
    generated_sql: str
    raw_results: list[dict]
    row_count: int
    summary: str
    duration_ms: int
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    validation_errors: list[str] = field(default_factory=list)
    error: str | None = None


class Orchestrator:
    """Coordinates the full NL → SQL → Results → Summary pipeline."""

    def __init__(self):
        self._schema_mgr = SchemaManager()
        self._sql_gen = SQLGenerator()
        self._sql_validator: SQLValidator | None = None  # initialized after schema load
        self._sql_exec = SQLExecutor()
        self._narrator = Narrator()
        self._schema_loaded = False
        self._history: list[PipelineResult] = []

        # LRU query cache: question_hash → PipelineResult
        self._cache: OrderedDict[str, PipelineResult] = OrderedDict()
        self.CACHE_MAX_SIZE = 100
        self.CACHE_TTL_SECONDS = 300  # 5 minutes

    @staticmethod
    def _cache_key(question: str) -> str:
        """Normalised hash of a question for cache lookup."""
        normalised = " ".join(question.lower().split())
        return hashlib.sha256(normalised.encode()).hexdigest()[:16]

    def _cache_get(self, question: str) -> PipelineResult | None:
        key = self._cache_key(question)
        if key not in self._cache:
            return None
        result = self._cache[key]
        age = (datetime.now(timezone.utc) - result.timestamp).total_seconds()
        if age > self.CACHE_TTL_SECONDS:
            del self._cache[key]
            return None
        # Move to end (most recent)
        self._cache.move_to_end(key)
        logger.info("Cache HIT for question (age=%.0fs): %s", age, question[:80])
        return result

    def _cache_put(self, question: str, result: PipelineResult) -> None:
        key = self._cache_key(question)
        self._cache[key] = result
        self._cache.move_to_end(key)
        if len(self._cache) > self.CACHE_MAX_SIZE:
            self._cache.popitem(last=False)

    async def initialize(self) -> None:
        """Load schema metadata (call once at startup or first query)."""
        if not self._schema_loaded:
            await self._schema_mgr.load()
            self._sql_validator = SQLValidator(
                allowed_tables=self._schema_mgr.table_names()
            )
            self._schema_loaded = True
            logger.info(
                "Orchestrator initialized – tables: %s",
                self._schema_mgr.table_names(),
            )

    def _error_result(
        self,
        question: str,
        start: float,
        error: str,
        sql: str = "",
        validation_errors: list[str] | None = None,
    ) -> PipelineResult:
        """Build a failed PipelineResult."""
        return PipelineResult(
            question=question,
            generated_sql=sql,
            raw_results=[],
            row_count=0,
            summary="",
            duration_ms=int((time.perf_counter() - start) * 1000),
            validation_errors=validation_errors or [],
            error=error,
        )

    async def _generate_valid_sql(self, question: str, schema_text: str, start: float):
        """Generate and validate SQL with retries. Returns (sql, errors, error_result|None)."""
        generated_sql = ""
        validation_errors: list[str] = []

        for attempt in range(1, MAX_SQL_RETRIES + 1):
            try:
                generated_sql = await self._sql_gen.generate(question, schema_text)
                logger.info("Attempt %d – Generated SQL:\n%s", attempt, generated_sql)
            except Exception as e:
                return (
                    "",
                    [],
                    self._error_result(question, start, f"SQL generation failed: {e}"),
                )

            result = self._sql_validator.validate(generated_sql)
            if result.is_valid:
                return result.sql, validation_errors, None

            validation_errors = result.errors
            logger.warning(
                "Attempt %d – Validation failed: %s", attempt, validation_errors
            )
            if attempt < MAX_SQL_RETRIES:
                question = (
                    f"{question}\n\nIMPORTANT: Your previous SQL had errors: "
                    f"{'; '.join(validation_errors)}. "
                    "Please fix these issues and generate a correct SELECT query."
                )

        return (
            generated_sql,
            validation_errors,
            self._error_result(
                question,
                start,
                f"SQL validation failed after {MAX_SQL_RETRIES} attempts: {'; '.join(validation_errors)}",
                sql=generated_sql,
                validation_errors=validation_errors,
            ),
        )

    async def query(self, question: str) -> PipelineResult:
        """Run the full agent pipeline for a user question."""
        cached = self._cache_get(question)
        if cached is not None:
            return cached

        start = time.perf_counter()
        await self.initialize()
        schema_text = self._schema_mgr.format_schema_for_llm()

        # Generate + validate SQL
        generated_sql, validation_errors, err = await self._generate_valid_sql(
            question, schema_text, start
        )
        if err:
            return err

        # Execute SQL
        try:
            raw_results = await self._sql_exec.execute(generated_sql)
        except RuntimeError as e:
            return self._error_result(
                question, start, f"Query execution failed: {e}", sql=generated_sql
            )

        row_count = len(raw_results)
        logger.info("Query returned %d rows.", row_count)

        # Narrate results
        try:
            summary = await self._narrator.narrate(
                question=question, sql=generated_sql, results=raw_results
            )
        except Exception as e:
            logger.error("Narration failed: %s", e)
            summary = f"The query returned {row_count} row(s). Unfortunately, I could not generate a natural language summary."

        elapsed = int((time.perf_counter() - start) * 1000)
        pipeline_result = PipelineResult(
            question=question,
            generated_sql=generated_sql,
            raw_results=raw_results,
            row_count=row_count,
            summary=summary,
            duration_ms=elapsed,
            validation_errors=validation_errors,
        )
        self._add_to_history(pipeline_result)
        self._cache_put(question, pipeline_result)
        return pipeline_result

    async def get_schema_info(self) -> list[dict]:
        """Return schema metadata as a list of dicts (for the /schema endpoint)."""
        await self.initialize()
        result = []
        for table in self._schema_mgr.tables:
            result.append(
                {
                    "table_name": table.name,
                    "comment": table.comment,
                    "row_count": table.row_count,
                    "columns": [
                        {
                            "name": col.name,
                            "data_type": col.data_type,
                            "is_nullable": col.is_nullable,
                            "is_primary_key": col.is_primary_key,
                            "foreign_key": col.foreign_key,
                            "comment": col.comment,
                        }
                        for col in table.columns
                    ],
                }
            )
        return result

    async def close(self) -> None:
        """Clean up HTTP clients."""
        await self._sql_gen.close()
        await self._narrator.close()

    # ── Streaming query (for WebSocket) ──────────────────────

    async def query_stream(self, question: str) -> AsyncIterator[str]:
        """Run the pipeline and yield JSON event strings for each stage.

        Event types:
          {"event": "status",  "stage": "...", "message": "..."}
          {"event": "sql",     "sql": "..."}
          {"event": "data",    "results": [...], "row_count": N}
          {"event": "summary_token", "token": "..."}
          {"event": "done",    "duration_ms": N}
          {"event": "error",   "message": "..."}
        """
        start = time.perf_counter()

        def _evt(data: dict) -> str:
            return json.dumps(data, default=str)

        # ── Initialize ───────────────────────────────────────
        try:
            yield _evt(
                {"event": "status", "stage": "schema", "message": "Loading schema..."}
            )
            await self.initialize()
        except Exception as e:
            yield _evt({"event": "error", "message": f"Schema load failed: {e}"})
            return

        schema_text = self._schema_mgr.format_schema_for_llm()

        # ── Generate + validate SQL ──────────────────────────
        yield _evt(
            {
                "event": "status",
                "stage": "sql_generation",
                "message": "Generating SQL...",
            }
        )
        generated_sql = ""
        current_question = question

        for attempt in range(1, MAX_SQL_RETRIES + 1):
            try:
                generated_sql = await self._sql_gen.generate(
                    current_question, schema_text
                )
            except Exception as e:
                yield _evt({"event": "error", "message": f"SQL generation failed: {e}"})
                return

            result = self._sql_validator.validate(generated_sql)
            if result.is_valid:
                generated_sql = result.sql
                break
            if attempt < MAX_SQL_RETRIES:
                current_question = (
                    f"{question}\n\nIMPORTANT: Your previous SQL had errors: "
                    f"{'; '.join(result.errors)}. Fix and generate a correct SELECT."
                )
                yield _evt(
                    {
                        "event": "status",
                        "stage": "sql_retry",
                        "message": f"Retrying SQL generation (attempt {attempt + 1})...",
                    }
                )
            else:
                yield _evt(
                    {
                        "event": "error",
                        "message": f"SQL validation failed: {'; '.join(result.errors)}",
                    }
                )
                return

        yield _evt({"event": "sql", "sql": generated_sql})

        # ── Execute SQL ──────────────────────────────────────
        yield _evt(
            {"event": "status", "stage": "execution", "message": "Running query..."}
        )
        try:
            raw_results = await self._sql_exec.execute(generated_sql)
        except RuntimeError as e:
            yield _evt({"event": "error", "message": f"Execution failed: {e}"})
            return

        yield _evt(
            {"event": "data", "results": raw_results, "row_count": len(raw_results)}
        )

        # ── Stream narration ─────────────────────────────────
        yield _evt(
            {
                "event": "status",
                "stage": "narration",
                "message": "Summarizing results...",
            }
        )
        full_summary = ""
        try:
            async for token in self._narrator.narrate_stream(
                question=question, sql=generated_sql, results=raw_results
            ):
                full_summary += token
                yield _evt({"event": "summary_token", "token": token})
        except Exception as e:
            logger.error("Streaming narration failed: %s", e)
            fallback = f"Query returned {len(raw_results)} row(s)."
            yield _evt({"event": "summary_token", "token": fallback})
            full_summary = fallback

        elapsed = int((time.perf_counter() - start) * 1000)
        yield _evt({"event": "done", "duration_ms": elapsed})

        # Store in history
        self._add_to_history(
            PipelineResult(
                question=question,
                generated_sql=generated_sql,
                raw_results=raw_results,
                row_count=len(raw_results),
                summary=full_summary,
                duration_ms=elapsed,
            )
        )

    # ── Query history

    MAX_HISTORY = 50

    def _add_to_history(self, result: PipelineResult) -> None:
        self._history.append(result)
        if len(self._history) > self.MAX_HISTORY:
            self._history = self._history[-self.MAX_HISTORY :]

    def get_history(self) -> list[PipelineResult]:
        return list(reversed(self._history))
