# 📊 Ollama Reporter

Agentic data analysis interface that converts natural language questions into SQL, executes them against PostgreSQL and returns human-readable summaries.

---

### Architecture

```text
                ┌────────────────┐   ┌──────────────┐   ┌──────────────┐   ┌───────────────┐   ┌──────────────┐
                │ Schema Browser │──►│  SQL Generate│──►│ SQL Validate │──►│ SQL Execute   │──►│   Summary    │
                │ (PostgreSQL)   │   │ (qwen2.5)    │   │ (Validator)  │   │ (PostgreSQL)  │   │    (llama3)  │
                └────────────────┘   └──────────────┘   └──────────────┘   └───────────────┘   └──────────────┘
```

### Prerequisites

1. [Ollama](https://ollama.com) installed with GPU support
2. [Docker Desktop](https://www.docker.com/products/docker-desktop/) with WSL2 backend (Windows) or native (Linux/macOS)

```bash
git clone https://github.com/silverstone1903/ollama_reporter
cd ollama_reporter
cp .env.example .env # Edit .env if you need to change defaults
```

```bash
# Pull required models from Ollama registry
ollama pull qwen2.5-coder:14b # SQL generation
ollama pull llama3:8b # Result narration
```

```bash
# Build and start all services
docker compose up --build -d
```

```bash
# Stop and remove volume
docker compose down -v
```

This starts 3 services:

- PostgreSQL on port `5432` (auto-creates tables + seeds 300 sample orders)
- FastAPI Backend on port `8000` (API docs at `/docs`)
- Streamlit Frontend on port `8501`

### 4. Open the App

Navigate to <http://localhost:8501> and start asking questions!

### API Endpoints

| Method | Endpoint        | Description                        |
|--------|-----------------|------------------------------------|
| POST   | `/query`        | NL question → SQL + results + summary |
| WS     | `/ws/query`     | Streaming pipeline via WebSocket   |
| GET    | `/schema`       | Database schema metadata           |
| GET    | `/health`       | Health check (Ollama + DB)         |
| GET    | `/history`      | Recent query history               |
| GET    | `/stats`        | Cache & history metrics            |
| POST   | `/cache/clear`  | Clear the query cache              |
| GET    | `/docs`         | Interactive API documentation      |

### Project Structure

```text
|   .env.example
|   .gitignore
|   docker-compose.yml
|   pyproject.toml
|   README.md
|   requirements.txt
+---backend
|   |   .dockerignore
|   |   config.py
|   |   Dockerfile
|   |   main.py
|   |   middleware.py
|   |   __init__.py
|   |   
|   +---agents
|   |       narrator.py
|   |       orchestrator.py
|   |       schema_manager.py
|   |       sql_executor.py
|   |       sql_generator.py
|   |       sql_validator.py
|   |       __init__.py     
|   +---db
|   |   |   connection.py
|   |   |   __init__.py
|   |   |   
|   |   \---init
|   |           01_schema.sql
|   |           02_seed.sql
|   |           03_readonly_user.sql
|   |           
|   +---models
|   |       schemas.py
|   |       __init__.py
|   |       
|   \---prompts
|           narration.txt
|           sql_generation.txt               
+---frontend
|       .dockerignore
|       app.py
|       Dockerfile
```

### View logs

```bash
docker compose logs -f backend    
docker compose logs -f frontend   
docker compose logs -f            
```

### Screenshot

<img src="https://silverstone1903.github.io/images/ollama_reporter_3.png" width="100%" />
