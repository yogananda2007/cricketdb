# CricketDB — Full-Stack Python Cricket Platform

Monorepo containing both CricketDB Python applications:

1. **[`cricketdb-flask-web/`](./cricketdb-flask-web)** — Full-stack **Flask + Jinja2 + SQLAlchemy 2.0** website (Match Center, Live Scorecards, Ball-by-Ball Commentary, Run Worm SVG Chart, Fan Win Predictor Poll, Player Directory & Head-to-Head Comparison, Fantasy XI Builder, Points Table, Series & Squads, and News).
2. **[`cricketdb-python-backend/`](./cricketdb-python-backend)** — **FastAPI + SQLAlchemy 2.0 + Pydantic v2 + PyMySQL** REST API backend built for MySQL 8.0 (`cricketdb`) and Angular (`http://localhost:4200`).

---

## Quick Start

### 1. Run the Flask Website (`http://localhost:5050`)
```bash
cd cricketdb-flask-web
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python run.py
```

### 2. Run the FastAPI Backend (`http://localhost:8080`)
```bash
cd cricketdb-python-backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --port 8080
```
