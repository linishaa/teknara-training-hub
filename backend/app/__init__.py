import os
from pathlib import Path
from flask import Flask, jsonify, request
from app.config import Config, TestingConfig
from app.extensions import db
import app.models  # noqa: F401
from app.models.programme import Programme
from app.models.user import User
from app.routes import register_blueprints
from app.security import ROLE_HR_ADMIN, hash_password


def create_app(env_name: str | None = None) -> Flask:
    app = Flask(__name__)
    if env_name == "testing":
        app.config.from_object(TestingConfig)
    else:
        app.config.from_object(Config)

    Path(app.config["UPLOAD_STORAGE_DIR"]).mkdir(parents=True, exist_ok=True)
    db.init_app(app)
    register_blueprints(app)

    @app.after_request
    def add_security_and_cors_headers(response):
        origin = request.headers.get("Origin")
        if origin and origin in app.config.get("CORS_ORIGINS", []):
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Access-Control-Allow-Credentials"] = "true"
            response.headers["Access-Control-Allow-Headers"] = "Content-Type, X-CSRF-Token"
            response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, PATCH, DELETE, OPTIONS"
            response.headers["Vary"] = "Origin"

        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

    @app.route("/api/<path:_any>", methods=["OPTIONS"])
    def cors_preflight(_any):
        return ("", 204)

    @app.get("/api/health")
    def health_check():
        return jsonify({"status": "ok", "service": "teknara-training-hub"}), 200

    @app.errorhandler(404)
    def not_found(_err):
        return jsonify({"error": "Resource not found."}), 404

    @app.errorhandler(403)
    def forbidden(err):
        return jsonify({"error": getattr(err, "description", "Access denied.")}), 403

    @app.errorhandler(413)
    def payload_too_large(_err):
        return jsonify({"error": "Uploaded file exceeds maximum allowed size."}), 413

    @app.cli.command("seed-admin")
    def seed_admin_command():
        """Seed the three core programmes (if missing) and bootstrap the initial HR Admin."""
        seed_core_programmes()
        name = os.environ.get("BOOTSTRAP_ADMIN_NAME", "Teknara HR Admin")
        email = os.environ.get("BOOTSTRAP_ADMIN_EMAIL", "admin@teknara.local").lower()
        password = os.environ.get("BOOTSTRAP_ADMIN_PASSWORD")
        if not password:
            print("ERROR: BOOTSTRAP_ADMIN_PASSWORD environment variable must be set.")
            return

        if User.query.filter_by(email=email).first():
            print(f"Admin user {email} already exists.")
            return

        admin = User(
            full_name=name,
            email=email,
            password_hash=hash_password(password),
            role=ROLE_HR_ADMIN,
            is_active=True,
        )
        db.session.add(admin)
        db.session.commit()
        print(f"Created HR Admin user: {email}")

    return app


def seed_core_programmes() -> None:
    defaults = [
        (
            "ai-ml-python",
            "AI & MACHINE LEARNING WITH PYTHON",
            "Applied machine learning, deep learning, neural architectures, and production AI engineering with Python, Scikit-Learn, and modern LLM workflows.",
            "#4f46e5",
        ),
        (
            "full-stack-python",
            "FULL STACK DEVELOPMENT WITH PYTHON",
            "End-to-end web engineering with Python, Flask, REST APIs, PostgreSQL, React, TypeScript, authentication, and cloud deployment.",
            "#0284c7",
        ),
        (
            "data-science",
            "DATA SCIENCE",
            "Statistical modelling, exploratory data analysis, SQL analytics, data visualization, and business intelligence pipelines.",
            "#059669",
        ),
    ]
    for slug, name, desc, color in defaults:
        if not Programme.query.filter_by(slug=slug).first():
            db.session.add(Programme(slug=slug, name=name, description=desc, accent_color=color))
    db.session.commit()
