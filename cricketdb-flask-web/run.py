"""Entrypoint for running the CricketDB Flask web server."""

from cricket_app import create_app

app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=app.config.get("PORT", 5050), debug=app.config.get("DEBUG", True))
