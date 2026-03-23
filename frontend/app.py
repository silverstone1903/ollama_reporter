"""Streamlit frontend – Chat-based data analysis interface."""

from __future__ import annotations

import asyncio
import json
import os
import time

import httpx
import pandas as pd
import streamlit as st
import websockets

API_URL = os.getenv("BACKEND_API_URL", "http://localhost:8000")

EXAMPLE_QUERIES = [
    "What are the top 5 customers by total spending?",
    "Show monthly revenue trend for the last 12 months",
    "Which product categories have the highest profit margins?",
    "How many orders are in each status?",
    "What is the average order value by customer segment?",
    "List products that are running low on stock (below 20 units)",
]


def setup_page() -> None:
    st.set_page_config(page_title="Ollama Reporter", page_icon="📊", layout="wide")
    st.markdown(
        """
        <style>
        div[data-testid="stHorizontalBlock"] > div { padding: 0 2px; }
        .stChatMessage { max-width: 100%; }
        .schema-table th { background-color: #262730; }
        </style>
        """,
        unsafe_allow_html=True,
    )


def init_state() -> None:
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "processing" not in st.session_state:
        st.session_state.processing = False
    if "pending_question" not in st.session_state:
        st.session_state.pending_question = None


def api_get(path: str, timeout: int = 10) -> dict | list | None:
    try:
        response = httpx.get(f"{API_URL}{path}", timeout=timeout)
        response.raise_for_status()
        return response.json()
    except Exception:
        return None


def api_post(path: str, payload: dict | None = None, timeout: int = 10) -> dict:
    response = httpx.post(f"{API_URL}{path}", json=payload, timeout=timeout)
    response.raise_for_status()
    return response.json()


def ws_url(path: str) -> str:
    base = API_URL.rstrip("/")
    if base.startswith("https://"):
        base = "wss://" + base[len("https://") :]
    elif base.startswith("http://"):
        base = "ws://" + base[len("http://") :]
    return f"{base}{path}"


async def stream_query_ws(
    question: str,
    status_slot,
    summary_slot,
) -> dict:
    message_data = {
        "sql": "",
        "results": [],
        "row_count": 0,
        "summary": "",
        "duration_ms": 0,
    }
    ws_endpoint = ws_url("/ws/query")

    async with websockets.connect(ws_endpoint, open_timeout=10, close_timeout=5) as ws:
        await ws.send(json.dumps({"question": question}))
        summary_buffer = ""

        while True:
            raw = await ws.recv()
            event = json.loads(raw)
            event_type = event.get("event")

            if event_type == "status":
                status_slot.info(f"🔄 {event.get('message', 'Working...')}")
                continue

            if event_type == "sql":
                message_data["sql"] = event.get("sql", "")
                continue

            if event_type == "data":
                message_data["results"] = event.get("results", [])
                message_data["row_count"] = event.get(
                    "row_count", len(message_data["results"])
                )
                continue

            if event_type == "summary_token":
                token = event.get("token", "")
                summary_buffer += token
                summary_slot.markdown(summary_buffer + "▌")
                continue

            if event_type == "done":
                message_data["duration_ms"] = event.get("duration_ms", 0)
                message_data["summary"] = summary_buffer.strip()
                summary_slot.markdown(message_data["summary"])
                status_slot.empty()
                return message_data

            if event_type == "error":
                raise RuntimeError(event.get("message", "Unknown WebSocket error"))


def run_stream_query_ws(question: str, status_slot, summary_slot) -> dict:
    return asyncio.run(stream_query_ws(question, status_slot, summary_slot))


def get_error_message(error: Exception) -> str:
    if isinstance(error, httpx.HTTPStatusError):
        try:
            return str(error.response.json().get("detail", str(error)))
        except Exception:
            return str(error)
    if isinstance(error, httpx.ConnectError):
        return "Cannot reach the backend. Make sure the API server is running."
    if isinstance(error, httpx.ReadTimeout):
        return (
            "Query timed out. The question might be too complex — try simplifying it."
        )
    return str(error)


def results_to_csv(results: list[dict]) -> str:
    if not results:
        return ""
    return pd.DataFrame(results).to_csv(index=False)


def render_schema_table(columns: list[dict]) -> None:
    rows = []
    for col in columns:
        rows.append(
            {
                "": "🔑" if col.get("is_primary_key") else "",
                "Column": col.get("name", ""),
                "Type": col.get("data_type", ""),
                "Null": "NULL" if col.get("is_nullable") else "NOT NULL",
                "Comment": col.get("comment") or "",
            }
        )
    if rows:
        st.dataframe(pd.DataFrame(rows), hide_index=True, width='stretch')


def render_sidebar() -> None:
    with st.sidebar:
        st.header("📊 Ollama Reporter")
        st.caption("Agentic data analysis with local LLMs")

        st.divider()
        health = api_get("/health", timeout=5)
        if isinstance(health, dict):
            c1, c2 = st.columns(2)
            with c1:
                (st.success if health.get("ollama") else st.error)(
                    "Ollama ✓" if health.get("ollama") else "Ollama ✗", icon="🧠"
                )
            with c2:
                (st.success if health.get("database") else st.error)(
                    "Database ✓" if health.get("database") else "Database ✗", icon="🗄️"
                )
        else:
            st.error("Backend unreachable", icon="⚠️")

        st.divider()
        st.subheader("🗂️ Database Schema")
        schema = api_get("/schema", timeout=10)
        if isinstance(schema, list) and schema:
            for table in schema:
                table_name = table.get("table_name", "unknown")
                row_count = table.get("row_count")
                badge = f" ({row_count:,} rows)" if row_count else ""
                with st.expander(f"📋 **{table_name}**{badge}"):
                    if table.get("comment"):
                        st.caption(table["comment"])
                    render_schema_table(table.get("columns", []))
        else:
            st.info("Schema not available")

        st.divider()
        st.subheader("📜 Query History")
        history_data = api_get("/history", timeout=10)
        items = history_data.get("items", []) if isinstance(history_data, dict) else []
        if items:
            for idx, item in enumerate(items[:10]):
                timestamp = item.get("timestamp", "")[:19].replace("T", " ")
                duration_ms = item.get("duration_ms", 0)
                with st.expander(f"🕒 {timestamp} ({duration_ms/1000:.1f}s)"):
                    st.markdown(f"**Q:** {item.get('question', '')}")
                    st.code(item.get("generated_sql", ""), language="sql")
                    st.caption(
                        f"📊 {item.get('row_count', 0)} rows · {item.get('summary', '')[:120]}..."
                    )
                    if st.button("↩️ Re-ask", key=f"reask_{idx}"):
                        st.session_state.pending_question = item.get("question", "")
                        st.rerun()
        else:
            st.info("No queries yet")

        st.divider()
        stats = api_get("/stats", timeout=5)
        if isinstance(stats, dict):
            c1, c2 = st.columns(2)
            with c1:
                st.metric(
                    "Cache", f"{stats.get('cache_size', 0)}/{stats.get('cache_max', 0)}"
                )
            with c2:
                st.metric(
                    "History",
                    f"{stats.get('history_size', 0)}/{stats.get('history_max', 0)}",
                )

        st.divider()
        c1, c2 = st.columns(2)
        with c1:
            if st.button("🗑️ Clear Chat", width='stretch'):
                st.session_state.messages = []
                st.rerun()
        with c2:
            if st.button("🔄 Clear Cache", width='stretch'):
                try:
                    api_post("/cache/clear", timeout=5)
                except Exception:
                    pass
                st.rerun()

        st.divider()
        with st.expander("❓ Help & About"):
            st.markdown(
                """
**Ollama Reporter** converts natural language questions into SQL,
runs them against a PostgreSQL database, and summarises the results
— all using local LLMs via [Ollama](https://ollama.com).

---

**How it works**

1. Your question is sent to `qwen2.5-coder:14b` which generates a SQL query
2. The SQL is validated (SELECT-only, table whitelist, AST checks)
3. The query runs against PostgreSQL using a **read-only** user
4. `llama3:8b` summarises the results in plain English

**Tips for better results**

- Be specific: *"Top 5 products by revenue in 2025"* > *"Show products"*
- Mention table concepts: *customers, orders, products, order items*
- Ask for aggregations: *count, sum, average, min, max, trend*
- Specify time ranges when relevant: *last 3 months, this year*
- Results are capped at **500 rows** and queries timeout at **30 s**

**Available tables**

| Table | Description |
|-------|-------------|
| `customers` | Customer master data (name, email, city, segment) |
| `products` | Product catalog (name, category, price, cost, stock) |
| `orders` | Order headers (customer, date, status, ship mode) |
| `order_items` | Line items (product, quantity, price, discount) |

**Keyboard shortcuts**

- `Enter` — Send question
- Click any **example pill** to try a pre-built query
- Click **↩️ Re-ask** in history to replay a past question

**Links**

- API Docs: [Swagger UI](http://localhost:8000/docs) ·
  [ReDoc](http://localhost:8000/redoc)
- Health: [/health](http://localhost:8000/health)
                """
            )


def render_examples() -> None:
    if st.session_state.messages:
        return
    st.markdown("**Try an example:**")
    columns = st.columns(3)
    for idx, example in enumerate(EXAMPLE_QUERIES):
        with columns[idx % 3]:
            if st.button(example, key=f"example_{idx}", width='stretch'):
                st.session_state.pending_question = example
                st.rerun()
    st.divider()


def render_assistant_content(message: dict, download_key_prefix: str) -> None:
    data = message.get("data", {})

    sql = data.get("sql")
    if sql:
        with st.expander("🔍 Generated SQL", expanded=False):
            st.code(sql, language="sql")

    results = data.get("results", [])
    if results:
        row_count = data.get("row_count", len(results))
        with st.expander(f"📋 Results ({row_count} rows)", expanded=True):
            st.dataframe(pd.DataFrame(results), width='stretch')
            csv_data = results_to_csv(results)
            if csv_data:
                st.download_button(
                    label="⬇️ Download CSV",
                    data=csv_data,
                    file_name="query_results.csv",
                    mime="text/csv",
                    key=f"{download_key_prefix}_{int(time.time() * 1000)}",
                )

    if data.get("summary"):
        st.markdown(data["summary"])
    elif message.get("content"):
        st.markdown(message["content"])

    duration_ms = data.get("duration_ms")
    if duration_ms:
        badge = " ⚡ cached" if data.get("cached", False) else ""
        st.caption(f"⏱️ {duration_ms / 1000:.1f}s{badge}")


def render_chat_history() -> None:
    for idx, message in enumerate(st.session_state.messages):
        with st.chat_message(message["role"]):
            if message["role"] == "user":
                st.markdown(message["content"])
            else:
                render_assistant_content(message, f"dl_history_{idx}")


def get_current_question() -> str | None:
    question = st.chat_input(
        "Ask a question about your data...",
        disabled=st.session_state.processing,
    )
    if st.session_state.pending_question:
        question = st.session_state.pending_question
        st.session_state.pending_question = None
    return question


def append_error_message(error_text: str) -> None:
    st.session_state.messages.append(
        {
            "role": "assistant",
            "content": f"Error: {error_text}",
            "data": {},
        }
    )


def handle_question(question: str) -> None:
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):
        status_slot = st.empty()
        body_slot = st.container()

        st.session_state.processing = True
        status_slot.info("🔄 Connecting to streaming endpoint...")

        try:
            stream_summary_slot = body_slot.empty()
            data = run_stream_query_ws(
                question,
                status_slot=status_slot,
                summary_slot=stream_summary_slot,
            )
            stream_summary_slot.empty()

            message = {
                "role": "assistant",
                "content": data.get("summary", ""),
                "data": {
                    "sql": data.get("sql", ""),
                    "results": data.get("results", []),
                    "row_count": data.get("row_count", 0),
                    "summary": data.get("summary", ""),
                    "duration_ms": data.get("duration_ms", 0),
                },
            }

            with body_slot:
                render_assistant_content(message, "dl_current")
            st.session_state.messages.append(message)

        except Exception as error:
            ws_error = str(error)
            status_slot.warning(
                f"⚠️ WebSocket failed ({ws_error}). Falling back to HTTP..."
            )
            try:
                result = api_post("/query", payload={"question": question}, timeout=120)
                status_slot.empty()
                message = {
                    "role": "assistant",
                    "content": result.get("summary", ""),
                    "data": {
                        "sql": result.get("generated_sql", ""),
                        "results": result.get("raw_results", []),
                        "row_count": result.get("row_count", 0),
                        "summary": result.get("summary", ""),
                        "duration_ms": result.get("duration_ms", 0),
                    },
                }
                with body_slot:
                    render_assistant_content(message, "dl_current")
                st.session_state.messages.append(message)
            except Exception as http_error:
                text = get_error_message(http_error)
                status_slot.error(f"❌ {text}")
                append_error_message(text)
        finally:
            st.session_state.processing = False


def main() -> None:
    setup_page()
    init_state()
    render_sidebar()

    st.title("📊 Ask Your Data")
    render_examples()
    render_chat_history()

    question = get_current_question()
    if question:
        handle_question(question)


if __name__ == "__main__":
    main()
