from pathlib import Path

from flask import Flask

from .db import close_db, init_db
from .service import RunImportService


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY="dev",
        DATABASE=Path(app.instance_path) / "fitness_tracker.db",
        UPLOAD_DIR=Path(app.instance_path) / "uploads",
    )

    if test_config:
        app.config.update(test_config)

    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    Path(app.config["UPLOAD_DIR"]).mkdir(parents=True, exist_ok=True)

    init_db(app)
    app.teardown_appcontext(close_db)

    from .web import bp as web_bp

    app.register_blueprint(web_bp)
    app.extensions["run_service"] = RunImportService(
        app.config["DATABASE"],
        app.config["UPLOAD_DIR"],
    )

    return app

