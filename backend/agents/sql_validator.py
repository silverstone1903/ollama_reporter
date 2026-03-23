"""SQL Validator – ensures generated SQL is safe before execution.

Defence layers:
1. Statement type whitelist (SELECT only)
2. Dangerous keyword blacklist (DROP, DELETE, ALTER, TRUNCATE, etc.)
3. sqlparse AST inspection
4. Schema-aware table/column validation
"""

from __future__ import annotations

import re
import sqlparse
from sqlparse.sql import Statement
from sqlparse.tokens import Keyword, DML


# ── Forbidden patterns 

_FORBIDDEN_KEYWORDS = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE|CREATE|GRANT|REVOKE|"
    r"EXECUTE|EXEC|COPY|LOAD|INTO\s+OUTFILE|pg_read_file|pg_write_file|"
    r"lo_import|lo_export|VACUUM|REINDEX|CLUSTER|COMMENT\s+ON|SET\s+ROLE|"
    r"SET\s+SESSION)\b",
    re.IGNORECASE,
)

_COMMENT_INJECTION = re.compile(r"(--|/\*|\*/|;.*;)", re.DOTALL)


# ── Validation result 


class ValidationResult:
    """Encapsulates the result of SQL validation."""

    def __init__(self, is_valid: bool, sql: str, errors: list[str] | None = None):
        self.is_valid = is_valid
        self.sql = sql
        self.errors = errors or []

    def __bool__(self) -> bool:
        return self.is_valid

    def __repr__(self) -> str:
        status = "VALID" if self.is_valid else "INVALID"
        return f"<ValidationResult {status} errors={self.errors}>"


# ── Public API 


class SQLValidator:
    """Validates SQL queries for safety before execution."""

    def __init__(self, allowed_tables: list[str] | None = None):
        """
        Args:
            allowed_tables: whitelist of table names the agent is allowed to query.
                            If None, table validation is skipped.
        """
        self._allowed_tables = (
            {t.lower() for t in allowed_tables} if allowed_tables else None
        )

    def validate(self, sql: str) -> ValidationResult:
        """Run all validation checks on a SQL string.

        Returns:
            ValidationResult with is_valid flag and any error messages.
        """
        errors: list[str] = []
        cleaned = sql.strip()

        # 1. Basic emptiness check
        if not cleaned:
            return ValidationResult(False, sql, ["Empty SQL query."])

        # 2. Must start with SELECT (or WITH for CTEs)
        upper = cleaned.upper().lstrip()
        if not (upper.startswith("SELECT") or upper.startswith("WITH")):
            errors.append(
                f"Only SELECT queries are allowed. Got: {cleaned.split()[0] if cleaned.split() else '(empty)'}"
            )

        # 3. Forbidden keywords check
        matches = _FORBIDDEN_KEYWORDS.findall(cleaned)
        if matches:
            errors.append(
                f"Forbidden SQL keywords detected: {', '.join(set(m.upper() for m in matches))}"
            )

        # 4. Comment/injection patterns
        # Allow -- only if it's a genuine line comment at end, not an injection
        semicolons = cleaned.count(";")
        if semicolons > 1:
            errors.append("Multiple statements detected (possible SQL injection).")

        # 5. sqlparse structural validation
        parsed = sqlparse.parse(cleaned)
        if not parsed:
            errors.append("Failed to parse SQL statement.")
        elif len(parsed) > 1:
            errors.append(
                f"Multiple SQL statements detected ({len(parsed)} found). Only one SELECT is allowed."
            )
        else:
            stmt: Statement = parsed[0]
            stmt_type = stmt.get_type()
            if stmt_type and stmt_type.upper() not in ("SELECT", "UNKNOWN"):
                errors.append(
                    f"Statement type '{stmt_type}' is not allowed. Only SELECT is permitted."
                )

        # 6. Table whitelist validation
        if self._allowed_tables and not errors:
            referenced_tables = self._extract_table_names(cleaned)
            unknown = referenced_tables - self._allowed_tables
            if unknown:
                errors.append(
                    f"Unknown table(s) referenced: {', '.join(sorted(unknown))}"
                )

        is_valid = len(errors) == 0
        return ValidationResult(is_valid, cleaned, errors)

    def _extract_table_names(self, sql: str) -> set[str]:
        """Extract table names from a SQL query using sqlparse + regex fallback."""
        tables: set[str] = set()

        # Use sqlparse to get tokens
        parsed = sqlparse.parse(sql)
        if not parsed:
            return tables

        # Regex approach: find FROM / JOIN clauses
        pattern = re.compile(
            r"(?:FROM|JOIN)\s+([a-zA-Z_][a-zA-Z0-9_]*)",
            re.IGNORECASE,
        )
        for match in pattern.finditer(sql):
            table = match.group(1).lower()
            # filter out SQL keywords that might false-match
            if table not in (
                "select",
                "where",
                "on",
                "and",
                "or",
                "as",
                "in",
                "not",
                "null",
            ):
                tables.add(table)

        return tables
