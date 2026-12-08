# CricketDB — Python + Flask Full-Stack Web Application

A complete, responsive Cricbuzz/ESPNcricinfo-inspired **CricketDB** web application built with **Python, Flask, Jinja2, and SQLAlchemy 2.0** (supporting zero-config SQLite out of the box or MySQL 8.0 via `DATABASE_URL`).

## Features

- **Match Center (`/`)**: Live, Upcoming, and Completed match cards, status/search filtering, innings-derived scores, dynamic ticket search URLs (`quote_plus`), standings snapshot, and headlines.
- **Match Details (`/matches/<id>`)**: Atomic view counter, batting & bowling scorecards, ball-by-ball commentary, team squads, plus **new features**:
  - **Innings Run Progression (Worm) SVG Chart**
  - **Fan Win Predictor Poll** persisted via `POST /api/matches/<id>/vote`
- **Player Directory & Profiles (`/players`, `/players/<id>`)**: Searchable player directory by role/team and full career batting & bowling statistics.
- **Head-to-Head Player Comparison (`/compare`)**: Side-by-side statistical comparison between any two players.
- **Fantasy XI Team Builder (`/fantasy`)**: Interactive 11-player team builder enforcing a 100.0 credit budget, role quotas, and per-team limits via `POST /api/fantasy/validate`.
- **Points Table (`/points-table`), Series & Squads (`/series`), and News (`/news`)**.
- **Dark / Light Broadcast Theme Switcher** and **JSON REST API (`/api/...`)**.

## Quick Start

```bash
cd /Users/syoganandareddy/.gemini/antigravity/scratch/cricketdb-flask-web
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python run.py
```

Then open **http://localhost:5050** in your browser.

## Running Tests

```bash
pytest -v
```
