"""Flask application factory for CricketDB."""

from __future__ import annotations

from flask import Flask, render_template

from cricket_app.config import Config
from cricket_app.database import db_manager
from cricket_app.routes.api import api_bp
from cricket_app.routes.web import web_bp
from cricket_app.seed import seed_database_if_empty


def create_app(test_config: dict | None = None) -> Flask:
    """Create and configure the CricketDB Flask application."""
    app = Flask(
        __name__,
        template_folder="templates",
        static_folder="static",
    )
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    db_manager.init_app(app.config["DATABASE_URL"])
    db_manager.create_tables()

    if app.config.get("AUTO_SEED_DB", True):
        db = db_manager.get_session()
        try:
            seed_database_if_empty(db)
        finally:
            db_manager.remove_session()

    @app.teardown_appcontext
    def shutdown_session(_exc=None):
        db_manager.remove_session()

    app.register_blueprint(web_bp)
    app.register_blueprint(api_bp)

    @app.errorhandler(404)
    def not_found(_error):
        return render_template("404.html"), 404

    return app
