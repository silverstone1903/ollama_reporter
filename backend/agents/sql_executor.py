from __future__ import annotations
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from backend.db.connection import get_readonly_engine


class SQLExecutor:
    """Executes validated SELECT queries against the database."""

    # Hard ceiling to protect against runaway queries
    MAX_ROWS = 500
    STATEMENT_TIMEOUT_MS = 30_000  # 30 seconds

    def __init__(self, engine: AsyncEngine | None = None):
        self._engine = engine or get_readonly_engine()

    async def execute(self, sql: str) -> list[dict]:
        """Run a SQL query and return results as list[dict].

        Args:
            sql: a validated SELECT statement.

        Returns:
            List of row dicts, e.g. [{"name": "Alice", "total": 100.5}, ...]

        Raises:
            RuntimeError: on query failure.
        """
        # Ensure LIMIT is present – add one if missing
        safe_sql = self._ensure_limit(sql)

        try:
            async with self._engine.begin() as conn:
                # Set a per-statement timeout within this transaction
                await conn.execute(
                    text(f"SET LOCAL statement_timeout = '{self.STATEMENT_TIMEOUT_MS}'")
                )

                result = await conn.execute(text(safe_sql))
                columns = list(result.keys())
                rows = result.fetchall()

                # Convert to plain dicts with JSON-safe values
                output = []
                for row in rows:
                    row_dict = {}
                    for col, val in zip(columns, row):
                        # Convert Decimal, date, datetime to JSON-friendly types
                        if hasattr(val, "isoformat"):
                            row_dict[col] = val.isoformat()
                        elif isinstance(val, (int, float, str, bool, type(None))):
                            row_dict[col] = val
                        else:
                            row_dict[col] = str(val)
                    output.append(row_dict)

                return output

        except Exception as e:
            raise RuntimeError(f"SQL execution failed: {e}") from e

    def _ensure_limit(self, sql: str) -> str:
        """Add a LIMIT clause if the query doesn't already have one."""
        upper = sql.upper()
        if "LIMIT" not in upper:
            # Remove trailing semicolon, add LIMIT, re-add semicolon
            clean = sql.rstrip().rstrip(";")
            return f"{clean}\nLIMIT {self.MAX_ROWS};"
        return sql
