from __future__ import annotations
from dataclasses import dataclass, field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from backend.db.connection import get_engine

@dataclass
class ColumnMeta:
    name: str
    data_type: str
    is_nullable: bool
    is_primary_key: bool = False
    foreign_key: str | None = None  # e.g. "customers(id)"
    comment: str | None = None


@dataclass
class TableMeta:
    name: str
    columns: list[ColumnMeta] = field(default_factory=list)
    row_count: int = 0
    comment: str | None = None


_TABLES_SQL = text(
    """
    SELECT
        t.table_name,
        obj_description(c.oid) AS table_comment
    FROM information_schema.tables t
    JOIN pg_catalog.pg_class c ON c.relname = t.table_name
    WHERE t.table_schema = 'public'
      AND t.table_type = 'BASE TABLE'
    ORDER BY t.table_name;
"""
)

_COLUMNS_SQL = text(
    """
    SELECT
        c.column_name,
        c.data_type,
        c.is_nullable,
        c.character_maximum_length,
        c.numeric_precision,
        col_description(
            (SELECT oid FROM pg_class WHERE relname = c.table_name), c.ordinal_position
        ) AS column_comment
    FROM information_schema.columns c
    WHERE c.table_schema = 'public'
      AND c.table_name = :table_name
    ORDER BY c.ordinal_position;
"""
)

_PK_SQL = text(
    """
    SELECT kcu.column_name
    FROM information_schema.table_constraints tc
    JOIN information_schema.key_column_usage kcu
        ON tc.constraint_name = kcu.constraint_name
       AND tc.table_schema = kcu.table_schema
    WHERE tc.constraint_type = 'PRIMARY KEY'
      AND tc.table_schema = 'public'
      AND tc.table_name = :table_name;
"""
)

_FK_SQL = text(
    """
    SELECT
        kcu.column_name,
        ccu.table_name  AS ref_table,
        ccu.column_name AS ref_column
    FROM information_schema.table_constraints tc
    JOIN information_schema.key_column_usage kcu
        ON tc.constraint_name = kcu.constraint_name
       AND tc.table_schema = kcu.table_schema
    JOIN information_schema.constraint_column_usage ccu
        ON tc.constraint_name = ccu.constraint_name
       AND tc.table_schema = ccu.table_schema
    WHERE tc.constraint_type = 'FOREIGN KEY'
      AND tc.table_schema = 'public'
      AND tc.table_name = :table_name;
"""
)

_ROW_COUNT_SQL = "SELECT count(*) FROM {table};"  # safe – table name validated

class SchemaManager:
    """Loads and caches the full public schema of the connected database."""

    def __init__(self, engine: AsyncEngine | None = None):
        self._engine = engine or get_engine()
        self._tables: list[TableMeta] = []
        self._loaded = False

    async def load(self) -> None:
        """Fetch all metadata from the database.  Safe to call multiple times."""
        async with self._engine.connect() as conn:
            # 1. Tables
            result = await conn.execute(_TABLES_SQL)
            table_rows = result.fetchall()

            tables: list[TableMeta] = []
            for trow in table_rows:
                table_name = trow[0]
                table_comment = trow[1]

                # 2. Columns
                col_result = await conn.execute(
                    _COLUMNS_SQL, {"table_name": table_name}
                )
                col_rows = col_result.fetchall()

                # 3. Primary keys
                pk_result = await conn.execute(_PK_SQL, {"table_name": table_name})
                pk_cols = {r[0] for r in pk_result.fetchall()}

                # 4. Foreign keys
                fk_result = await conn.execute(_FK_SQL, {"table_name": table_name})
                fk_map = {r[0]: f"{r[1]}({r[2]})" for r in fk_result.fetchall()}

                columns = []
                for crow in col_rows:
                    col = ColumnMeta(
                        name=crow[0],
                        data_type=crow[1],
                        is_nullable=crow[2] == "YES",
                        is_primary_key=crow[0] in pk_cols,
                        foreign_key=fk_map.get(crow[0]),
                        comment=crow[5],
                    )
                    columns.append(col)

                # 5. Row count
                count_result = await conn.execute(
                    text(f"SELECT count(*) FROM {table_name}")
                )
                row_count = count_result.scalar() or 0

                tables.append(
                    TableMeta(
                        name=table_name,
                        columns=columns,
                        row_count=row_count,
                        comment=table_comment,
                    )
                )

            self._tables = tables
            self._loaded = True

    @property
    def tables(self) -> list[TableMeta]:
        return self._tables

    def get_table(self, name: str) -> TableMeta | None:
        return next((t for t in self._tables if t.name == name), None)

    def table_names(self) -> list[str]:
        return [t.name for t in self._tables]

   
    def format_schema_for_llm(self, tables: list[str] | None = None) -> str:
        """Return a compact DDL-like string suitable for injection into a prompt.

        Args:
            tables: optional subset of table names.  None = all tables.
        """
        if not self._loaded:
            raise RuntimeError(
                "Schema not loaded. Call await schema_manager.load() first."
            )

        target = self._tables
        if tables:
            target = [t for t in self._tables if t.name in tables]

        parts: list[str] = []
        for t in target:
            lines = [
                f"-- {t.comment}" if t.comment else None,
                f"-- ({t.row_count} rows)",
            ]
            lines = [l for l in lines if l]
            lines.append(f"CREATE TABLE {t.name} (")

            col_defs = []
            for c in t.columns:
                tokens = [f"  {c.name}", c.data_type.upper()]
                if c.is_primary_key:
                    tokens.append("PRIMARY KEY")
                if not c.is_nullable and not c.is_primary_key:
                    tokens.append("NOT NULL")
                if c.foreign_key:
                    tokens.append(f"REFERENCES {c.foreign_key}")
                if c.comment:
                    tokens.append(f"-- {c.comment}")
                col_defs.append(" ".join(tokens))

            lines.append(",\n".join(col_defs))
            lines.append(");")
            parts.append("\n".join(lines))

        return "\n\n".join(parts)
