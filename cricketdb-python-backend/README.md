# CricketDB Python Backend (FastAPI + SQLAlchemy 2.0 + PyMySQL)

Senior-engineered Python 3.11+ backend migration for **CricketDB**, connecting to MySQL 8.0 (`cricketdb` on `localhost:3306`) and serving the Angular frontend at `http://localhost:4200`.

## Project Structure

```text
cricketdb-python-backend/
├── app/
│   ├── main.py              # FastAPI app, lifespan, CORS, health check, /api routers
│   ├── config.py            # pydantic-settings config from .env
│   ├── database.py          # SQLAlchemy 2.0 engine, SessionLocal, Base, get_db, SchemaInspector
│   ├── models/              # SQLAlchemy 2.0 ORM models & read-only SQL view helpers
│   ├── schemas/             # Pydantic v2 DTOs (from_attributes=True)
│   ├── repositories/        # Data access layer, filtering, atomic increments, upserts
│   ├── services/            # Match, player, sync, and ticket URL business logic
│   └── routers/             # Modular FastAPI routers (matches, players, points_table)
├── tests/
│   └── test_api.py          # Automated endpoint, math safety, sync, and schema fallback tests
├── .env.example
├── requirements.txt
└── README.md
```

## Quick Start

1. **Create and activate a virtual environment**:
   ```bash
   cd cricketdb-python-backend
   python3 -m venv .venv
   source .venv/bin/activate
   ```

2. **Install dependencies**:
   ```bash
   pip install --upgrade pip
   pip install -r requirements.txt
   ```

3. **Configure environment variables**:
   ```bash
   cp .env.example .env
   # Edit .env with your MySQL credentials in DATABASE_URL and optional CRICKET_API_KEY
   ```

4. **Run the FastAPI server on port 8080** (matching Spring Boot's default port for Angular):
   ```bash
   uvicorn app.main:app --reload --port 8080
   ```

## Verification Checklist

- **Swagger UI & OpenAPI Docs**: Open `http://localhost:8080/docs`
- **Health Check**:
  ```bash
  curl -s http://localhost:8080/api/health | python3 -m json.tool
  ```
- **List Matches (with status & search)**:
  ```bash
  curl -s "http://localhost:8080/api/matches?status=ALL" | python3 -m json.tool
  curl -s "http://localhost:8080/api/matches?status=LIVE&search=IND" | python3 -m json.tool
  ```
- **Match Details (scorecards + ball-by-ball)**:
  ```bash
  curl -s http://localhost:8080/api/matches/1/details | python3 -m json.tool
  ```
- **Atomic View Count Increment**:
  ```bash
  curl -s -X POST http://localhost:8080/api/matches/1/view | python3 -m json.tool
  ```
- **Sync External Matches**:
  ```bash
  curl -s -X POST http://localhost:8080/api/matches/sync | python3 -m json.tool
  # Or with explicit non-live reference seed fallback:
  curl -s -X POST "http://localhost:8080/api/matches/sync?allowFallback=true" | python3 -m json.tool
  ```
- **Player Profile & Career Stats**:
  ```bash
  curl -s http://localhost:8080/api/players/1/profile | python3 -m json.tool
  ```
- **Points Table (ordered by points & NRR)**:
  ```bash
  curl -s http://localhost:8080/api/points-table | python3 -m json.tool
  ```
- **Angular Frontend (`http://localhost:4200`)**:
  Verify CORS preflight headers:
  ```bash
  curl -i -X OPTIONS http://localhost:8080/api/matches \
    -H "Origin: http://localhost:4200" \
    -H "Access-Control-Request-Method: GET"
  ```

## Running Tests

```bash
pytest -v
```
