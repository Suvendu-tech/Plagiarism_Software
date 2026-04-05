"""
SQLAlchemy models: users, documents, plagiarism reports, search cache, job status.
Supports SQLite locally; set DATABASE_URL for PostgreSQL in production.
"""
import os
from datetime import datetime
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class User(db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    documents = db.relationship("Document", backref="user", lazy="dynamic")


class Document(db.Model):
    __tablename__ = "documents"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    filename = db.Column(db.String(512), nullable=False)
    stored_path = db.Column(db.String(1024))
    extracted_text = db.Column(db.Text)
    # Optional: page the user copied from (browsers do not embed URL in plain-text paste).
    source_url = db.Column(db.String(2048), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    reports = db.relationship("PlagiarismReport", backref="document", lazy="dynamic")


class PlagiarismReport(db.Model):
    __tablename__ = "plagiarism_reports"
    id = db.Column(db.Integer, primary_key=True)
    document_id = db.Column(db.Integer, db.ForeignKey("documents.id"), nullable=False)
    # JSON-serializable dict stored as text (SQLite-friendly)
    result_json = db.Column(db.Text)
    plagiarism_percent = db.Column(db.Float, default=0.0)
    ai_probability = db.Column(db.Float, default=0.0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class SearchCache(db.Model):
    """Cache DuckDuckGo / snippet lookups to respect rate limits."""
    __tablename__ = "search_cache"
    id = db.Column(db.Integer, primary_key=True)
    query_hash = db.Column(db.String(64), unique=True, index=True)
    result_json = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class JobStatus(db.Model):
    """Background job progress for real-time UI polling."""
    __tablename__ = "job_status"
    id = db.Column(db.String(36), primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    document_id = db.Column(db.Integer, db.ForeignKey("documents.id"))
    status = db.Column(db.String(32), default="pending")  # pending, running, done, error
    progress = db.Column(db.Float, default=0.0)
    message = db.Column(db.String(512))
    report_id = db.Column(db.Integer, db.ForeignKey("plagiarism_reports.id"))
    error = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


def _ensure_sqlite_schema(engine) -> None:
    """Add columns introduced after first deploy (SQLite has no auto-migrate)."""
    if not str(engine.url).startswith("sqlite"):
        return
    try:
        from sqlalchemy import inspect, text

        insp = inspect(engine)
        cols = {c["name"] for c in insp.get_columns("documents")}
        if "source_url" not in cols:
            with engine.connect() as conn:
                conn.execute(
                    text("ALTER TABLE documents ADD COLUMN source_url VARCHAR(2048)")
                )
                conn.commit()
    except Exception:
        pass


def init_db(app):
    # Default SQLite file at project root (parent of backend/) for stable paths
    _backend_dir = os.path.dirname(os.path.abspath(__file__))
    _root = os.path.dirname(_backend_dir)
    _default_sqlite = "sqlite:///" + os.path.join(_root, "plagiarism.db").replace("\\", "/")
    db_uri = os.environ.get("DATABASE_URL", _default_sqlite)
    app.config["SQLALCHEMY_DATABASE_URI"] = db_uri
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    db.init_app(app)
    with app.app_context():
        db.create_all()
        _ensure_sqlite_schema(db.engine)
