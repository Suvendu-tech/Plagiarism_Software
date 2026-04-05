"""
Flask API: JWT auth, uploads, plagiarism jobs, reports, history, PDF export.
Run: python app.py  (from backend/)
"""
import json
import os
import threading
import uuid
from datetime import timedelta
from typing import Optional
from urllib.parse import urlparse

import bcrypt
from dotenv import load_dotenv
from flask import Flask, jsonify, request, send_file
from flask_cors import CORS
from flask_jwt_extended import (
    JWTManager,
    create_access_token,
    get_jwt_identity,
    jwt_required,
)
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from werkzeug.utils import secure_filename

load_dotenv()

from database import db, init_db, User, Document, PlagiarismReport, JobStatus
from text_extractor import extract_from_txt, extract_text, preview_text
from processing import run_plagiarism_pipeline
from report_pdf import build_pdf_report

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(BASE_DIR)
UPLOAD_FOLDER = os.path.join(ROOT_DIR, "uploads")
REPORTS_FOLDER = os.path.join(ROOT_DIR, "reports")

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}
USE_CELERY = os.environ.get("USE_CELERY", "false").lower() == "true"


def _normalize_optional_source_url(raw) -> Optional[str]:
    """Validate optional paste source URL (http/https only)."""
    if raw is None or not isinstance(raw, str):
        return None
    u = raw.strip()
    if not u:
        return None
    if len(u) > 2048:
        return None
    if u.startswith("www."):
        u = "https://" + u
    p = urlparse(u)
    if p.scheme not in ("http", "https") or not p.netloc:
        return None
    return u


def create_app():
    app = Flask(__name__)
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-change-me-in-production")
    app.config["JWT_SECRET_KEY"] = os.environ.get("JWT_SECRET_KEY", "jwt-dev-change-me")
    app.config["JWT_ACCESS_TOKEN_EXPIRES"] = timedelta(hours=12)
    app.config["MAX_CONTENT_LENGTH"] = 25 * 1024 * 1024  # 25 MB

    # Comma-separated origins for browsers; native apps ignore CORS. Default allows local dev + Expo.
    _cors = os.environ.get(
        "CORS_ORIGINS",
        "http://127.0.0.1:5173,http://localhost:5173,http://localhost:8081,http://127.0.0.1:8081",
    )
    _origins = [o.strip() for o in _cors.split(",") if o.strip()]
    if not _origins:
        _origins = [
            "http://127.0.0.1:5173",
            "http://localhost:5173",
            "http://localhost:8081",
            "http://127.0.0.1:8081",
        ]
    CORS(
        app,
        supports_credentials=True,
        origins=_origins,
        allow_headers=["Content-Type", "Authorization"],
        methods=["GET", "POST", "OPTIONS"],
    )
    jwt = JWTManager(app)

    limiter = Limiter(
        get_remote_address,
        app=app,
        default_limits=["200 per day", "60 per minute"],
        storage_uri="memory://",
    )

    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    os.makedirs(REPORTS_FOLDER, exist_ok=True)
    init_db(app)

    def allowed_file(filename: str) -> bool:
        return "." in filename and os.path.splitext(filename)[1].lower() in ALLOWED_EXTENSIONS

    # --- Auth ---
    @app.route("/auth/register", methods=["POST"])
    @limiter.limit("10 per minute")
    def register():
        data = request.get_json(silent=True) or {}
        email = (data.get("email") or "").strip().lower()
        password = data.get("password") or ""
        if not email or len(password) < 6:
            return jsonify({"error": "Invalid email or password (min 6 chars)"}), 400
        if User.query.filter_by(email=email).first():
            return jsonify({"error": "Email already registered"}), 409
        pw_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
        user = User(email=email, password_hash=pw_hash)
        db.session.add(user)
        db.session.commit()
        return jsonify({"message": "Registered", "user_id": user.id}), 201

    @app.route("/auth/login", methods=["POST"])
    @limiter.limit("20 per minute")
    def login():
        data = request.get_json(silent=True) or {}
        email = (data.get("email") or "").strip().lower()
        password = data.get("password") or ""
        user = User.query.filter_by(email=email).first()
        if not user or not bcrypt.checkpw(
            password.encode("utf-8"), user.password_hash.encode("utf-8")
        ):
            return jsonify({"error": "Invalid credentials"}), 401
        token = create_access_token(identity=str(user.id))
        return jsonify({"access_token": token, "user_id": user.id})

    # --- Upload (alias POST /upload) ---
    @app.route("/upload", methods=["POST"])
    @jwt_required()
    @limiter.limit("30 per hour")
    def upload():
        uid = int(get_jwt_identity())
        if "file" not in request.files:
            return jsonify({"error": "No file part"}), 400
        f = request.files["file"]
        if not f.filename:
            return jsonify({"error": "Empty filename"}), 400
        if not allowed_file(f.filename):
            return jsonify({"error": "Only PDF, DOCX, TXT allowed"}), 400

        raw = f.read()
        fname = secure_filename(f.filename)
        doc_id_str = str(uuid.uuid4())
        stored_name = f"{doc_id_str}_{fname}"
        path = os.path.join(UPLOAD_FOLDER, stored_name)
        with open(path, "wb") as out:
            out.write(raw)

        try:
            text = extract_text(fname, raw)
        except Exception as e:
            os.remove(path)
            return jsonify({"error": f"Extraction failed: {e!s}"}), 400

        doc = Document(
            user_id=uid,
            filename=fname,
            stored_path=path,
            extracted_text=text,
        )
        db.session.add(doc)
        db.session.commit()

        return jsonify(
            {
                "document_id": doc.id,
                "filename": fname,
                "preview": preview_text(text, 2500),
                "char_count": len(text),
                "source": "file",
            }
        ), 201

    @app.route("/upload-text", methods=["POST"])
    @jwt_required()
    @limiter.limit("30 per hour")
    def upload_text():
        """Accept raw pasted text for the same plagiarism pipeline as file uploads."""
        uid = int(get_jwt_identity())
        data = request.get_json(silent=True) or {}
        raw = data.get("text")
        if raw is None or not isinstance(raw, str):
            return jsonify({"error": "Field \"text\" is required"}), 400
        title = (data.get("title") or "").strip() or "Pasted text"
        raw = raw.strip()
        if len(raw) < 40:
            return jsonify({"error": "Enter at least 40 characters of text"}), 400
        if len(raw) > 500_000:
            return jsonify({"error": "Text exceeds 500,000 characters"}), 400

        try:
            text = extract_from_txt(raw.encode("utf-8"))
        except Exception as e:
            return jsonify({"error": f"Could not process text: {e!s}"}), 400
        if not text or len(text.strip()) < 40:
            return jsonify({"error": "Not enough usable text after cleanup"}), 400

        fname = secure_filename(title)[:200] or "pasted_text"
        if not fname.lower().endswith(".txt"):
            fname = f"{fname}.txt"

        raw_src = data.get("source_url")
        if isinstance(raw_src, str) and raw_src.strip():
            source_url = _normalize_optional_source_url(raw_src)
            if not source_url:
                return jsonify(
                    {"error": "Invalid source_url — use a full http or https link (e.g. https://…)"}
                ), 400
        else:
            source_url = None

        doc = Document(
            user_id=uid,
            filename=fname,
            stored_path=None,
            extracted_text=text,
            source_url=source_url,
        )
        db.session.add(doc)
        db.session.commit()

        return jsonify(
            {
                "document_id": doc.id,
                "filename": fname,
                "preview": preview_text(text, 2500),
                "char_count": len(text),
                "source": "paste",
                "source_url": source_url,
            }
        ), 201

    def start_plagiarism_job(user_id: int, document_id: int) -> str:
        job_id = str(uuid.uuid4())
        job = JobStatus(
            id=job_id,
            user_id=user_id,
            document_id=document_id,
            status="running",
            progress=0.0,
            message="Queued",
        )
        db.session.add(job)
        db.session.commit()

        if USE_CELERY:
            from tasks import run_plagiarism_task

            run_plagiarism_task.delay(job_id, document_id)
        else:

            def worker():
                from database import db as dbo

                with app.app_context():
                    try:
                        run_plagiarism_pipeline(document_id, job_id)
                    except Exception as e:
                        j = JobStatus.query.get(job_id)
                        if j:
                            j.status = "error"
                            j.error = str(e)
                            dbo.session.commit()

            t = threading.Thread(target=worker, daemon=True)
            t.start()

        return job_id

    @app.route("/check-plagiarism", methods=["POST"])
    @jwt_required()
    @limiter.limit("20 per hour")
    def check_plagiarism():
        uid = int(get_jwt_identity())
        data = request.get_json(silent=True) or {}
        document_id = data.get("document_id")
        if not document_id:
            return jsonify({"error": "document_id required"}), 400
        doc = Document.query.get(document_id)
        if not doc or doc.user_id != uid:
            return jsonify({"error": "Document not found"}), 404

        job_id = start_plagiarism_job(uid, document_id)
        return jsonify({"job_id": job_id, "status": "running"}), 202

    @app.route("/job/<job_id>", methods=["GET"])
    @jwt_required()
    def job_status(job_id):
        uid = int(get_jwt_identity())
        job = JobStatus.query.get(job_id)
        if not job or job.user_id != uid:
            return jsonify({"error": "Not found"}), 404
        return jsonify(
            {
                "job_id": job.id,
                "status": job.status,
                "progress": job.progress,
                "message": job.message,
                "report_id": job.report_id,
                "error": job.error,
            }
        )

    @app.route("/report/<int:report_id>", methods=["GET"])
    @jwt_required()
    def get_report(report_id):
        uid = int(get_jwt_identity())
        rep = PlagiarismReport.query.get(report_id)
        if not rep:
            return jsonify({"error": "Report not found"}), 404
        doc = Document.query.get(rep.document_id)
        if not doc or doc.user_id != uid:
            return jsonify({"error": "Forbidden"}), 403
        try:
            payload = json.loads(rep.result_json) if rep.result_json else {}
        except json.JSONDecodeError:
            payload = {}
        payload["report_id"] = rep.id
        payload["document_id"] = doc.id
        payload["filename"] = doc.filename
        payload["plagiarism_percent"] = rep.plagiarism_percent
        payload["ai_probability"] = rep.ai_probability
        return jsonify(payload)

    @app.route("/history", methods=["GET"])
    @jwt_required()
    def history():
        uid = int(get_jwt_identity())
        docs = (
            Document.query.filter_by(user_id=uid)
            .order_by(Document.created_at.desc())
            .limit(50)
            .all()
        )
        out = []
        for d in docs:
            latest = (
                PlagiarismReport.query.filter_by(document_id=d.id)
                .order_by(PlagiarismReport.created_at.desc())
                .first()
            )
            out.append(
                {
                    "document_id": d.id,
                    "filename": d.filename,
                    "created_at": d.created_at.isoformat() if d.created_at else None,
                    "has_report": latest is not None,
                    "plagiarism_percent": latest.plagiarism_percent if latest else None,
                    "report_id": latest.id if latest else None,
                }
            )
        return jsonify({"items": out})

    @app.route("/export-report/<int:report_id>", methods=["GET"])
    @jwt_required()
    def export_report(report_id):
        uid = int(get_jwt_identity())
        rep = PlagiarismReport.query.get(report_id)
        if not rep:
            return jsonify({"error": "Report not found"}), 404
        doc = Document.query.get(rep.document_id)
        if not doc or doc.user_id != uid:
            return jsonify({"error": "Forbidden"}), 403
        try:
            data = json.loads(rep.result_json) if rep.result_json else {}
        except json.JSONDecodeError:
            data = {}
        data["plagiarism_percent"] = rep.plagiarism_percent
        data["ai_probability"] = rep.ai_probability
        pdf_name = f"report_{report_id}.pdf"
        pdf_path = os.path.join(REPORTS_FOLDER, pdf_name)
        build_pdf_report(data, pdf_path)
        return send_file(
            pdf_path,
            as_attachment=True,
            download_name=f"plagiarism_report_{report_id}.pdf",
        )

    @app.route("/health", methods=["GET"])
    def health():
        return jsonify(
            {
                "status": "ok",
                "celery": USE_CELERY,
                "version": "1.1.0",
                "engines": {
                    "web_search": "duckduckgo",
                    "semantic": "sentence-transformers",
                    "ai_detection": "transformers_roberta",
                    "similarity": ["tfidf_cosine", "ngram", "semantic"],
                },
            }
        )

    return app


app = create_app()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=os.environ.get("FLASK_DEBUG") == "1")
